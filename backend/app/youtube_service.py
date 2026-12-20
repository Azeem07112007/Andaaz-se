"""YouTube video download service using yt-dlp for direct cooking video URLs."""

import logging
from pathlib import Path
import re
from urllib.parse import urlparse

logger = logging.getLogger("andaaz_se.youtube")

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtu.be",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}


def validate_youtube_url(url: str) -> str:
    """Validate and normalize a YouTube URL, raising ValueError if invalid."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("Please enter a YouTube video URL.")
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or (parsed.hostname or "").lower() not in YOUTUBE_HOSTS:
        raise ValueError("Please provide a valid YouTube link (youtube.com or youtu.be).")
    return cleaned


def _resolve_ffmpeg_location() -> str | None:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def download_youtube_video(
    url: str,
    output_dir: Path,
    max_upload_mb: int = 250,
    max_duration_seconds: int = 600,
) -> tuple[Path, str]:
    """Download a YouTube cooking video as MP4 into output_dir.

    Returns (local_mp4_path, video_title).
    """
    valid_url = validate_youtube_url(url)

    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError("YouTube import requires 'yt-dlp' to be installed in the backend.") from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_exe = _resolve_ffmpeg_location()

    probe_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(probe_opts) as ydl:
        try:
            info = ydl.extract_info(valid_url, download=False)
        except Exception as exc:
            raise RuntimeError(f"Could not read YouTube video info: {exc}") from exc

    duration = info.get("duration") or 0
    if duration and duration > max_duration_seconds:
        mins = max_duration_seconds // 60
        raise ValueError(
            f"Video is {int(duration // 60)}m {int(duration % 60)}s long. "
            f"Please use a cooking video under {mins} minutes."
        )

    raw_title = str(info.get("title") or "youtube_cooking_video")
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", raw_title).strip("_")[:60] or "youtube_cooking_video"
    out_template = str(output_dir / f"{safe_stem}.%(ext)s")

    ydl_opts: dict[str, object] = {
        "format": "best[ext=mp4][height<=720]/bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": out_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": max_upload_mb * 1024 * 1024,
    }
    if ffmpeg_exe:
        ydl_opts["ffmpeg_location"] = ffmpeg_exe

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            ydl.download([valid_url])
        except Exception as exc:
            raise RuntimeError(f"Failed to download YouTube video: {exc}") from exc

    mp4_files = sorted(output_dir.glob("*.mp4"))
    if mp4_files:
        return mp4_files[0], raw_title

    other_files = [p for p in output_dir.iterdir() if p.is_file()]
    if other_files:
        return other_files[0], raw_title

    raise RuntimeError("YouTube download finished, but no video file was produced.")
