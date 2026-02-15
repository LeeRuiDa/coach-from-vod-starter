#!/usr/bin/env python3
"""Convenience wrapper around ffmpeg audio extraction.

Example:
  python scripts/extract_audio.py --input data/raw_vods/match.mp4 --out tmp/audio.wav
"""
from __future__ import annotations

import pathlib

import typer

from vod_highlighter.ffmpeg_utils import extract_audio_wav

app = typer.Typer(add_completion=False)

@app.command()
def main(
    input: pathlib.Path = typer.Option(..., exists=True, help="Path to input mp4"),
    out: pathlib.Path = typer.Option(..., help="Path to output wav"),
    sr: int = typer.Option(16000),
    channels: int = typer.Option(1),
) -> None:
    extract_audio_wav(input, out, sr=sr, channels=channels)

if __name__ == "__main__":
    app()
