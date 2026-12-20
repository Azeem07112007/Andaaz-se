"""Video processing utilities using FFmpeg (audio extraction) and OpenCV (frame extraction)."""

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from typing import Optional

import cv2
import imageio_ffmpeg


@dataclass
class ExtractedFrame:
    """Represents a single sampled video frame."""

    index: int
    timestamp_seconds: float
    timestamp_str: str
    image_path: Path
    jpeg_bytes: bytes


def format_timestamp(seconds: float) -> str:
    """Format seconds as MM:SS."""
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def resolve_ffmpeg_executable() -> str:
    """Locate system ffmpeg binary or fall back to imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def extract_audio_wav(video_path: Path, output_wav_path: Path) -> Optional[Path]:
    """Extract 16kHz mono WAV audio from an MP4 video using FFmpeg.

    Returns None if the video has no audio stream.
    """
    ffmpeg_exe = resolve_ffmpeg_executable()
    output_wav_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-ac",
        "1",
        str(output_wav_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        stderr_lower = proc.stderr.lower()
        if "does not contain any stream" in stderr_lower or "output file #0 does not contain any stream" in stderr_lower:
            return None
        raise RuntimeError(f"FFmpeg audio extraction failed: {proc.stderr.strip()}")

    if not output_wav_path.exists() or output_wav_path.stat().st_size == 0:
        return None
    return output_wav_path


def extract_representative_frames(
    video_path: Path,
    output_dir: Path,
    interval_seconds: int = 4,
    max_frames: int = 16,
    max_width: int = 1024,
) -> list[ExtractedFrame]:
    """Sample representative frames across the video using OpenCV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"OpenCV could not open video file: {video_path}")

    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = total_frames / fps if fps > 0 and total_frames > 0 else 0.0

        if duration <= 0:
            # Fallback: read sequentially and sample every N frames
            step_frames = max(1, int(fps * interval_seconds))
            timestamps_sec: list[float] = []
            idx = 0
            while len(timestamps_sec) < max_frames:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, frame = cap.read()
                if not ok:
                    break
                timestamps_sec.append(idx / fps)
                idx += step_frames
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        else:
            effective_interval = max(float(interval_seconds), duration / max(1, max_frames))
            timestamps_sec = []
            t = 0.5 if duration > 1.0 else 0.0
            while t < duration and len(timestamps_sec) < max_frames:
                timestamps_sec.append(t)
                t += effective_interval
            if not timestamps_sec:
                timestamps_sec = [0.0]

        extracted: list[ExtractedFrame] = []
        for idx, ts in enumerate(timestamps_sec):
            cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000.0)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue

            height, width = frame.shape[:2]
            if width > max_width:
                scale = max_width / float(width)
                frame = cv2.resize(frame, (max_width, int(height * scale)), interpolation=cv2.INTER_AREA)

            success, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not success:
                continue

            jpeg_bytes = encoded.tobytes()
            frame_path = output_dir / f"frame_{idx:03d}.jpg"
            frame_path.write_bytes(jpeg_bytes)

            extracted.append(
                ExtractedFrame(
                    index=idx,
                    timestamp_seconds=round(ts, 2),
                    timestamp_str=format_timestamp(ts),
                    image_path=frame_path,
                    jpeg_bytes=jpeg_bytes,
                )
            )

        if not extracted:
            raise RuntimeError("No frames could be extracted from the uploaded video.")
        return extracted
    finally:
        cap.release()
