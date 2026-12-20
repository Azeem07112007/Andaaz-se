"""Strands Agents orchestration for synthesizing audio transcription and visual observations into structured recipe JSON."""

import json
import re
from typing import Any

from strands import Agent, tool
from strands.models import BedrockModel

from app.config import Settings
from app.models import RecipeSchema, TranscriptSegment, VisualObservation


RECIPE_AGENT_SYSTEM_PROMPT = """You are Andaaz Se, an AI culinary systems architect that converts multimodal cooking video evidence into beginner-friendly, accurate, structured recipes.

You MUST combine BOTH:
1. Timestamped speech transcription (what the cook says).
2. Timestamped visual observations (what the cook physically does, visible ingredients, and visual cues like texture, colour, sizzling, browning, consistency).

STRICT ACCURACY RULES:
- NEVER invent exact quantities, weights, temperatures, or cooking durations when they are not spoken or clearly visible in the video.
- When a quantity, temperature, or duration is unknown or only roughly visible, state that clearly (e.g., "Salt (amount not specified)", "Unknown from video") and add an entry to "uncertain_details".
- Output ONLY valid JSON matching this exact schema:
{
  "recipe_name": "",
  "description": "",
  "ingredients": [],
  "preparation_time": "",
  "cooking_time": "",
  "instructions": [
    {
      "step": 1,
      "timestamp": "",
      "instruction": "",
      "visual_cue": "",
      "ingredients_used": [],
      "confidence": "high|medium|low"
    }
  ],
  "uncertain_details": []
}
"""


class RecipeAgentService:
    """Orchestrates Strands Agent over Amazon Bedrock to produce structured RecipeSchema JSON."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.boto_session = settings.build_boto3_session()

    def generate_recipe(
        self,
        transcript: list[TranscriptSegment],
        visual_observations: list[VisualObservation],
    ) -> RecipeSchema:
        """Run the Strands Agent to fuse multimodal inputs into a validated RecipeSchema."""
        observed_ingredients = sorted(
            {ing for obs in visual_observations for ing in obs.ingredients_visible if ing.strip()}
        )
        observed_actions = [
            {"timestamp": obs.timestamp, "action": obs.action, "visual_state": obs.visual_state, "confidence": obs.confidence}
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
            """Return the timestamped speech transcription from Amazon Transcribe."""
            return transcript_payload

        model = BedrockModel(
            boto_session=self.boto_session,
            model_id=self.settings.bedrock_agent_model_id,
            temperature=0.1,
        )

        agent = Agent(
            model=model,
            system_prompt=RECIPE_AGENT_SYSTEM_PROMPT,
            tools=[get_observed_ingredients, get_cooking_actions, get_timestamped_transcript],
        )

        prompt = (
            "Synthesize the cooking demonstration into the required structured recipe JSON.\n\n"
            f"TIMESTAMPED TRANSCRIPTION:\n{json.dumps(transcript_payload, indent=2)}\n\n"
            f"TIMESTAMPED VISUAL OBSERVATIONS:\n{json.dumps(observed_actions, indent=2)}\n\n"
            f"EXTRACTED INGREDIENT INFORMATION:\n{json.dumps(observed_ingredients, indent=2)}\n\n"
            "Use your tools if you need to cross-check any timeline details, then respond with ONLY the raw JSON object."
        )

        result = agent(prompt)
        return self._parse_recipe_json(str(result))

    @staticmethod
    def _parse_recipe_json(raw_text: str) -> RecipeSchema:
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text.strip(), flags=re.IGNORECASE | re.MULTILINE)
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Strands Agent output did not contain a valid JSON object: {raw_text[:300]}")
        data = json.loads(match.group(0), strict=False)
        for idx, step in enumerate(data.get("instructions", []), start=1):
            if isinstance(step, dict):
                step.setdefault("step", idx)
                if not step.get("visual_cue"):
                    step["visual_cue"] = str(
                        step.get("visual_cues") or step.get("visual_state") or ""
                    )
                conf = str(step.get("confidence", "medium")).lower()
                step["confidence"] = conf if conf in {"high", "medium", "low"} else "medium"
        return RecipeSchema.model_validate(data)
