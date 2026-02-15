#!/usr/bin/env python3
"""Convenience wrapper around ffmpeg frame sampling.

Example:
  python scripts/sample_frames.py --input data/raw_vods/match.mp4 --out tmp/frames --fps 10
"""
from __future__ import annotations

import pathlib
import typer

from vod_highlighter.ffmpeg_utils import sample_frames

app = typer.Typer(add_completion=False)

@app.command()
def main(
    input: pathlib.Path = typer.Option(..., exists=True, help="Path to input mp4"),
    out: pathlib.Path = typer.Option(..., help="Output directory for JPG frames"),
    fps: int = typer.Option(10),
) -> None:
    sample_frames(input, out, fps=fps)

if __name__ == "__main__":
    app()
