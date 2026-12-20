"""Job state management and AWS S3 storage integration."""

from dataclasses import dataclass, field
from pathlib import Path
import threading
from typing import Literal, Optional

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import (
    PersonalizedRecipeResult,
    RecipeSchema,
    TranscriptSegment,
    VisualObservation,
)


@dataclass
class JobRecord:
    """Tracks the lifecycle and outputs of a single uploaded cooking video."""

    video_id: str
    filename: str
    local_video_path: Path
    mode: Literal["aws", "gemini", "local"]
    user_id: str = "default"
    language: Literal["auto", "en", "hi", "ta"] = "auto"
    s3_bucket: Optional[str] = None
    s3_key: Optional[str] = None
    s3_uri: Optional[str] = None
    status: Literal["uploaded", "queued", "processing", "completed", "failed"] = "uploaded"
    stage: str = "uploaded"
    progress: int = 10
    message: str = "Video uploaded and ready for processing."
    error: Optional[str] = None
    notice: Optional[str] = None
    frames_extracted: int = 0
    transcript: list[TranscriptSegment] = field(default_factory=list)
    visual_observations: list[VisualObservation] = field(default_factory=list)
    recipe: Optional[RecipeSchema] = None
    personalized: Optional[PersonalizedRecipeResult] = None


class JobStore:
    """Thread-safe in-memory job registry."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create(self, job: JobRecord) -> JobRecord:
        with self._lock:
            self._jobs[job.video_id] = job
            return job

    def get(self, video_id: str) -> Optional[JobRecord]:
        with self._lock:
            return self._jobs.get(video_id)

    def update(self, video_id: str, **kwargs: object) -> Optional[JobRecord]:
        with self._lock:
            job = self._jobs.get(video_id)
            if not job:
                return None
            for key, value in kwargs.items():
                setattr(job, key, value)
            return job


class S3StorageService:
    """Uploads cooking videos and extracted audio artifacts to Amazon S3."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = settings.build_boto3_session()
        self.client = self.session.client("s3", region_name=settings.aws_region)

    def upload_file(
        self,
        local_path: Path,
        key: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload a local file to S3 and return its s3:// URI."""
        bucket = self.settings.s3_bucket_name
        clean_key = key.lstrip("/")
        try:
            self.client.upload_file(
                Filename=str(local_path),
                Bucket=bucket,
                Key=clean_key,
                ExtraArgs={"ContentType": content_type},
            )
            return f"s3://{bucket}/{clean_key}"
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(f"Failed to upload {local_path.name} to S3 bucket '{bucket}': {exc}") from exc

    def upload_video(self, local_path: Path, video_id: str, filename: str) -> tuple[str, str]:
        """Upload an MP4 video to S3 under the configured prefix."""
        prefix = self.settings.s3_prefix.strip("/")
        safe_name = Path(filename).name
        key = f"{prefix}/{video_id}/{safe_name}" if prefix else f"{video_id}/{safe_name}"
        uri = self.upload_file(local_path, key, content_type="video/mp4")
        return key, uri
