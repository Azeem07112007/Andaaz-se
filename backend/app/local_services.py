"""Genuine local fallback services (faster-whisper + Ollama) used only when AWS credentials are absent."""

import base64
import json
import logging
from pathlib import Path
import re
from typing import Any, AsyncGenerator, Optional, Type

import httpx
from strands import Agent, tool
from strands.models.model import Model
from strands.types.content import Messages
from strands.types.streaming import StreamEvent
from strands.types.tools import ToolSpec

from app.agent_service import RECIPE_AGENT_SYSTEM_PROMPT, RecipeAgentService
from app.config import Settings
from app.models import RecipeSchema, TranscriptSegment, VisualObservation
from app.video_service import ExtractedFrame, format_timestamp
from app.vision_service import VISION_SYSTEM_PROMPT, VisionService

logger = logging.getLogger("andaaz_se.local")

VISION_MODEL_HINTS = (
    "llava",
    "llama3.2-vision",
    "qwen2.5vl",
    "qwen2-vl",
    "minicpm-v",
    "moondream",
    "bakllava",
    "gemma3",
)


class LocalWhisperService:
    """Runs local speech-to-text on FFmpeg-extracted WAV audio using faster-whisper."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def transcribe(self, audio_path: Path, language: str = "auto") -> list[TranscriptSegment]:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError(
                "Local speech recognition unavailable: 'faster-whisper' is not installed."
            ) from exc

        model_name = self.settings.local_whisper_model
        logger.info("Loading local faster-whisper model '%s' on CPU (language=%s)...", model_name, language)
        try:
            import wave
            import numpy as np

            with wave.open(str(audio_path), "rb") as wf:
                raw_pcm = wf.readframes(wf.getnframes())
            audio_np = np.frombuffer(raw_pcm, dtype=np.int16).astype(np.float32) / 32768.0

            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            transcribe_kwargs: dict[str, Any] = {"beam_size": 5}
            if language in {"en", "hi", "ta"}:
                transcribe_kwargs["language"] = language
            segments_iter, info = model.transcribe(audio_np, **transcribe_kwargs)
            logger.info(
                "Local Whisper detected language=%s (prob=%.2f)",
                getattr(info, "language", "unknown"),
                getattr(info, "language_probability", 0.0),
            )
            results: list[TranscriptSegment] = []
            for seg in segments_iter:
                text = (seg.text or "").strip()
                if not text:
                    continue
                results.append(
                    TranscriptSegment(
                        start_time=format_timestamp(seg.start),
                        end_time=format_timestamp(seg.end),
                        start_seconds=round(float(seg.start), 2),
                        end_seconds=round(float(seg.end), 2),
                        text=text,
                    )
                )
            return results
        except Exception as exc:
            raise RuntimeError(
                f"Local Whisper transcription failed for '{audio_path.name}': {exc}"
            ) from exc


def discover_ollama_models(base_url: str) -> list[str]:
    """Return installed Ollama model names, or raise RuntimeError if Ollama is unreachable."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        with httpx.Client(timeout=3.0) as client:
            res = client.get(url)
            res.raise_for_status()
            payload = res.json()
        return [m.get("name", "") for m in payload.get("models", []) if m.get("name")]
    except Exception as exc:
        raise RuntimeError(
            f"Local Ollama server is not reachable at {base_url} ({exc})."
        ) from exc


def resolve_ollama_vision_model(settings: Settings) -> str:
    """Find an available vision-capable model in Ollama or raise an explicit error."""
    models = discover_ollama_models(settings.ollama_base_url)
    if settings.ollama_vision_model.strip():
        requested = settings.ollama_vision_model.strip()
        if requested in models or any(m.startswith(requested) for m in models):
            return requested
        raise RuntimeError(
            f"Configured OLLAMA_VISION_MODEL='{requested}' is not installed in Ollama. "
            f"Available models: {models or 'none'}."
        )

    for model_name in models:
        lower = model_name.lower()
        if any(hint in lower for hint in VISION_MODEL_HINTS):
            return model_name

    raise RuntimeError(
        "No vision-capable local model found in Ollama. "
        f"Available models: {models or 'none'}. "
        "Pull a vision model (e.g. 'ollama pull llama3.2-vision' or 'ollama pull llava') "
        "or configure AWS credentials for Amazon Bedrock."
    )


