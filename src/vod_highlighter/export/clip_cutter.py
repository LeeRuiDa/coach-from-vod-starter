from __future__ import annotations

import logging
import pathlib
import subprocess

from vod_highlighter.ffmpeg_utils import ensure_ffmpeg, run_cmd

logger = logging.getLogger(__name__)


def cut_clip(
    input_path: pathlib.Path,
    output_path: pathlib.Path,
    start_sec: float,
    end_sec: float,
    prefer_stream_copy: bool = True,
) -> None:
    """Cut a clip from input to output using ffmpeg.

    First attempts `-c copy` for speed. If that fails (keyframe boundaries),
    retries with re-encoding.
    """
    ensure_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Use -ss before -i for speed. For accurate cuts, re-encode fallback will handle it better.
    def _try_copy() -> bool:
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{start_sec:.3f}",
            "-to",
            f"{end_sec:.3f}",
            "-i",
            str(input_path),
            "-c",
            "copy",
            str(output_path),
        ]
        try:
            run_cmd(cmd, check=True)
            return True
        except subprocess.CalledProcessError as e:
            logger.debug("Stream copy failed: %s", e.stderr)
            return False

    def _reencode() -> None:
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{start_sec:.3f}",
            "-to",
            f"{end_sec:.3f}",
            "-i",
            str(input_path),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        run_cmd(cmd, check=True)

    if prefer_stream_copy:
        ok = _try_copy()
        if ok:
            return
    _reencode()
