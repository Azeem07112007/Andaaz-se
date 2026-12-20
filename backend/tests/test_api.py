"""API and pipeline tests for the Andaaz Se backend (no hardcoded sample recipes)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import RecipeInstruction, RecipeSchema, TranscriptSegment, VisualObservation
from app.transcribe_service import TranscribeService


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
