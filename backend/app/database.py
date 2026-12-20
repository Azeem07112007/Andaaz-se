"""SQLite persistence for user cooking preferences, original recipes, and personalized versions."""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Optional

from app.models import (
    AdaptationChange,
    CookingPreferences,
    PersonalizedRecipeResult,
    RecipeSchema,
    ValidationReport,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseService:
    """Thread-safe SQLite repository for Andaaz Se personalization data."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY,
                    servings INTEGER NOT NULL DEFAULT 2,
                    spice_level TEXT NOT NULL DEFAULT 'Medium',
                    oil_preference TEXT NOT NULL DEFAULT 'Normal',
                    salt_preference TEXT NOT NULL DEFAULT 'Normal',
                    taste_preference TEXT NOT NULL DEFAULT 'Balanced',
                    dietary_preference TEXT NOT NULL DEFAULT 'No Restriction',
                    additional_instructions TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS original_recipes (
                    video_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    recipe_name TEXT NOT NULL,
                    recipe_json TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS personalized_recipes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    preferences_json TEXT NOT NULL,
                    adapted_recipe_json TEXT NOT NULL,
                    changes_summary_json TEXT NOT NULL,
                    validation_json TEXT NOT NULL,
                    base_servings_assumed TEXT NOT NULL DEFAULT 'Original video portion',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (video_id) REFERENCES original_recipes(video_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_personalized_video_user
                    ON personalized_recipes (video_id, user_id, id DESC);
                """
            )

    def get_preferences(self, user_id: str) -> CookingPreferences:
        """Return saved default preferences for a user, or defaults if none exist."""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if not row:
                return CookingPreferences()
            return CookingPreferences(
                servings=row["servings"],
                spice_level=row["spice_level"],
                oil_preference=row["oil_preference"],
                salt_preference=row["salt_preference"],
                taste_preference=row["taste_preference"],
                dietary_preference=row["dietary_preference"],
                additional_instructions=row["additional_instructions"],
            )

    def save_preferences(self, user_id: str, prefs: CookingPreferences) -> CookingPreferences:
        """Upsert default cooking preferences for a user."""
        now = _utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_preferences (
                    user_id, servings, spice_level, oil_preference, salt_preference,
                    taste_preference, dietary_preference, additional_instructions, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    servings = excluded.servings,
                    spice_level = excluded.spice_level,
                    oil_preference = excluded.oil_preference,
                    salt_preference = excluded.salt_preference,
                    taste_preference = excluded.taste_preference,
                    dietary_preference = excluded.dietary_preference,
                    additional_instructions = excluded.additional_instructions,
                    updated_at = excluded.updated_at
                """,
                (
                    user_id,
                    prefs.servings,
                    prefs.spice_level,
                    prefs.oil_preference,
                    prefs.salt_preference,
                    prefs.taste_preference,
                    prefs.dietary_preference,
                    prefs.additional_instructions,
                    now,
                ),
            )
        return prefs

    def save_original_recipe(
        self,
        video_id: str,
        user_id: str,
        recipe: RecipeSchema,
        mode: str,
    ) -> None:
        """Persist the original extracted recipe for a video."""
        now = _utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO original_recipes (video_id, user_id, recipe_name, recipe_json, mode, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(video_id) DO UPDATE SET
                    user_id = excluded.user_id,
                    recipe_name = excluded.recipe_name,
                    recipe_json = excluded.recipe_json,
                    mode = excluded.mode
                """,
                (
                    video_id,
                    user_id,
                    recipe.recipe_name,
                    recipe.model_dump_json(),
                    mode,
                    now,
                ),
            )

    def get_original_recipe(self, video_id: str) -> Optional[RecipeSchema]:
        """Load a persisted original recipe if present."""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT recipe_json FROM original_recipes WHERE video_id = ?",
                (video_id,),
            ).fetchone()
            if not row:
                return None
            return RecipeSchema.model_validate_json(row["recipe_json"])

    def save_personalized_recipe(
        self,
        video_id: str,
        user_id: str,
        result: PersonalizedRecipeResult,
    ) -> None:
        """Store a personalized recipe version linked to the original recipe."""
        now = _utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO personalized_recipes (
                    video_id, user_id, preferences_json, adapted_recipe_json,
                    changes_summary_json, validation_json, base_servings_assumed, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    video_id,
                    user_id,
                    result.preferences.model_dump_json(),
                    result.adapted_recipe.model_dump_json(),
                    json.dumps([c.model_dump() for c in result.changes_summary]),
                    result.validation.model_dump_json(),
                    result.base_servings_assumed,
                    now,
                ),
            )

    def get_latest_personalized_recipe(
        self,
        video_id: str,
        user_id: str,
    ) -> Optional[PersonalizedRecipeResult]:
        """Return the most recent personalized recipe version for a video and user."""
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM personalized_recipes
                WHERE video_id = ? AND user_id = ?
                ORDER BY id DESC LIMIT 1
                """,
                (video_id, user_id),
            ).fetchone()
            if not row:
                return None
            return PersonalizedRecipeResult(
                adapted_recipe=RecipeSchema.model_validate_json(row["adapted_recipe_json"]),
                preferences=CookingPreferences.model_validate_json(row["preferences_json"]),
                changes_summary=[
                    AdaptationChange.model_validate(item)
                    for item in json.loads(row["changes_summary_json"])
                ],
                validation=ValidationReport.model_validate_json(row["validation_json"]),
                base_servings_assumed=row["base_servings_assumed"],
            )
