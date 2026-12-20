"""Amazon Bedrock multimodal vision service for analyzing extracted cooking video frames."""

import json
import re
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.models import VisualObservation
from app.video_service import ExtractedFrame


VISION_SYSTEM_PROMPT = (
    "You are an expert culinary vision analyst. Inspect each timestamped frame from a "
    "cooking demonstration video and describe ONLY what is directly observable. "
    "Never invent exact weights, temperatures, or hidden ingredients. "
    "Focus on physical cooking actions, visible ingredients, and visual cooking cues "
    "(texture, colour, sizzling, bubbling, browning, thickness, consistency)."
)


class VisionService:
    """Analyzes sampled video frames using Amazon Bedrock Converse multimodal API."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = settings.build_boto3_session()
        self.client = self.session.client("bedrock-runtime", region_name=settings.aws_region)

    def analyze_frames(
        self,
        frames: list[ExtractedFrame],
        batch_size: int = 4,
    ) -> list[VisualObservation]:
        """Send frames in small batches to Amazon Bedrock and return timestamped observations."""
        observations: list[VisualObservation] = []

        for i in range(0, len(frames), batch_size):
            batch = frames[i : i + batch_size]
            batch_obs = self._analyze_batch(batch)
            observations.extend(batch_obs)

        return observations

    def _analyze_batch(self, batch: list[ExtractedFrame]) -> list[VisualObservation]:
        content_blocks: list[dict[str, Any]] = []
        frame_index_map = {frame.index: frame for frame in batch}

        intro_lines = [
            "Analyze the following cooking video frames in order.",
            "Return ONLY a valid JSON array with one object per frame using this exact schema:",
            '[{"frame_index": 0, "timestamp": "00:02", "action": "...", '
            '"ingredients_visible": ["..."], "visual_state": "...", "confidence": "high|medium|low"}]',
            "",
            "Frames:",
        ]
        for frame in batch:
            intro_lines.append(f"- frame_index={frame.index}, timestamp={frame.timestamp_str}")

        content_blocks.append({"text": "\n".join(intro_lines)})

        for frame in batch:
            content_blocks.append({"text": f"Frame {frame.index} at {frame.timestamp_str}:"})
            content_blocks.append(
                {
                    "image": {
                        "format": "jpeg",
                        "source": {"bytes": frame.jpeg_bytes},
                    }
                }
            )

        try:
            response = self.client.converse(
                modelId=self.settings.bedrock_vision_model_id,
                system=[{"text": VISION_SYSTEM_PROMPT}],
                messages=[{"role": "user", "content": content_blocks}],
                inferenceConfig={"maxTokens": 1500, "temperature": 0.1},
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError(f"Amazon Bedrock vision analysis failed: {exc}") from exc

        output_parts = response.get("output", {}).get("message", {}).get("content", [])
        raw_text = "\n".join(part.get("text", "") for part in output_parts if "text" in part).strip()
        parsed_items = self._extract_json_array(raw_text)

        results: list[VisualObservation] = []
        for pos, item in enumerate(parsed_items):
            fallback_frame = batch[min(pos, len(batch) - 1)]
            f_idx = int(item.get("frame_index", fallback_frame.index))
            matched_frame = frame_index_map.get(f_idx, fallback_frame)
            confidence = str(item.get("confidence", "medium")).lower()
            if confidence not in {"high", "medium", "low"}:
                confidence = "medium"

            results.append(
                VisualObservation(
                    timestamp=str(item.get("timestamp") or matched_frame.timestamp_str),
                    timestamp_seconds=matched_frame.timestamp_seconds,
                    frame_index=matched_frame.index,
                    action=str(item.get("action") or "Cooking action observed"),
                    ingredients_visible=[str(x) for x in item.get("ingredients_visible", []) if str(x).strip()],
                    visual_state=str(item.get("visual_state") or "No distinct visual cue noted"),
                    confidence=confidence,  # type: ignore[arg-type]
                )
            )
        return results

    @staticmethod
    def _extract_json_array(raw_text: str) -> list[dict[str, Any]]:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE | re.MULTILINE)
        match = re.search(r"\[.*\]", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Bedrock vision response did not contain a JSON array: {raw_text[:300]}")
        data = json.loads(match.group(0))
        if not isinstance(data, list):
            raise ValueError("Parsed Bedrock vision JSON is not a list.")
        return data
