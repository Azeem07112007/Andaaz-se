"""AI-powered 'Cook It Your Way' recipe adaptation module."""

import json
import logging
import re
from typing import Any, Literal

import httpx
from strands import Agent
from strands.models import BedrockModel

from app.agent_service import RecipeAgentService
from app.config import Settings
from app.gemini_services import GeminiStrandsModel
from app.local_services import resolve_ollama_text_model
from app.models import (
    AdaptationChange,
    CookingPreferences,
    PersonalizedRecipeResult,
    RecipeSchema,
)
from app.validation_service import RecipeValidationService

logger = logging.getLogger("andaaz_se.adaptation")

ADAPTATION_SYSTEM_PROMPT = """You are Andaaz Se's Culinary Personalization Architect ("Cook It Your Way").
You receive an ALREADY EXTRACTED original recipe from a cooking video and the user's personal cooking preferences.

Your job is to adapt the recipe to match the user's preferences while preserving the identity, authenticity, and cooking method of the original dish.

STRICT ADAPTATION RULES:
1. Scale ingredient quantities to match the requested `servings`. Assume the original video recipe yields ~2 servings unless the original recipe explicitly states a serving count; state your assumption in `base_servings_assumed`.
2. When original ingredient quantities are uncertain or unavailable (e.g. "Salt (amount not specified)", "to taste"), DO NOT invent exact gram weights—clearly label your adapted guidance as an estimate or preference adjustment (e.g., "Salt (estimated, reduced for low-salt preference)").
3. Adjust spice quantities (chili, black pepper, garam masala, green chilies, etc.) to match `spice_level` (`Very Mild`, `Mild`, `Medium`, `Spicy`, `Extra Spicy`).
4. Adjust cooking oil/ghee/butter for `oil_preference` (`Less`, `Normal`, `More`) and salt for `salt_preference` (`Low`, `Moderate`, `Normal`).
5. Adapt `taste_preference` (`Balanced`, `Tangy`, `Sweet`, `Savory`) subtly while preserving the original dish's identity.
6. Strictly respect `dietary_preference` (`No Restriction`, `Vegetarian`, `Vegan`, `Egg-free`). Provide reasonable, authentic culinary substitutions ONLY when necessary (e.g., tofu for paneer or oil for ghee in Vegan mode).
7. Preserve the original cooking method, step order, and video timestamps wherever possible.
8. DO NOT blindly scale cooking temperatures or cooking durations by serving size!
9. Preserve food-safety instructions (never suggest unsafe cooking shortcuts).

Output ONLY valid JSON matching this exact schema:
{
  "base_servings_assumed": "2 servings (estimated from video)",
  "adapted_recipe": {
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
  },
  "changes_summary": [
    {
      "category": "servings|spice|oil|salt|taste|dietary|method|notes",
      "title": "Short label of what changed",
      "detail": "Clear explanation of the adjustment"
    }
  ]
}
"""


class RecipeAdaptationService:
    """Adapts an extracted RecipeSchema according to CookingPreferences using the active AI provider."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def adapt_recipe(
        self,
        original_recipe: RecipeSchema,
        preferences: CookingPreferences,
        mode: Literal["aws", "gemini", "local"],
    ) -> PersonalizedRecipeResult:
        """Run AI adaptation and post-adaptation validation."""
        prompt = self._build_prompt(original_recipe, preferences)

        if mode == "aws":
            raw_text = self._run_bedrock(prompt)
        elif mode == "gemini":
            raw_text = self._run_gemini(prompt)
        else:
            raw_text = self._run_ollama(prompt)

        parsed = self._parse_adaptation_json(raw_text)
        adapted_recipe = RecipeSchema.model_validate(parsed["adapted_recipe"])
        changes_summary = [
            AdaptationChange.model_validate(item)
            for item in parsed.get("changes_summary", [])
            if isinstance(item, dict)
        ]
        base_servings = str(parsed.get("base_servings_assumed") or "2 servings (estimated from video)")

        validation = RecipeValidationService.validate(
            original=original_recipe,
            adapted=adapted_recipe,
            preferences=preferences,
        )

        return PersonalizedRecipeResult(
            adapted_recipe=adapted_recipe,
            preferences=preferences,
            changes_summary=changes_summary,
            validation=validation,
            base_servings_assumed=base_servings,
        )

    @staticmethod
    def _build_prompt(original_recipe: RecipeSchema, preferences: CookingPreferences) -> str:
        return (
            "Adapt the following extracted recipe to the user's cooking preferences.\n\n"
            f"ORIGINAL EXTRACTED RECIPE:\n{original_recipe.model_dump_json(indent=2)}\n\n"
            f"USER COOKING PREFERENCES:\n{preferences.model_dump_json(indent=2)}\n\n"
            "Respond with ONLY the raw JSON object matching the required schema."
        )

    def _run_bedrock(self, prompt: str) -> str:
        model = BedrockModel(
            boto_session=self.settings.build_boto3_session(),
            model_id=self.settings.bedrock_agent_model_id,
            temperature=0.15,
        )
        agent = Agent(model=model, system_prompt=ADAPTATION_SYSTEM_PROMPT)
        return str(agent(prompt))

    def _run_gemini(self, prompt: str) -> str:
        if not self.settings.gemini_api_key.strip():
            raise RuntimeError("GEMINI_API_KEY is not configured for recipe adaptation.")
        model_id = self.settings.gemini_model.strip() or "gemini-2.5-flash"
        agent = Agent(
            model=GeminiStrandsModel(self.settings.gemini_api_key.strip(), model_id),
            system_prompt=ADAPTATION_SYSTEM_PROMPT,
        )
        return str(agent(prompt))

    def _run_ollama(self, prompt: str) -> str:
        model_name = resolve_ollama_text_model(self.settings)
        url = f"{self.settings.ollama_base_url.rstrip('/')}/api/chat"
        with httpx.Client(timeout=120.0) as client:
            res = client.post(
                url,
                json={
                    "model": model_name,
                    "stream": False,
                    "format": "json",
                    "messages": [
                        {"role": "system", "content": ADAPTATION_SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            res.raise_for_status()
            return str(res.json().get("message", {}).get("content", ""))

    @staticmethod
    def _parse_adaptation_json(raw_text: str) -> dict[str, Any]:
        cleaned = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            raw_text.strip(),
            flags=re.IGNORECASE | re.MULTILINE,
        )
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Adaptation output did not contain valid JSON: {raw_text[:300]}")
        data = json.loads(match.group(0), strict=False)

        adapted = data.get("adapted_recipe")
        if not isinstance(adapted, dict):
            raise ValueError("Adaptation JSON missing 'adapted_recipe' object.")

        # Reuse existing RecipeSchema normalization for step fields
        normalized_recipe = RecipeAgentService._parse_recipe_json(json.dumps(adapted))
        data["adapted_recipe"] = normalized_recipe.model_dump()

        valid_categories = {"servings", "spice", "oil", "salt", "taste", "dietary", "method", "notes"}
        clean_changes: list[dict[str, str]] = []
        for item in data.get("changes_summary", []):
            if isinstance(item, dict):
                cat = str(item.get("category", "notes")).lower()
                if cat not in valid_categories:
                    cat = "notes"
                clean_changes.append(
                    {
                        "category": cat,
                        "title": str(item.get("title") or "Recipe adjustment"),
                        "detail": str(item.get("detail") or ""),
                    }
                )
        data["changes_summary"] = clean_changes
        return data