def resolve_ollama_text_model(settings: Settings) -> str:
    """Find an available text/agent model in Ollama or raise an explicit error."""
    models = discover_ollama_models(settings.ollama_base_url)
    if settings.ollama_text_model.strip():
        requested = settings.ollama_text_model.strip()
        if requested in models or any(m.startswith(requested) for m in models):
            return requested
        raise RuntimeError(
            f"Configured OLLAMA_TEXT_MODEL='{requested}' is not installed in Ollama."
        )
    if models:
        return models[0]
    raise RuntimeError("No models are installed in local Ollama.")


class LocalOllamaVisionService:
    """Analyzes extracted video frames using a local Ollama multimodal vision model."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model_name = resolve_ollama_vision_model(settings)

    def analyze_frames(
        self,
        frames: list[ExtractedFrame],
        batch_size: int = 2,
    ) -> list[VisualObservation]:
        observations: list[VisualObservation] = []
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"

        for i in range(0, len(frames), batch_size):
            batch = frames[i : i + batch_size]
            frame_index_map = {f.index: f for f in batch}
            prompt_lines = [
                "Analyze these cooking video frames in order.",
                "Return ONLY a valid JSON array with one object per frame:",
                '[{"frame_index": 0, "timestamp": "00:02", "action": "...", '
                '"ingredients_visible": ["..."], "visual_state": "...", "confidence": "high|medium|low"}]',
            ]
            for frame in batch:
                prompt_lines.append(f"- frame_index={frame.index}, timestamp={frame.timestamp_str}")

            images_b64 = [base64.b64encode(frame.jpeg_bytes).decode("ascii") for frame in batch]

            try:
                with httpx.Client(timeout=120.0) as client:
                    res = client.post(
                        url,
                        json={
                            "model": self.model_name,
                            "stream": False,
                            "options": {"temperature": 0.1},
                            "messages": [
                                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                                {
                                    "role": "user",
                                    "content": "\n".join(prompt_lines),
                                    "images": images_b64,
                                },
                            ],
                        },
                    )
                    res.raise_for_status()
                    raw_text = res.json().get("message", {}).get("content", "")
            except Exception as exc:
                raise RuntimeError(f"Local Ollama vision analysis failed: {exc}") from exc

            parsed_items = VisionService._extract_json_array(raw_text)
            for pos, item in enumerate(parsed_items):
                fallback_frame = batch[min(pos, len(batch) - 1)]
                f_idx = int(item.get("frame_index", fallback_frame.index))
                matched_frame = frame_index_map.get(f_idx, fallback_frame)
                confidence = str(item.get("confidence", "medium")).lower()
                if confidence not in {"high", "medium", "low"}:
                    confidence = "medium"
                observations.append(
                    VisualObservation(
                        timestamp=str(item.get("timestamp") or matched_frame.timestamp_str),
                        timestamp_seconds=matched_frame.timestamp_seconds,
                        frame_index=matched_frame.index,
                        action=str(item.get("action") or "Cooking action observed"),
                        ingredients_visible=[
                            str(x) for x in item.get("ingredients_visible", []) if str(x).strip()
                        ],
                        visual_state=str(item.get("visual_state") or "No distinct visual cue noted"),
                        confidence=confidence,  # type: ignore[arg-type]
                    )
                )

        return observations


class LocalOllamaStrandsModel(Model):
    """Minimal Strands Model adapter backed by local Ollama /api/chat."""

    def __init__(self, base_url: str, model_id: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_id = model_id

    def update_config(self, **model_config: Any) -> None:
        if "model_id" in model_config:
            self.model_id = str(model_config["model_id"])

    def get_config(self) -> dict[str, Any]:
        return {"model_id": self.model_id, "base_url": self.base_url}

    async def stream(
        self,
        messages: Messages,
        tool_specs: Optional[list[ToolSpec]] = None,
        system_prompt: Optional[str] = None,
        *,
        tool_choice: Any = None,
        **kwargs: Any,
    ) -> AsyncGenerator[StreamEvent, None]:
        ollama_messages: list[dict[str, str]] = []
        if system_prompt:
            ollama_messages.append({"role": "system", "content": system_prompt})

        for msg in messages:
            text_parts = [
                block["text"]
                for block in msg.get("content", [])
                if isinstance(block, dict) and "text" in block
            ]
            if text_parts:
                ollama_messages.append({"role": msg["role"], "content": "\n".join(text_parts)})

        async with httpx.AsyncClient(timeout=180.0) as client:
            res = await client.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model_id,
                    "stream": False,
                    "options": {"temperature": 0.1},
                    "messages": ollama_messages,
                },
            )
            res.raise_for_status()
            content = res.json().get("message", {}).get("content", "")

        yield {"messageStart": {"role": "assistant"}}
        yield {"contentBlockStart": {"start": {}}}
        yield {"contentBlockDelta": {"delta": {"text": content}}}
        yield {"contentBlockStop": {}}
        yield {"messageStop": {"stopReason": "end_turn"}}

    async def structured_output(
        self,
        output_model: Type[Any],
        prompt: Messages,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AsyncGenerator[dict[str, Any], None]:
        raise NotImplementedError("Use JSON text parsing for LocalOllamaStrandsModel.")


class LocalRecipeAgentService:
    """Runs Strands Agent over local Ollama to synthesize structured RecipeSchema JSON."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model_name = resolve_ollama_text_model(settings)

    def generate_recipe(
        self,
        transcript: list[TranscriptSegment],
        visual_observations: list[VisualObservation],
    ) -> RecipeSchema:
        observed_ingredients = sorted(
            {ing for obs in visual_observations for ing in obs.ingredients_visible if ing.strip()}
        )
        observed_actions = [
            {
                "timestamp": obs.timestamp,
                "action": obs.action,
                "visual_state": obs.visual_state,
                "confidence": obs.confidence,
            }
            for obs in visual_observations
        ]
        transcript_payload = [
            {"start": seg.start_time, "end": seg.end_time, "text": seg.text}
            for seg in transcript
        ]

        @tool
        def get_observed_ingredients() -> list[str]:
            """Return all unique ingredients visually detected across video frames."""
            return observed_ingredients

        @tool
        def get_cooking_actions() -> list[dict[str, Any]]:
            """Return timestamped physical cooking actions and visual states."""
            return observed_actions

        @tool
        def get_timestamped_transcript() -> list[dict[str, Any]]:
            """Return the timestamped speech transcription."""
            return transcript_payload

        agent = Agent(
            model=LocalOllamaStrandsModel(self.settings.ollama_base_url, self.model_name),
            system_prompt=RECIPE_AGENT_SYSTEM_PROMPT,
            tools=[get_observed_ingredients, get_cooking_actions, get_timestamped_transcript],
        )

        prompt = (
            "Synthesize the cooking demonstration into the required structured recipe JSON.\n\n"
            f"TIMESTAMPED TRANSCRIPTION:\n{json.dumps(transcript_payload, indent=2)}\n\n"
            f"TIMESTAMPED VISUAL OBSERVATIONS:\n{json.dumps(observed_actions, indent=2)}\n\n"
            f"EXTRACTED INGREDIENT INFORMATION:\n{json.dumps(observed_ingredients, indent=2)}\n\n"
            "Respond with ONLY the raw JSON object."
        )
        result = agent(prompt)
        return RecipeAgentService._parse_recipe_json(str(result))
