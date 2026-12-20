"""Asynchronous processing pipeline coordinating S3, Transcribe/Whisper, FFmpeg/OpenCV, Bedrock/Ollama Vision, and Strands Agents."""

import asyncio
import logging
from pathlib import Path

from typing import Optional

from app.adaptation_service import RecipeAdaptationService
from app.agent_service import RecipeAgentService
from app.config import Settings
from app.database import DatabaseService
from app.gemini_services import GeminiRecipeAgentService, GeminiVisionService
from app.local_services import (
    LocalOllamaVisionService,
    LocalRecipeAgentService,
    LocalWhisperService,
)
from app.models import CookingPreferences, PersonalizedRecipeResult, RecipeSchema, TranscriptSegment
from app.storage import JobStore, S3StorageService
from app.transcribe_service import TranscribeService
from app.video_service import extract_audio_wav, extract_representative_frames
from app.vision_service import VisionService

logger = logging.getLogger("andaaz_se.pipeline")


async def run_processing_pipeline(
    video_id: str,
    job_store: JobStore,
    settings: Settings,
    db: Optional[DatabaseService] = None,
    preferences: Optional[CookingPreferences] = None,
) -> None:
    """Execute the real multimodal recipe generation pipeline in the background."""
    job = job_store.get(video_id)
    if not job:
        logger.error("Job '%s' not found when starting pipeline.", video_id)
        return

    current_stage = "queued"
    current_progress = 15

    try:
        if job.mode == "aws":
            await _run_aws_pipeline(video_id, job_store, settings, db=db, preferences=preferences)
        elif job.mode == "gemini":
            await _run_gemini_pipeline(video_id, job_store, settings, db=db, preferences=preferences)
        else:
            await _run_local_pipeline(video_id, job_store, settings, db=db, preferences=preferences)
    except Exception as exc:
        latest = job_store.get(video_id)
        if latest:
            current_stage = latest.stage
            current_progress = min(latest.progress, 95)
        logger.exception(
            "Pipeline failed for video_id=%s at stage=%s (progress=%d%%): %s",
            video_id,
            current_stage,
            current_progress,
            exc,
        )
        job_store.update(
            video_id,
            status="failed",
            stage=current_stage,
            progress=current_progress,
            message=f"Processing failed at stage '{current_stage}'.",
            error=str(exc),
        )


async def _finalize_with_optional_adaptation(
    video_id: str,
    user_id: str,
    mode: str,
    recipe: RecipeSchema,
    job_store: JobStore,
    settings: Settings,
    db: Optional[DatabaseService],
    preferences: Optional[CookingPreferences],
) -> Optional[PersonalizedRecipeResult]:
    """Persist the original recipe and optionally run 'Cook It Your Way' adaptation."""
    if db is not None:
        db.save_original_recipe(video_id=video_id, user_id=user_id, recipe=recipe, mode=mode)

    if preferences is None:
        return None

    logger.info("[%s] Stage 5: Adapting recipe for user '%s' preferences", video_id, user_id)
    job_store.update(
        video_id,
        status="processing",
        stage="adapting_recipe",
        progress=94,
        message="Personalizing recipe for your 'Cook It Your Way' preferences...",
        recipe=recipe,
    )
    adaptation_service = RecipeAdaptationService(settings)
    personalized = await asyncio.to_thread(
        adaptation_service.adapt_recipe,
        recipe,
        preferences,
        mode,  # type: ignore[arg-type]
    )
    if db is not None:
        db.save_personalized_recipe(video_id=video_id, user_id=user_id, result=personalized)
    return personalized


