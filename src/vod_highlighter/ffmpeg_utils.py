from __future__ import annotations

import logging
import pathlib
import shutil
import subprocess
from typing import Optional

logger = logging.getLogger(__name__)


class FfmpegNotFoundError(RuntimeError):
    pass


def ensure_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise FfmpegNotFoundError(
            "ffmpeg/ffprobe not found on PATH. Install ffmpeg and ensure `ffmpeg` and `ffprobe` are available."
        )


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    logger.debug("Running command: %s", " ".join(cmd))
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=check)


def get_video_duration_sec(input_path: pathlib.Path) -> float:
    """Return duration in seconds using ffprobe."""
    ensure_ffmpeg()
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(input_path),
    ]
    proc = run_cmd(cmd, check=True)
    try:
        return float(proc.stdout.strip())
    except ValueError as e:
        raise RuntimeError(f"Failed to parse duration from ffprobe output: {proc.stdout}") from e


def extract_audio_wav(
    input_path: pathlib.Path, output_wav: pathlib.Path, sr: int = 16000, channels: int = 1
) -> None:
    """Extract mono wav audio at given sample rate."""
    ensure_ffmpeg()
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        str(channels),
        "-ar",
        str(sr),
        str(output_wav),
    ]
    try:
        run_cmd(cmd, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg audio extraction failed: {e.stderr}") from e


def sample_frames(input_path: pathlib.Path, output_dir: pathlib.Path, fps: int = 10) -> None:
    """Sample frames as JPGs at a fixed fps starting from t=0."""
    ensure_ffmpeg()
    output_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(output_dir / "%06d.jpg")
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vf",
        f"fps={fps}",
        "-q:v",
        "2",
        pattern,
    ]
    try:
        run_cmd(cmd, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg frame sampling failed: {e.stderr}") from e


def extract_frame_png(input_path: pathlib.Path, timestamp: float, output_png: pathlib.Path) -> None:
    """Extract a single frame at timestamp (seconds) as PNG."""
    ensure_ffmpeg()
    output_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{timestamp:.3f}",
        "-i",
        str(input_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(output_png),
    ]
    try:
        run_cmd(cmd, check=True)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ffmpeg frame extraction failed: {e.stderr}") from e
