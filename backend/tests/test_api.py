"""API and pipeline tests for the Andaaz Se backend (no hardcoded sample recipes)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import (
    CookingPreferences,
    RecipeInstruction,
    RecipeSchema,
    TranscriptSegment,
    VisualObservation,
)
from app.transcribe_service import TranscribeService
from app.validation_service import RecipeValidationService


def test_health_endpoint_local_fallback_mode(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="auto",
        ai_provider="local",
        gemini_api_key="",
        aws_access_key_id="",
        aws_secret_access_key="",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)
    client = TestClient(app)

    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["mode"] == "local"
    assert body["aws_credentials_detected"] is False


def test_demo_mode_false_enforces_aws_credentials(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="false",
        aws_access_key_id="",
        aws_secret_access_key="",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)
    client = TestClient(app)

    res = client.post(
        "/api/upload",
        files={"file": ("gajar_halwa.mp4", b"fake-mp4-bytes", "video/mp4")},
    )
    assert res.status_code == 503
    assert "DEMO_MODE=false" in res.json()["detail"]


def test_local_pipeline_never_returns_hardcoded_recipe_on_unavailable_vision(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="auto",
        ai_provider="local",
        gemini_api_key="",
        aws_access_key_id="",
        aws_secret_access_key="",
        ollama_base_url="http://127.0.0.1:59999",  # unreachable
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)

    with (
        patch("app.pipeline.extract_audio_wav", return_value=None),
        patch("app.pipeline.extract_representative_frames", return_value=[MagicMock()]),
        TestClient(app) as client,
    ):
        upload_res = client.post(
            "/api/upload",
            files={"file": ("gajar_ka_halwa.mp4", b"video-bytes", "video/mp4")},
        )
        assert upload_res.status_code == 200
        video_id = upload_res.json()["video_id"]

        proc_res = client.post(f"/api/process/{video_id}")
        assert proc_res.status_code == 200

        status_res = client.get(f"/api/status/{video_id}")
        assert status_res.status_code == 200
        status_data = status_res.json()
        assert status_data["status"] == "failed"
        assert status_data["progress"] < 100
        assert "visual frame analysis cannot be completed" in status_data["error"]

        result_res = client.get(f"/api/result/{video_id}")
        assert result_res.status_code == 500


def test_upload_rejects_non_mp4(tmp_path: Path) -> None:
    settings = Settings(demo_mode="auto", temp_dir=str(tmp_path))
    app = create_app(settings)
    client = TestClient(app)

    res = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 400


def test_aws_pipeline_end_to_end_with_mocked_aws_services(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="false",
        aws_access_key_id="test-key",
        aws_secret_access_key="test-secret",
        s3_bucket_name="my-test-bucket",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)

    mock_transcript = [
        TranscriptSegment(
            start_time="00:00",
            end_time="00:05",
            start_seconds=0.0,
            end_seconds=5.0,
            text="Grate red carrots and cook them in ghee.",
        )
    ]
    mock_visual = [
        VisualObservation(
            timestamp="00:02",
            timestamp_seconds=2.0,
            frame_index=0,
            action="Sauteing grated red carrots in melted ghee",
            ingredients_visible=["grated carrots", "ghee"],
            visual_state="Carrots softening and releasing moisture",
            confidence="high",
        )
    ]
    mock_recipe = RecipeSchema(
        recipe_name="Gajar Ka Halwa",
        description="Traditional slow-cooked carrot pudding.",
        ingredients=["Grated red carrots", "Ghee"],
        preparation_time="Unknown from video",
        cooking_time="Unknown from video",
        instructions=[
            RecipeInstruction(
                step=1,
                timestamp="00:00 - 00:05",
                instruction="Saute grated carrots in ghee.",
                visual_cue="Carrots soften and turn glossy.",
                ingredients_used=["Grated red carrots", "Ghee"],
                confidence="high",
            )
        ],
        uncertain_details=["Exact weight of carrots not specified."],
    )

    with (
        patch("app.main.S3StorageService") as mock_s3_cls,
        patch("app.pipeline.S3StorageService", mock_s3_cls),
        patch("app.pipeline.extract_audio_wav", return_value=tmp_path / "audio.wav"),
        patch("app.pipeline.extract_representative_frames", return_value=[MagicMock()]),
        patch("app.pipeline.TranscribeService") as mock_transcribe_cls,
        patch("app.pipeline.VisionService") as mock_vision_cls,
        patch("app.pipeline.RecipeAgentService") as mock_agent_cls,
        TestClient(app) as client,
    ):
        mock_s3 = MagicMock()
        mock_s3.upload_video.return_value = ("uploads/v1/halwa.mp4", "s3://my-test-bucket/uploads/v1/halwa.mp4")
        mock_s3.upload_file.return_value = "s3://my-test-bucket/uploads/v1/audio.wav"
        mock_s3_cls.return_value = mock_s3

        async def fake_transcribe(**kwargs: object) -> list[TranscriptSegment]:
            return mock_transcript

        mock_transcribe_cls.return_value.transcribe_s3_media = fake_transcribe
        mock_vision_cls.return_value.analyze_frames.return_value = mock_visual
        mock_agent_cls.return_value.generate_recipe.return_value = mock_recipe

        upload_res = client.post(
            "/api/upload",
            files={"file": ("halwa.mp4", b"video-bytes", "video/mp4")},
        )
        assert upload_res.status_code == 200
        video_id = upload_res.json()["video_id"]
        assert upload_res.json()["mode"] == "aws"

        client.post(f"/api/process/{video_id}")
        status_res = client.get(f"/api/status/{video_id}")
        assert status_res.status_code == 200
        assert status_res.json()["status"] == "completed"
        assert status_res.json()["progress"] == 100

        result_res = client.get(f"/api/result/{video_id}")
        assert result_res.status_code == 200
        assert result_res.json()["recipe"]["recipe_name"] == "Gajar Ka Halwa"


def test_gemini_pipeline_mode_with_mocked_gemini(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="auto",
        ai_provider="gemini",
        gemini_api_key="test-gemini-key",
        gemini_model="gemini-2.5-flash",
        aws_access_key_id="",
        aws_secret_access_key="",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)

    mock_transcript = [
        TranscriptSegment(
            start_time="00:00",
            end_time="00:05",
            start_seconds=0.0,
            end_seconds=5.0,
            text="Cook grated carrots with ghee and milk.",
        )
    ]
    mock_visual = [
        VisualObservation(
            timestamp="00:02",
            timestamp_seconds=2.0,
            frame_index=0,
            action="Simmering grated carrots in milk",
            ingredients_visible=["grated carrots", "milk"],
            visual_state="Carrots softening as milk reduces",
            confidence="high",
        )
    ]
    mock_recipe = RecipeSchema(
        recipe_name="Gajar Ka Halwa",
        description="Slow-cooked carrot halwa.",
        ingredients=["Grated carrots", "Milk", "Ghee"],
        preparation_time="Unknown from video",
        cooking_time="Unknown from video",
        instructions=[
            RecipeInstruction(
                step=1,
                timestamp="00:00 - 00:05",
                instruction="Simmer grated carrots with ghee and milk.",
                visual_cue="Carrots soften as milk reduces.",
                ingredients_used=["Grated carrots", "Milk", "Ghee"],
                confidence="high",
            )
        ],
        uncertain_details=["Exact quantities not stated."],
    )

    with (
        patch("app.pipeline.extract_audio_wav", return_value=tmp_path / "audio.wav"),
        patch("app.pipeline.extract_representative_frames", return_value=[MagicMock()]),
        patch("app.pipeline.LocalWhisperService") as mock_whisper_cls,
        patch("app.pipeline.GeminiVisionService") as mock_gvision_cls,
        patch("app.pipeline.GeminiRecipeAgentService") as mock_gagent_cls,
        TestClient(app) as client,
    ):
        mock_whisper_cls.return_value.transcribe.return_value = mock_transcript
        mock_gvision_cls.return_value.analyze_frames.return_value = mock_visual
        mock_gagent_cls.return_value.generate_recipe.return_value = mock_recipe

        up = client.post("/api/upload", files={"file": ("halwa.mp4", b"bytes", "video/mp4")})
        assert up.status_code == 200
        assert up.json()["mode"] == "gemini"
        vid = up.json()["video_id"]

        client.post(f"/api/process/{vid}")
        res = client.get(f"/api/result/{vid}")
        assert res.status_code == 200
        assert res.json()["mode"] == "gemini"
        assert res.json()["recipe"]["recipe_name"] == "Gajar Ka Halwa"


def test_transcribe_payload_parser() -> None:
    sample_payload = {
        "results": {
            "audio_segments": [
                {"start_time": "0.5", "end_time": "4.2", "transcript": "Heat two spoons of oil."},
                {"start_time": "4.5", "end_time": "9.0", "transcript": "Add cumin seeds."},
            ]
        }
    }
    segments = TranscribeService.parse_transcribe_payload(sample_payload)
    assert len(segments) == 2
    assert segments[0].start_time == "00:00"
    assert segments[0].end_time == "00:04"
    assert segments[0].text == "Heat two spoons of oil."



def test_user_preferences_persistence_per_user(tmp_path: Path) -> None:
    settings = Settings(demo_mode="auto", ai_provider="local", temp_dir=str(tmp_path))
    app = create_app(settings)
    client = TestClient(app)

    # Default preferences for new user
    res_default = client.get("/api/preferences", headers={"X-User-Id": "chef-a"})
    assert res_default.status_code == 200
    assert res_default.json()["servings"] == 2
    assert res_default.json()["spice_level"] == "Medium"

    # Save custom profile for chef-a
    custom = {
        "servings": 5,
        "spice_level": "Spicy",
        "oil_preference": "Less",
        "salt_preference": "Low",
        "taste_preference": "Tangy",
        "dietary_preference": "Vegetarian",
        "additional_instructions": "Use minimal red chili powder.",
    }
    put_res = client.put("/api/preferences", json=custom, headers={"X-User-Id": "chef-a"})
    assert put_res.status_code == 200
    assert put_res.json()["servings"] == 5

    # Reloaded for chef-a, untouched for chef-b
    assert client.get("/api/preferences", headers={"X-User-Id": "chef-a"}).json()["spice_level"] == "Spicy"
    assert client.get("/api/preferences", headers={"X-User-Id": "chef-b"}).json()["spice_level"] == "Medium"


def test_personalize_multiple_servings_and_spice_without_overwriting_profile(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="auto",
        ai_provider="gemini",
        gemini_api_key="test-key",
        aws_access_key_id="",
        aws_secret_access_key="",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)

    original_recipe = RecipeSchema(
        recipe_name="Paneer Tikka Masala",
        description="Rich spiced paneer curry.",
        ingredients=["200g Paneer", "2 tbsp Oil", "1 tsp Red chili powder", "Salt (amount not specified)"],
        preparation_time="15 minutes",
        cooking_time="20 minutes",
        instructions=[
            RecipeInstruction(
                step=1,
                timestamp="00:05",
                instruction="Saute paneer cubes in oil for 5 minutes until golden.",
                visual_cue="Light golden crust on paneer.",
                ingredients_used=["200g Paneer", "2 tbsp Oil"],
                confidence="high",
            )
        ],
        uncertain_details=["Exact salt quantity not stated."],
    )

    def fake_gemini_adapt(self: object, prompt: str) -> str:
        # Echo back scaling/spice based on the actual prompt passed
        import json as _json
        is_six = '"servings": 6' in prompt
        is_mild = '"spice_level": "Very Mild"' in prompt
        servings_label = "6 servings" if is_six else "4 servings"
        spice_note = "1/4 tsp Red chili powder (reduced for Very Mild)" if is_mild else "2 tsp Red chili powder (Extra Spicy)"
        payload = {
            "base_servings_assumed": "2 servings (estimated from video)",
            "adapted_recipe": {
                "recipe_name": "Paneer Tikka Masala",
                "description": f"Adapted for {servings_label}.",
                "ingredients": [
                    f"{'600g' if is_six else '400g'} Paneer",
                    f"{'3 tbsp' if is_six else '2 tbsp'} Oil (adjusted for Less oil)",
                    spice_note,
                    "Salt (estimated, reduced for Low salt preference)",
                ],
                "preparation_time": "15 minutes",
                "cooking_time": "20 minutes",
                "instructions": [
                    {
                        "step": 1,
                        "timestamp": "00:05",
                        "instruction": "Saute paneer cubes in oil for 5 minutes until golden.",
                        "visual_cue": "Light golden crust on paneer.",
                        "ingredients_used": ["Paneer", "Oil"],
                        "confidence": "high",
                    }
                ],
                "uncertain_details": ["Salt scaled as an estimate since original quantity was unspecified."],
            },
            "changes_summary": [
                {
                    "category": "servings",
                    "title": f"Scaled ingredients for {servings_label}",
                    "detail": "Increased paneer proportionally while keeping cooking time unchanged.",
                },
                {
                    "category": "spice",
                    "title": "Adjusted chili level",
                    "detail": spice_note,
                },
            ],
        }
        return _json.dumps(payload)

    with (
        patch("app.pipeline.extract_audio_wav", return_value=None),
        patch("app.pipeline.extract_representative_frames", return_value=[MagicMock()]),
        patch("app.pipeline.GeminiVisionService") as mock_gvision_cls,
        patch("app.pipeline.GeminiRecipeAgentService") as mock_gagent_cls,
        patch("app.adaptation_service.RecipeAdaptationService._run_gemini", fake_gemini_adapt),
        TestClient(app) as client,
    ):
        mock_gvision_cls.return_value.analyze_frames.return_value = []
        mock_gagent_cls.return_value.generate_recipe.return_value = original_recipe

        # Save default profile with 2 servings & Medium spice
        client.put(
            "/api/preferences",
            json=CookingPreferences(servings=2, spice_level="Medium").model_dump(),
            headers={"X-User-Id": "user-1"},
        )

        up = client.post(
            "/api/upload",
            files={"file": ("paneer.mp4", b"video-bytes", "video/mp4")},
            headers={"X-User-Id": "user-1"},
        )
        vid = up.json()["video_id"]

        # Process with per-video 6 servings & Very Mild spice (save_as_default=False)
        client.post(
            f"/api/process/{vid}",
            json={
                "preferences": CookingPreferences(
                    servings=6,
                    spice_level="Very Mild",
                    oil_preference="Less",
                    salt_preference="Low",
                ).model_dump(),
                "save_as_default": False,
            },
            headers={"X-User-Id": "user-1"},
        )

        res = client.get(f"/api/result/{vid}", headers={"X-User-Id": "user-1"})
        assert res.status_code == 200
        body = res.json()
        assert body["recipe"]["recipe_name"] == "Paneer Tikka Masala"
        assert body["personalized"]["preferences"]["servings"] == 6
        assert "600g Paneer" in body["personalized"]["adapted_recipe"]["ingredients"]
        assert body["personalized"]["validation"]["passed"] is True

        # Saved default profile must remain 2 servings / Medium
        saved = client.get("/api/preferences", headers={"X-User-Id": "user-1"}).json()
        assert saved["servings"] == 2
        assert saved["spice_level"] == "Medium"

        # Re-personalize on the fly for 4 servings & Extra Spicy
        re_res = client.post(
            f"/api/personalize/{vid}",
            json={
                "preferences": CookingPreferences(servings=4, spice_level="Extra Spicy").model_dump(),
                "save_as_default": False,
            },
            headers={"X-User-Id": "user-1"},
        )
        assert re_res.status_code == 200
        assert "400g Paneer" in re_res.json()["adapted_recipe"]["ingredients"]


def test_validation_catches_non_vegan_and_allows_plant_substitutes() -> None:
    original = RecipeSchema(
        recipe_name="Palak Paneer",
        ingredients=["200g Paneer", "2 tbsp Ghee", "Spinach"],
        instructions=[RecipeInstruction(step=1, instruction="Cook spinach for 8 minutes.")],
    )
    bad_adapted = RecipeSchema(
        recipe_name="Palak Paneer",
        ingredients=["200g Paneer", "2 tbsp Ghee", "Spinach"],
        instructions=[RecipeInstruction(step=1, instruction="Cook spinach for 8 minutes.")],
    )
    vegan_prefs = CookingPreferences(servings=2, dietary_preference="Vegan")
    bad_report = RecipeValidationService.validate(original, bad_adapted, vegan_prefs)
    assert bad_report.passed is False
    assert any("Vegan" in w for w in bad_report.warnings)

    good_adapted = RecipeSchema(
        recipe_name="Palak Tofu (Vegan Palak Paneer)",
        ingredients=["200g Tofu", "2 tbsp Coconut oil", "Spinach"],
        instructions=[RecipeInstruction(step=1, instruction="Cook spinach for 8 minutes.")],
    )
    good_report = RecipeValidationService.validate(original, good_adapted, vegan_prefs)
    assert good_report.passed is True



def test_youtube_upload_endpoint_and_language_option(tmp_path: Path) -> None:
    settings = Settings(
        demo_mode="auto",
        ai_provider="local",
        aws_access_key_id="",
        aws_secret_access_key="",
        temp_dir=str(tmp_path),
    )
    app = create_app(settings)
    client = TestClient(app)

    # Rejects non-YouTube URLs
    bad_res = client.post("/api/upload-youtube", json={"url": "https://example.com/video.mp4"})
    assert bad_res.status_code == 400

    # Accepts valid YouTube URL when downloader succeeds
    fake_mp4 = tmp_path / "sample_recipe.mp4"
    fake_mp4.write_bytes(b"fake-mp4-content")

    with patch("app.main.download_youtube_video", return_value=(fake_mp4, "Tamil Sambar Recipe")):
        ok_res = client.post(
            "/api/upload-youtube",
            json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        )
        assert ok_res.status_code == 200
        vid = ok_res.json()["video_id"]
        assert "Tamil Sambar Recipe" in ok_res.json()["message"]

        video_res = client.get(f"/api/video/{vid}")
        assert video_res.status_code == 200

        # Passing Tamil language hint stores language on the job
        proc_res = client.post(
            f"/api/process/{vid}",
            json={
                "preferences": CookingPreferences().model_dump(),
                "save_as_default": False,
                "language": "ta",
            },
        )
        assert proc_res.status_code == 200
        assert app.state.job_store.get(vid).language == "ta"