async def _run_aws_pipeline(
    video_id: str,
    job_store: JobStore,
    settings: Settings,
    db: Optional[DatabaseService] = None,
    preferences: Optional[CookingPreferences] = None,
) -> None:
    """Run the live AWS S3 -> FFmpeg/OpenCV -> Transcribe -> Bedrock Vision -> Strands Agent pipeline."""
    job = job_store.get(video_id)
    if not job:
        return

    if not settings.has_aws_credentials():
        raise RuntimeError(
            "AWS mode is enforced (DEMO_MODE=false), but no AWS credentials were detected. "
            "Set AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, and S3_BUCKET_NAME."
        )

    work_dir: Path = settings.temp_path / video_id
    frames_dir = work_dir / "frames"
    audio_path = work_dir / "audio.wav"

    # Stage 1: FFmpeg audio extraction & OpenCV frame extraction
    logger.info("[%s] Stage 1: Extracting audio (FFmpeg) and frames (OpenCV) from %s", video_id, job.local_video_path)
    job_store.update(
        video_id,
        status="processing",
        stage="extracting_media",
        progress=25,
        message="Extracting audio track (FFmpeg) and representative video frames (OpenCV)...",
    )
    extracted_audio = await asyncio.to_thread(extract_audio_wav, job.local_video_path, audio_path)
    frames = await asyncio.to_thread(
        extract_representative_frames,
        job.local_video_path,
        frames_dir,
        settings.frame_interval_seconds,
        settings.max_frames,
    )
    job_store.update(video_id, frames_extracted=len(frames))
    logger.info(
        "[%s] Extracted %d frames; audio=%s",
        video_id,
        len(frames),
        str(extracted_audio) if extracted_audio else "none",
    )

    # Stage 2: Amazon Transcribe
    transcript: list[TranscriptSegment] = []
    if extracted_audio is not None:
        logger.info("[%s] Stage 2: Uploading audio to S3 and running Amazon Transcribe", video_id)
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="Uploading audio to S3 and running Amazon Transcribe...",
        )
        s3_service = S3StorageService(settings)
        prefix = settings.s3_prefix.strip("/")
        audio_key = f"{prefix}/{video_id}/audio.wav" if prefix else f"{video_id}/audio.wav"
        audio_s3_uri = await asyncio.to_thread(
            s3_service.upload_file,
            extracted_audio,
            audio_key,
            "audio/wav",
        )
        transcribe_service = TranscribeService(settings)
        transcript = await transcribe_service.transcribe_s3_media(
            job_name=f"andaaz-se-{video_id}",
            media_s3_uri=audio_s3_uri,
            media_format="wav",
            language=job.language,
        )
        job_store.update(video_id, transcript=transcript)
        logger.info("[%s] Amazon Transcribe returned %d segments", video_id, len(transcript))
    else:
        logger.warning("[%s] No audio stream found; skipping Amazon Transcribe", video_id)
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="No audio stream detected in video; proceeding with visual analysis...",
        )

    # Stage 3: Amazon Bedrock multimodal frame analysis
    logger.info("[%s] Stage 3: Analyzing %d frames with Amazon Bedrock (%s)", video_id, len(frames), settings.bedrock_vision_model_id)
    job_store.update(
        video_id,
        status="processing",
        stage="analyzing_frames",
        progress=70,
        message=f"Analyzing {len(frames)} video frames with Amazon Bedrock multimodal vision...",
    )
    vision_service = VisionService(settings)
    visual_observations = await asyncio.to_thread(vision_service.analyze_frames, frames)
    job_store.update(video_id, visual_observations=visual_observations)
    logger.info("[%s] Bedrock Vision returned %d observations", video_id, len(visual_observations))

    # Stage 4: Strands Agent synthesis
    logger.info("[%s] Stage 4: Synthesizing recipe with Strands Agent (%s)", video_id, settings.bedrock_agent_model_id)
    job_store.update(
        video_id,
        status="processing",
        stage="synthesizing_recipe",
        progress=88,
        message="Synthesizing speech and visual cues with Strands Agent...",
    )
    agent_service = RecipeAgentService(settings)
    recipe = await asyncio.to_thread(agent_service.generate_recipe, transcript, visual_observations)
    personalized = await _finalize_with_optional_adaptation(
        video_id=video_id,
        user_id=job.user_id,
        mode=job.mode,
        recipe=recipe,
        job_store=job_store,
        settings=settings,
        db=db,
        preferences=preferences,
    )

    job_store.update(
        video_id,
        status="completed",
        stage="completed",
        progress=100,
        message="Recipe generation complete (AWS Transcribe + Bedrock + Strands Agent).",
        notice=None,
        transcript=transcript,
        visual_observations=visual_observations,
        recipe=recipe,
        personalized=personalized,
    )
    logger.info("[%s] AWS pipeline completed: recipe='%s'", video_id, recipe.recipe_name)


