"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

import boto3
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Settings for the Andaaz Se FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_session_token: str = ""

    s3_bucket_name: str = "andaaz-se-videos"
    s3_prefix: str = "uploads/"

    bedrock_vision_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"
    bedrock_agent_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"

    # Google Gemini API (used when AI_PROVIDER=gemini or as cloud fallback when AWS is not active)
    ai_provider: Literal["auto", "aws", "gemini", "local"] = "auto"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Local fallback configuration (used when AWS & Gemini are unavailable)
    local_whisper_model: str = "base"
    ollama_base_url: str = "http://localhost:11434"
    ollama_vision_model: str = ""
    ollama_text_model: str = ""

    frame_interval_seconds: int = 4
    max_frames: int = 16
    max_upload_mb: int = 250

    app_env: str = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    demo_mode: Literal["auto", "false", "true"] = "auto"
    temp_dir: str = "./tmp"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def temp_path(self) -> Path:
        path = Path(self.temp_dir)
        if not path.is_absolute():
            path = ROOT_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def db_path(self) -> Path:
        return self.temp_path / "andaaz_se.db"

    def has_aws_credentials(self) -> bool:
        """Return True if explicit AWS credentials or ambient boto3 credentials are available."""
        if self.aws_access_key_id.strip() and self.aws_secret_access_key.strip():
            return True
        try:
            session = boto3.Session(region_name=self.aws_region)
            return session.get_credentials() is not None
        except Exception:
            return False

    def resolve_pipeline_mode(self) -> Literal["aws", "gemini", "local"]:
        """Determine which AI pipeline provider to use."""
        if self.demo_mode == "false":
            return "aws"
        if self.ai_provider == "aws":
            return "aws"
        if self.ai_provider == "gemini":
            return "gemini"
        if self.ai_provider == "local":
            return "local"
        # auto: prefer AWS if credentials exist, else Gemini if API key exists, else local
        if self.has_aws_credentials():
            return "aws"
        if self.gemini_api_key.strip():
            return "gemini"
        return "local"

    def use_aws_pipeline(self) -> bool:
        """Return True if AWS services should be used for processing."""
        return self.resolve_pipeline_mode() == "aws"

    def build_boto3_session(self) -> boto3.Session:
        """Create a boto3 Session using configured environment credentials."""
        kwargs: dict[str, str] = {"region_name": self.aws_region}
        if self.aws_access_key_id.strip() and self.aws_secret_access_key.strip():
            kwargs["aws_access_key_id"] = self.aws_access_key_id.strip()
            kwargs["aws_secret_access_key"] = self.aws_secret_access_key.strip()
            if self.aws_session_token.strip():
                kwargs["aws_session_token"] = self.aws_session_token.strip()
        return boto3.Session(**kwargs)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
