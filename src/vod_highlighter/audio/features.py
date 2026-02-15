from __future__ import annotations

import numpy as np
import librosa


def rms_energy(y: np.ndarray, sr: int, window_ms: int = 100, hop_ms: int = 50) -> tuple[np.ndarray, np.ndarray]:
    """Compute RMS energy curve.

    Returns:
      times_sec: array shape [T]
      rms: array shape [T]
    """
    frame_length = int(sr * (window_ms / 1000.0))
    hop_length = int(sr * (hop_ms / 1000.0))
    rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length, center=True)[0]
    times = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop_length)
    return times.astype(float), rms.astype(float)