async def _run_local_pipeline(
    video_id: str,
    job_store: JobStore,
    settings: Settings,
    db: Optional[DatabaseService] = None,
    preferences: Optional[CookingPreferences] = None,
) -> None:
    """Run genuine local processing fallback (FFmpeg + OpenCV + local Whisper + local Ollama if available).

    Never fabricates a recipe or returns hardcoded sample JSON. If a required local model
    is unavailable, fails explicitly at that stage with a clear diagnostic message.
    """
    job = job_store.get(video_id)
    if not job:
        return

    work_dir: Path = settings.temp_path / video_id
    frames_dir = work_dir / "frames"
    audio_path = work_dir / "audio.wav"

    # Stage 1: Real FFmpeg & OpenCV extraction
    logger.info("[%s] [LOCAL] Stage 1: Extracting audio (FFmpeg) and frames (OpenCV) from %s", video_id, job.local_video_path)
    job_store.update(
        video_id,
        status="processing",
        stage="extracting_media",
        progress=25,
        message="Local mode: Extracting audio (FFmpeg) and video frames (OpenCV)...",
    )
    extracted_audio = await asyncio.to_thread(extract_audio_wav, job.local_video_path, audio_path)
    frames = await asyncio.to_thread(
        extract_representative_frames,
        job.local_video_path,
        frames_dir,
        settings.frame_interval_seconds,
        settings.max_frames,
    )
    job_store.update(video_id, frames_extracted=len(frames))
    logger.info(
        "[%s] [LOCAL] Extracted %d frames; audio=%s",
        video_id,
        len(frames),
        str(extracted_audio) if extracted_audio else "none",
    )

    # Stage 2: Local Whisper speech recognition
    transcript: list[TranscriptSegment] = []
    if extracted_audio is not None:
        logger.info("[%s] [LOCAL] Stage 2: Running local faster-whisper transcription", video_id)
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="Local mode: Transcribing speech with faster-whisper...",
        )
        whisper_service = LocalWhisperService(settings)
        transcript = await asyncio.to_thread(whisper_service.transcribe, extracted_audio, job.language)
        job_store.update(video_id, transcript=transcript)
        logger.info("[%s] [LOCAL] faster-whisper returned %d segments", video_id, len(transcript))
    else:
        logger.warning("[%s] [LOCAL] No audio stream found in video", video_id)
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="No audio stream detected in video; proceeding to visual analysis...",
        )

    # Stage 3: Local Ollama vision analysis (fails explicitly if unavailable)
    logger.info("[%s] [LOCAL] Stage 3: Checking local Ollama vision model at %s", video_id, settings.ollama_base_url)
    job_store.update(
        video_id,
        status="processing",
        stage="analyzing_frames",
        progress=65,
        message=f"Local mode: Analyzing {len(frames)} frames with local vision model...",
    )
    try:
        local_vision = LocalOllamaVisionService(settings)
        visual_observations = await asyncio.to_thread(local_vision.analyze_frames, frames)
    except Exception as exc:
        raise RuntimeError(
            f"Completed media extraction ({len(frames)} frames) and speech transcription "
            f"({len(transcript)} segments), but visual frame analysis cannot be completed: {exc}"
        ) from exc

    job_store.update(video_id, visual_observations=visual_observations)
    logger.info("[%s] [LOCAL] Ollama vision returned %d observations", video_id, len(visual_observations))

    # Stage 4: Local Strands Agent synthesis
    logger.info("[%s] [LOCAL] Stage 4: Synthesizing recipe with Strands Agent (local Ollama)", video_id)
    job_store.update(
        video_id,
        status="processing",
        stage="synthesizing_recipe",
        progress=88,
        message="Local mode: Synthesizing structured recipe with Strands Agent...",
    )
    local_agent = LocalRecipeAgentService(settings)
    recipe = await asyncio.to_thread(local_agent.generate_recipe, transcript, visual_observations)
    personalized = await _finalize_with_optional_adaptation(
        video_id=video_id,
        user_id=job.user_id,
        mode=job.mode,
        recipe=recipe,
        job_store=job_store,
        settings=settings,
        db=db,
        preferences=preferences,
    )

    job_store.update(
        video_id,
        status="completed",
        stage="completed",
        progress=100,
        message="Local processing complete.",
        notice=(
            "LOCAL MODE: Processed using FFmpeg, OpenCV, local Whisper, and local Ollama "
            "because AWS credentials were not configured."
        ),
        transcript=transcript,
        visual_observations=visual_observations,
        recipe=recipe,
        personalized=personalized,
    )
    logger.info("[%s] [LOCAL] Pipeline completed: recipe='%s'", video_id, recipe.recipe_name)


