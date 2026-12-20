"""Pydantic schemas for API requests, responses, and AI pipeline artifacts."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class TranscriptSegment(BaseModel):
    """A timestamped speech segment from Amazon Transcribe or local Whisper."""

    start_time: str
    end_time: str
    start_seconds: float = 0.0
    end_seconds: float = 0.0
    text: str
    confidence: Optional[float] = None


class VisualObservation(BaseModel):
    """Visual analysis of a video frame from Amazon Bedrock or a local vision model."""

    timestamp: str
    timestamp_seconds: float
    frame_index: int
    action: str
    ingredients_visible: list[str] = Field(default_factory=list)
    visual_state: str
    confidence: Literal["high", "medium", "low"] = "medium"


class RecipeInstruction(BaseModel):
    """Single step in the generated structured recipe."""

    step: int
    timestamp: str = ""
    instruction: str
    visual_cue: str = ""
    ingredients_used: list[str] = Field(default_factory=list)
    confidence: Literal["high", "medium", "low"] = "medium"


class RecipeSchema(BaseModel):
    """Required structured recipe JSON output from the Strands Agent."""

    recipe_name: str
    description: str = ""
    ingredients: list[str] = Field(default_factory=list)
    preparation_time: str = "Unknown from video"
    cooking_time: str = "Unknown from video"
    instructions: list[RecipeInstruction] = Field(default_factory=list)
    uncertain_details: list[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    """Response returned by POST /api/upload."""

    video_id: str
    filename: str
    s3_uri: Optional[str] = None
    mode: Literal["aws", "gemini", "local"]
    message: str


class ProcessStartResponse(BaseModel):
    """Response returned by POST /api/process/{video_id}."""

    video_id: str
    status: str
    mode: Literal["aws", "gemini", "local"]
    message: str


class ProcessingStatusResponse(BaseModel):
    """Response returned by GET /api/status/{video_id}."""

    video_id: str
    status: Literal["uploaded", "queued", "processing", "completed", "failed"]
    stage: str
    progress: int = Field(ge=0, le=100)
    message: str
    mode: Literal["aws", "gemini", "local"]
    error: Optional[str] = None
    transcript_count: int = 0
    frames_extracted: int = 0


class ResultResponse(BaseModel):
    """Response returned by GET /api/result/{video_id}."""

    video_id: str
    status: str
    mode: Literal["aws", "gemini", "local"]
    notice: Optional[str] = None
    transcript: list[TranscriptSegment] = Field(default_factory=list)
    visual_observations: list[VisualObservation] = Field(default_factory=list)
    recipe: Optional[RecipeSchema] = None
