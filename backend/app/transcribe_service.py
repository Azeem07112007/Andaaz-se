"""Amazon Transcribe integration for timestamped speech recognition."""

import asyncio
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
import httpx

from app.config import Settings
from app.models import TranscriptSegment
from app.video_service import format_timestamp


class TranscribeService:
    """Runs Amazon Transcribe jobs on S3 media and parses timestamped segments."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = settings.build_boto3_session()
        self.client = self.session.client("transcribe", region_name=settings.aws_region)

    async def transcribe_s3_media(
        self,
        job_name: str,
        media_s3_uri: str,
        media_format: str = "wav",
        language: str = "auto",
        poll_interval: float = 3.0,
        timeout_seconds: float = 300.0,
    ) -> list[TranscriptSegment]:
        """Start an Amazon Transcribe job, wait for completion, and return timestamped segments."""
        lang_map = {"en": "en-IN", "hi": "hi-IN", "ta": "ta-IN"}
        job_kwargs: dict[str, Any] = {
            "TranscriptionJobName": job_name,
            "Media": {"MediaFileUri": media_s3_uri},
            "MediaFormat": media_format,
        }
        if language in lang_map:
            job_kwargs["LanguageCode"] = lang_map[language]
        else:
            job_kwargs["IdentifyLanguage"] = True
            job_kwargs["LanguageOptions"] = ["en-US", "en-IN", "hi-IN", "ta-IN"]

        try:
            self.client.start_transcription_job(**job_kwargs)
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(f"Failed to start Amazon Transcribe job '{job_name}': {exc}") from exc

        elapsed = 0.0
        transcript_uri: str | None = None
        while elapsed < timeout_seconds:
            try:
                response = self.client.get_transcription_job(TranscriptionJobName=job_name)
            except (BotoCoreError, ClientError) as exc:
                raise RuntimeError(f"Failed polling Amazon Transcribe job '{job_name}': {exc}") from exc

            job = response["TranscriptionJob"]
            status = job["TranscriptionJobStatus"]
            if status == "COMPLETED":
                transcript_uri = job["Transcript"]["TranscriptFileUri"]
                break
            if status == "FAILED":
                reason = job.get("FailureReason", "Unknown failure")
                raise RuntimeError(f"Amazon Transcribe job '{job_name}' failed: {reason}")

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        if not transcript_uri:
            raise TimeoutError(f"Amazon Transcribe job '{job_name}' timed out after {timeout_seconds}s.")

        async with httpx.AsyncClient(timeout=30.0) as http:
            res = await http.get(transcript_uri)
            res.raise_for_status()
            payload = res.json()

        return self.parse_transcribe_payload(payload)

    @staticmethod
    def parse_transcribe_payload(payload: dict[str, Any]) -> list[TranscriptSegment]:
        """Convert Amazon Transcribe JSON output into timestamped TranscriptSegment items."""
        results = payload.get("results", {})
        audio_segments = results.get("audio_segments", [])
        segments: list[TranscriptSegment] = []

        if audio_segments:
            for seg in audio_segments:
                text = (seg.get("transcript") or "").strip()
                if not text:
                    continue
                start_sec = float(seg.get("start_time", 0.0))
                end_sec = float(seg.get("end_time", start_sec))
                segments.append(
                    TranscriptSegment(
                        start_time=format_timestamp(start_sec),
                        end_time=format_timestamp(end_sec),
                        start_seconds=round(start_sec, 2),
                        end_seconds=round(end_sec, 2),
                        text=text,
                    )
                )
            return segments

        # Fallback: group word items into ~8-second chunks
        items = results.get("items", [])
        current_words: list[str] = []
        chunk_start: float | None = None
        chunk_end: float = 0.0

        for item in items:
            alts = item.get("alternatives", [])
            content = alts[0].get("content", "") if alts else ""
            if not content:
                continue

            if item.get("type") == "punctuation":
                if current_words:
                    current_words[-1] = current_words[-1] + content
                continue

            start_sec = float(item.get("start_time", chunk_end))
            end_sec = float(item.get("end_time", start_sec))
            if chunk_start is None:
                chunk_start = start_sec
            current_words.append(content)
            chunk_end = end_sec

            if chunk_end - chunk_start >= 8.0:
                segments.append(
                    TranscriptSegment(
                        start_time=format_timestamp(chunk_start),
                        end_time=format_timestamp(chunk_end),
                        start_seconds=round(chunk_start, 2),
                        end_seconds=round(chunk_end, 2),
                        text=" ".join(current_words),
                    )
                )
                current_words = []
                chunk_start = None

        if current_words and chunk_start is not None:
            segments.append(
                TranscriptSegment(
                    start_time=format_timestamp(chunk_start),
                    end_time=format_timestamp(chunk_end),
                    start_seconds=round(chunk_start, 2),
                    end_seconds=round(chunk_end, 2),
                    text=" ".join(current_words),
                )
            )

        return segments
