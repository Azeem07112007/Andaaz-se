"""FastAPI entrypoint for Andaaz Se – AI Cooking Demonstration to Recipe Generator."""

import asyncio
import logging
from pathlib import Path
import uuid

from fastapi import BackgroundTasks, Body, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.adaptation_service import RecipeAdaptationService
from app.config import Settings, get_settings
from app.database import DatabaseService
from app.models import (
    CookingPreferences,
    PersonalizeRequest,
    PersonalizedRecipeResult,
    ProcessingStatusResponse,
    ProcessStartResponse,
    ResultResponse,
    UploadResponse,
    YouTubeUploadRequest,
)
from app.pipeline import run_processing_pipeline
from app.storage import JobRecord, JobStore, S3StorageService
from app.youtube_service import download_youtube_video

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("andaaz_se.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    app = FastAPI(
        title="Andaaz Se API",
        description="Multimodal AI Cooking Demonstration to Structured Recipe Generator",
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    job_store = JobStore()
    db = DatabaseService(app_settings.db_path)
    app.state.settings = app_settings
    app.state.job_store = job_store
    app.state.db = db

    def _resolve_user_id(request: Request) -> str:
        raw = (request.headers.get("X-User-Id") or "default").strip()
        return raw[:64] if raw else "default"

    @app.get("/api/health")
    async def health() -> dict[str, object]:
        mode = app_settings.resolve_pipeline_mode()
        has_creds = app_settings.has_aws_credentials()
        return {
            "status": "ok",
            "mode": mode,
            "ai_provider": app_settings.ai_provider,
            "demo_mode_setting": app_settings.demo_mode,
            "aws_credentials_detected": has_creds,
            "gemini_configured": bool(app_settings.gemini_api_key.strip()),
            "aws_region": app_settings.aws_region,
        }

    @app.get("/api/preferences", response_model=CookingPreferences)
    async def get_preferences(request: Request) -> CookingPreferences:
        user_id = _resolve_user_id(request)
        return db.get_preferences(user_id)

    @app.put("/api/preferences", response_model=CookingPreferences)
    async def save_preferences(
        preferences: CookingPreferences,
        request: Request,
    ) -> CookingPreferences:
        user_id = _resolve_user_id(request)
        return db.save_preferences(user_id, preferences)

    @app.post("/api/upload", response_model=UploadResponse)
    async def upload_video(request: Request, file: UploadFile = File(...)) -> UploadResponse:
        user_id = _resolve_user_id(request)
        filename = Path(file.filename or "cooking_video.mp4").name
        if not filename.lower().endswith(".mp4") and file.content_type not in {
            "video/mp4",
            "application/octet-stream",
            None,
        }:
            raise HTTPException(status_code=400, detail="Only MP4 cooking videos are supported.")

        mode = app_settings.resolve_pipeline_mode()
        use_s3 = app_settings.has_aws_credentials() and bool(app_settings.s3_bucket_name.strip())
        if app_settings.demo_mode == "false" and not app_settings.has_aws_credentials():
            raise HTTPException(
                status_code=503,
                detail=(
                    "DEMO_MODE=false requires AWS credentials (AWS_ACCESS_KEY_ID, "
                    "AWS_SECRET_ACCESS_KEY, S3_BUCKET_NAME), which are not configured."
                ),
            )

        video_id = uuid.uuid4().hex[:12]
        work_dir = app_settings.temp_path / video_id
        work_dir.mkdir(parents=True, exist_ok=True)
        local_video_path = work_dir / filename

        max_bytes = app_settings.max_upload_mb * 1024 * 1024
        total_written = 0
        try:
            with local_video_path.open("wb") as out_file:
                while chunk := await file.read(1024 * 1024):
                    total_written += len(chunk)
                    if total_written > max_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Video exceeds maximum upload size of {app_settings.max_upload_mb} MB.",
                        )
                    out_file.write(chunk)
        finally:
            await file.close()

        if total_written == 0:
            raise HTTPException(status_code=400, detail="Uploaded video file is empty.")

        s3_key: str | None = None
        s3_uri: str | None = None

        if use_s3:
            s3_service = S3StorageService(app_settings)
            try:
                s3_key, s3_uri = await asyncio.to_thread(
                    s3_service.upload_video,
                    local_video_path,
                    video_id,
                    filename,
                )
            except RuntimeError as exc:
                logger.error("[%s] S3 upload failed: %s", video_id, exc)
                if mode == "aws":
                    raise HTTPException(status_code=502, detail=str(exc)) from exc
                logger.warning("[%s] Continuing without S3 because mode=%s", video_id, mode)

        job_store.create(
            JobRecord(
                video_id=video_id,
                filename=filename,
                local_video_path=local_video_path,
                mode=mode,
                user_id=user_id,
                s3_bucket=app_settings.s3_bucket_name if s3_uri else None,
                s3_key=s3_key,
                s3_uri=s3_uri,
            )
        )
        logger.info("[%s] Uploaded '%s' (%d bytes) in mode=%s", video_id, filename, total_written, mode)

        if s3_uri:
            msg = f"Video uploaded to Amazon S3 ({s3_uri}) for {mode.upper()} pipeline."
        elif mode == "gemini":
            msg = f"Video uploaded for Gemini ({app_settings.gemini_model}) multimodal processing."
        else:
            msg = "Video uploaded for local multimodal processing (AWS credentials not detected)."
        return UploadResponse(
            video_id=video_id,
            filename=filename,
            s3_uri=s3_uri,
            mode=mode,
            message=msg,
        )

    @app.post("/api/upload-youtube", response_model=UploadResponse)
    async def upload_youtube_video(
        body: YouTubeUploadRequest,
        request: Request,
    ) -> UploadResponse:
        user_id = _resolve_user_id(request)
        mode = app_settings.resolve_pipeline_mode()
        use_s3 = app_settings.has_aws_credentials() and bool(app_settings.s3_bucket_name.strip())
        if app_settings.demo_mode == "false" and not app_settings.has_aws_credentials():
            raise HTTPException(
                status_code=503,
                detail=(
                    "DEMO_MODE=false requires AWS credentials (AWS_ACCESS_KEY_ID, "
                    "AWS_SECRET_ACCESS_KEY, S3_BUCKET_NAME), which are not configured."
                ),
            )

        video_id = uuid.uuid4().hex[:12]
        work_dir = app_settings.temp_path / video_id
        try:
            local_video_path, video_title = await asyncio.to_thread(
                download_youtube_video,
                body.url,
                work_dir,
                app_settings.max_upload_mb,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            logger.error("[%s] YouTube download failed: %s", video_id, exc)
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        filename = local_video_path.name
        s3_key: str | None = None
        s3_uri: str | None = None

        if use_s3:
            s3_service = S3StorageService(app_settings)
            try:
                s3_key, s3_uri = await asyncio.to_thread(
                    s3_service.upload_video,
                    local_video_path,
                    video_id,
                    filename,
                )
            except RuntimeError as exc:
                logger.error("[%s] S3 upload failed: %s", video_id, exc)
                if mode == "aws":
                    raise HTTPException(status_code=502, detail=str(exc)) from exc

        job_store.create(
            JobRecord(
                video_id=video_id,
                filename=filename,
                local_video_path=local_video_path,
                mode=mode,
                user_id=user_id,
                s3_bucket=app_settings.s3_bucket_name if s3_uri else None,
                s3_key=s3_key,
                s3_uri=s3_uri,
            )
        )
        logger.info("[%s] Imported YouTube video '%s' (%s) in mode=%s", video_id, video_title, filename, mode)
        return UploadResponse(
            video_id=video_id,
            filename=filename,
            s3_uri=s3_uri,
            mode=mode,
            message=f"Imported YouTube video: {video_title}",
        )

    @app.get("/api/video/{video_id}")
    async def stream_video(video_id: str) -> FileResponse:
        job = job_store.get(video_id)
        if not job or not job.local_video_path.exists():
            raise HTTPException(status_code=404, detail=f"Video '{video_id}' not found.")
        return FileResponse(
            path=str(job.local_video_path),
            media_type="video/mp4",
            filename=job.filename,
        )

    @app.post("/api/process/{video_id}", response_model=ProcessStartResponse)
    async def start_processing(
        video_id: str,
        background_tasks: BackgroundTasks,
        request: Request,
        body: PersonalizeRequest | None = Body(default=None),
    ) -> ProcessStartResponse:
        user_id = _resolve_user_id(request)
        job = job_store.get(video_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Video '{video_id}' not found.")

        if job.status in {"queued", "processing"}:
            return ProcessStartResponse(
                video_id=video_id,
                status=job.status,
                mode=job.mode,
                message="Processing is already in progress.",
            )

        selected_prefs: CookingPreferences | None = None
        selected_lang = "auto"
        if body is not None:
            selected_prefs = body.preferences
            selected_lang = body.language
            if body.save_as_default:
                db.save_preferences(user_id, body.preferences)

        job_store.update(
            video_id,
            status="queued",
            stage="queued",
            progress=15,
            message="Processing queued...",
            error=None,
            user_id=user_id,
            language=selected_lang,
        )
        background_tasks.add_task(
            run_processing_pipeline,
            video_id,
            job_store,
            app_settings,
            db,
            selected_prefs,
        )

        return ProcessStartResponse(
            video_id=video_id,
            status="queued",
            mode=job.mode,
            message="Processing started asynchronously.",
        )

    @app.get("/api/status/{video_id}", response_model=ProcessingStatusResponse)
    async def get_status(video_id: str) -> ProcessingStatusResponse:
        job = job_store.get(video_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Video '{video_id}' not found.")

        return ProcessingStatusResponse(
            video_id=job.video_id,
            status=job.status,
            stage=job.stage,
            progress=job.progress,
            message=job.message,
            mode=job.mode,
            error=job.error,
            transcript_count=len(job.transcript),
            frames_extracted=job.frames_extracted,
        )

    @app.post("/api/personalize/{video_id}", response_model=PersonalizedRecipeResult)
    async def personalize_recipe(
        video_id: str,
        body: PersonalizeRequest,
        request: Request,
    ) -> PersonalizedRecipeResult:
        user_id = _resolve_user_id(request)
        job = job_store.get(video_id)
        original_recipe = job.recipe if job and job.recipe else db.get_original_recipe(video_id)
        if original_recipe is None:
            raise HTTPException(
                status_code=404,
                detail=f"Original extracted recipe for '{video_id}' was not found.",
            )

        if body.save_as_default:
            db.save_preferences(user_id, body.preferences)

        mode = job.mode if job else app_settings.resolve_pipeline_mode()
        adaptation_service = RecipeAdaptationService(app_settings)
        try:
            personalized = await asyncio.to_thread(
                adaptation_service.adapt_recipe,
                original_recipe,
                body.preferences,
                mode,
            )
        except Exception as exc:
            logger.exception("[%s] Recipe personalization failed: %s", video_id, exc)
            raise HTTPException(status_code=500, detail=f"Recipe personalization failed: {exc}") from exc

        db.save_original_recipe(video_id=video_id, user_id=user_id, recipe=original_recipe, mode=mode)
        db.save_personalized_recipe(video_id=video_id, user_id=user_id, result=personalized)
        if job is not None:
            job_store.update(video_id, personalized=personalized)
        return personalized

    @app.get("/api/result/{video_id}", response_model=ResultResponse)
    async def get_result(video_id: str, request: Request) -> ResultResponse:
        user_id = _resolve_user_id(request)
        job = job_store.get(video_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Video '{video_id}' not found.")

        if job.status == "failed":
            raise HTTPException(status_code=500, detail=job.error or "Processing failed.")

        if job.status != "completed":
            raise HTTPException(
                status_code=409,
                detail=f"Result not ready yet (current status: {job.status}, {job.progress}%).",
            )

        personalized = job.personalized or db.get_latest_personalized_recipe(video_id, user_id)

        return ResultResponse(
            video_id=job.video_id,
            status=job.status,
            mode=job.mode,
            notice=job.notice,
            transcript=job.transcript,
            visual_observations=job.visual_observations,
            recipe=job.recipe,
            personalized=personalized,
        )

    return app


app = create_app()
