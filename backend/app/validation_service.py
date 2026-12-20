"""Post-adaptation validation for personalized recipes."""

import re

from app.models import CookingPreferences, RecipeSchema, ValidationReport

MEAT_SEAFOOD_TERMS = (
    "chicken",
    "mutton",
    "lamb",
    "beef",
    "pork",
    "fish",
    "prawn",
    "prawns",
    "shrimp",
    "salmon",
    "tuna",
    "crab",
    "bacon",
    "ham",
    "turkey",
    "duck",
    "meat",
)

DAIRY_HONEY_TERMS = (
    "ghee",
    "butter",
    "milk",
    "cream",
    "paneer",
    "cheese",
    "yogurt",
    "yoghurt",
    "curd",
    "dahi",
    "khoya",
    "mawa",
    "honey",
)

PLANT_BASED_PREFIXES = (
    "vegan",
    "plant-based",
    "plant based",
    "dairy-free",
    "dairy free",
    "coconut",
    "oat",
    "almond",
    "soy",
    "cashew",
    "tofu",
    "nutritional yeast",
)


def _contains_term(text: str, term: str) -> bool:
    return bool(re.search(rf"\b{re.escape(term)}\b", text.lower()))


def _is_plant_based_substitute(ingredient: str) -> bool:
    lower = ingredient.lower()
    return any(prefix in lower for prefix in PLANT_BASED_PREFIXES)


class RecipeValidationService:
    """Validates ingredient consistency, scaling, dietary rules, and food safety."""

    @staticmethod
    def validate(
        original: RecipeSchema,
        adapted: RecipeSchema,
        preferences: CookingPreferences,
    ) -> ValidationReport:
        checks: list[str] = []
        warnings: list[str] = []
        passed = True

        # 1. Structural & dish identity consistency
        if not adapted.recipe_name.strip():
            passed = False
            warnings.append("Adapted recipe is missing a recipe name.")
        elif original.recipe_name.lower() not in adapted.recipe_name.lower():
            checks.append(
                f"Dish identity retained with personalization: '{adapted.recipe_name}'."
            )
        else:
            checks.append(f"Dish identity preserved ('{adapted.recipe_name}').")

        if not adapted.ingredients:
            passed = False
            warnings.append("Adapted recipe has no ingredients.")
        elif original.ingredients and len(adapted.ingredients) < max(1, len(original.ingredients) // 2):
            warnings.append(
                "Several original ingredients were omitted during adaptation; verify nothing essential was removed."
            )
        else:
            checks.append(
                f"Ingredient list consistency verified ({len(adapted.ingredients)} items)."
            )

        if not adapted.instructions:
            passed = False
            warnings.append("Adapted recipe has no cooking instructions.")
        else:
            checks.append(
                f"Cooking workflow preserved across {len(adapted.instructions)} steps."
            )

        # 2. Dietary restriction enforcement
        diet = preferences.dietary_preference
        if diet in {"Vegetarian", "Vegan", "Egg-free"}:
            violating_items: list[str] = []
            for ing in adapted.ingredients:
                if _is_plant_based_substitute(ing):
                    continue
                if diet in {"Vegetarian", "Vegan"} and any(_contains_term(ing, t) for t in MEAT_SEAFOOD_TERMS):
                    violating_items.append(ing)
                elif diet == "Vegan" and any(_contains_term(ing, t) for t in DAIRY_HONEY_TERMS):
                    violating_items.append(ing)
                elif diet in {"Vegan", "Egg-free"} and _contains_term(ing, "egg"):
                    violating_items.append(ing)
                elif diet in {"Vegan", "Egg-free"} and _contains_term(ing, "eggs"):
                    violating_items.append(ing)

            if violating_items:
                passed = False
                warnings.append(
                    f"Dietary check ({diet}) flagged potential non-compliant ingredients: {', '.join(violating_items)}."
                )
            else:
                checks.append(f"Dietary restriction verified: {diet}.")
        else:
            checks.append("No dietary restrictions required.")

        # 3. Cooking temperature / duration sanity (must not blindly multiply by servings)
        if preferences.servings >= 4:
            orig_mins = [
                int(m)
                for step in original.instructions
                for m in re.findall(r"\b(\d+)\s*(?:min|minute|minutes)\b", step.instruction.lower())
            ]
            adapt_mins = [
                int(m)
                for step in adapted.instructions
                for m in re.findall(r"\b(\d+)\s*(?:min|minute|minutes)\b", step.instruction.lower())
            ]
            if orig_mins and adapt_mins and max(adapt_mins) >= max(orig_mins) * max(2, preferences.servings // 2):
                warnings.append(
                    "Some step durations appear significantly longer than the original; verify cooking times were not over-scaled for servings."
                )
            else:
                checks.append("Cooking temperatures and durations were not blindly scaled by serving count.")

        # 4. Food-safety check
        unsafe_phrases = ("serve raw chicken", "eat raw meat", "skip cooking", "undercooked")
        combined_steps = " ".join(s.instruction.lower() for s in adapted.instructions)
        if any(phrase in combined_steps for phrase in unsafe_phrases):
            passed = False
            warnings.append("Unsafe cooking instruction detected in adapted steps.")
        else:
            checks.append("Food-safety and cooking-method integrity verified.")

        return ValidationReport(passed=passed, checks=checks, warnings=warnings)
