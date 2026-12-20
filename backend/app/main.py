"""FastAPI entrypoint for Andaaz Se – AI Cooking Demonstration to Recipe Generator."""

import asyncio
import logging
from pathlib import Path
import uuid

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.models import (
    ProcessingStatusResponse,
    ProcessStartResponse,
    ResultResponse,
    UploadResponse,
)
from app.pipeline import run_processing_pipeline
from app.storage import JobRecord, JobStore, S3StorageService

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
    app.state.settings = app_settings
    app.state.job_store = job_store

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

    @app.post("/api/upload", response_model=UploadResponse)
    async def upload_video(file: UploadFile = File(...)) -> UploadResponse:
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

    @app.post("/api/process/{video_id}", response_model=ProcessStartResponse)
    async def start_processing(
        video_id: str,
        background_tasks: BackgroundTasks,
    ) -> ProcessStartResponse:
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

        job_store.update(
            video_id,
            status="queued",
            stage="queued",
            progress=15,
            message="Processing queued...",
            error=None,
        )
        background_tasks.add_task(run_processing_pipeline, video_id, job_store, app_settings)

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

    @app.get("/api/result/{video_id}", response_model=ResultResponse)
    async def get_result(video_id: str) -> ResultResponse:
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

        return ResultResponse(
            video_id=job.video_id,
            status=job.status,
            mode=job.mode,
            notice=job.notice,
            transcript=job.transcript,
            visual_observations=job.visual_observations,
            recipe=job.recipe,
        )

    return app


app = create_app()