async def _run_gemini_pipeline(
    video_id: str,
    job_store: JobStore,
    settings: Settings,
    db: Optional[DatabaseService] = None,
    preferences: Optional[CookingPreferences] = None,
) -> None:
    """Run FFmpeg + OpenCV + local Whisper + Gemini Vision + Strands Agent (Gemini)."""
    job = job_store.get(video_id)
    if not job:
        return

    if not settings.gemini_api_key.strip():
        raise RuntimeError(
            "AI_PROVIDER=gemini requires GEMINI_API_KEY to be set in .env."
        )

    work_dir: Path = settings.temp_path / video_id
    frames_dir = work_dir / "frames"
    audio_path = work_dir / "audio.wav"

    # Stage 1: FFmpeg audio extraction & OpenCV frame extraction
    logger.info("[%s] [GEMINI] Stage 1: Extracting audio (FFmpeg) and frames (OpenCV)", video_id)
    job_store.update(
        video_id,
        status="processing",
        stage="extracting_media",
        progress=25,
        message="Extracting audio (FFmpeg) and representative video frames (OpenCV)...",
    )
    extracted_audio = await asyncio.to_thread(extract_audio_wav, job.local_video_path, audio_path)
    frames = await asyncio.to_thread(
        extract_representative_frames,
        job.local_video_path,
        frames_dir,
        settings.frame_interval_seconds,
        settings.max_frames,
    )
    job_store.update(video_id, frames_extracted=len(frames))
    logger.info("[%s] [GEMINI] Extracted %d frames; audio=%s", video_id, len(frames), extracted_audio)

    # Stage 2: Local Whisper speech recognition
    transcript: list[TranscriptSegment] = []
    if extracted_audio is not None:
        logger.info("[%s] [GEMINI] Stage 2: Running faster-whisper transcription", video_id)
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="Transcribing speech with faster-whisper...",
        )
        whisper_service = LocalWhisperService(settings)
        transcript = await asyncio.to_thread(whisper_service.transcribe, extracted_audio, job.language)
        job_store.update(video_id, transcript=transcript)
        logger.info("[%s] [GEMINI] faster-whisper returned %d segments", video_id, len(transcript))
    else:
        job_store.update(
            video_id,
            status="processing",
            stage="transcribing",
            progress=45,
            message="No audio stream detected; proceeding to Gemini visual analysis...",
        )

    # Stage 3: Gemini Vision frame analysis
    logger.info("[%s] [GEMINI] Stage 3: Analyzing %d frames with Gemini (%s)", video_id, len(frames), settings.gemini_model)
    job_store.update(
        video_id,
        status="processing",
        stage="analyzing_frames",
        progress=70,
        message=f"Analyzing {len(frames)} frames with Gemini ({settings.gemini_model})...",
    )
    gemini_vision = GeminiVisionService(settings)
    visual_observations = await asyncio.to_thread(gemini_vision.analyze_frames, frames)
    job_store.update(video_id, visual_observations=visual_observations)
    logger.info("[%s] [GEMINI] Vision returned %d observations", video_id, len(visual_observations))

    # Stage 4: Strands Agent synthesis using Gemini
    logger.info("[%s] [GEMINI] Stage 4: Synthesizing recipe with Strands Agent (%s)", video_id, settings.gemini_model)
    job_store.update(
        video_id,
        status="processing",
        stage="synthesizing_recipe",
        progress=88,
        message="Synthesizing structured recipe with Strands Agent (Gemini)...",
    )
    gemini_agent = GeminiRecipeAgentService(settings)
    recipe = await asyncio.to_thread(gemini_agent.generate_recipe, transcript, visual_observations)
    personalized = await _finalize_with_optional_adaptation(
        video_id=video_id,
        user_id=job.user_id,
        mode=job.mode,
        recipe=recipe,
        job_store=job_store,
        settings=settings,
        db=db,
        preferences=preferences,
    )

    job_store.update(
        video_id,
        status="completed",
        stage="completed",
        progress=100,
        message=f"Recipe generation complete (Gemini {settings.gemini_model} + Strands Agent).",
        notice=f"GEMINI MODE: Processed using FFmpeg, OpenCV, faster-whisper, and Google Gemini ({settings.gemini_model}) with Strands Agents.",
        transcript=transcript,
        visual_observations=visual_observations,
        recipe=recipe,
        personalized=personalized,
    )
    logger.info("[%s] [GEMINI] Pipeline completed: recipe='%s'", video_id, recipe.recipe_name)
