"""Google Gemini API services for multimodal frame analysis and Strands Agent recipe synthesis."""

import base64
import json
import logging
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
from app.video_service import ExtractedFrame
from app.vision_service import VISION_SYSTEM_PROMPT, VisionService

logger = logging.getLogger("andaaz_se.gemini")

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _extract_gemini_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates", [])
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {payload}")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "\n".join(p.get("text", "") for p in parts if "text" in p).strip()
    if not text:
        raise RuntimeError(f"Gemini returned empty text response: {payload}")
    return text


class GeminiVisionService:
    """Analyzes extracted video frames using the Gemini multimodal generateContent API."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key.strip():
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        self.api_key = settings.gemini_api_key.strip()
        self.model = settings.gemini_model.strip() or "gemini-2.5-flash"

    def analyze_frames(
        self,
        frames: list[ExtractedFrame],
        batch_size: int = 4,
    ) -> list[VisualObservation]:
        observations: list[VisualObservation] = []
        url = f"{GEMINI_API_BASE}/{self.model}:generateContent?key={self.api_key}"

        for i in range(0, len(frames), batch_size):
            batch = frames[i : i + batch_size]
            frame_index_map = {f.index: f for f in batch}

            prompt_lines = [
                "Analyze the following cooking video frames in order.",
                "Return ONLY a valid JSON array with one object per frame using this exact schema:",
                '[{"frame_index": 0, "timestamp": "00:02", "action": "...", '
                '"ingredients_visible": ["..."], "visual_state": "...", "confidence": "high|medium|low"}]',
                "",
                "Frames:",
            ]
            for frame in batch:
                prompt_lines.append(f"- frame_index={frame.index}, timestamp={frame.timestamp_str}")

            parts: list[dict[str, Any]] = [{"text": "\n".join(prompt_lines)}]
            for frame in batch:
                parts.append({"text": f"Frame {frame.index} at {frame.timestamp_str}:"})
                parts.append(
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": base64.b64encode(frame.jpeg_bytes).decode("ascii"),
                        }
                    }
                )

            try:
                with httpx.Client(timeout=90.0) as client:
                    res = client.post(
                        url,
                        json={
                            "system_instruction": {"parts": [{"text": VISION_SYSTEM_PROMPT}]},
                            "contents": [{"role": "user", "parts": parts}],
                            "generationConfig": {
                                "temperature": 0.1,
                                "maxOutputTokens": 4096,
                                "responseMimeType": "application/json",
                            },
                        },
                    )
                    if res.status_code >= 400:
                        raise RuntimeError(f"HTTP {res.status_code}: {res.text[:400]}")
                    raw_text = _extract_gemini_text(res.json())
            except Exception as exc:
                raise RuntimeError(f"Gemini vision analysis failed: {exc}") from exc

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


class GeminiStrandsModel(Model):
    """Strands Model adapter backed by Google Gemini generateContent API."""

    def __init__(self, api_key: str, model_id: str) -> None:
        self.api_key = api_key
        self.model_id = model_id

    def update_config(self, **model_config: Any) -> None:
        if "model_id" in model_config:
            self.model_id = str(model_config["model_id"])

    def get_config(self) -> dict[str, Any]:
        return {"model_id": self.model_id}

    async def stream(
        self,
        messages: Messages,
        tool_specs: Optional[list[ToolSpec]] = None,
        system_prompt: Optional[str] = None,
        *,
        tool_choice: Any = None,
        **kwargs: Any,
    ) -> AsyncGenerator[StreamEvent, None]:
        contents: list[dict[str, Any]] = []
        for msg in messages:
            text_parts = [
                block["text"]
                for block in msg.get("content", [])
                if isinstance(block, dict) and "text" in block
            ]
            if text_parts:
                role = "model" if msg["role"] == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": "\n".join(text_parts)}]})

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 4096,
                "responseMimeType": "application/json",
            },
        }
        if system_prompt:
            body["system_instruction"] = {"parts": [{"text": system_prompt}]}

        url = f"{GEMINI_API_BASE}/{self.model_id}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=120.0) as client:
            res = await client.post(url, json=body)
            if res.status_code >= 400:
                raise RuntimeError(f"Gemini API error HTTP {res.status_code}: {res.text[:400]}")
            content = _extract_gemini_text(res.json())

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
        raise NotImplementedError("Use JSON text parsing for GeminiStrandsModel.")


class GeminiRecipeAgentService:
    """Runs Strands Agent over Gemini API to synthesize structured RecipeSchema JSON."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key.strip():
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        self.api_key = settings.gemini_api_key.strip()
        self.model_id = settings.gemini_model.strip() or "gemini-2.5-flash"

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
            model=GeminiStrandsModel(self.api_key, self.model_id),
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
