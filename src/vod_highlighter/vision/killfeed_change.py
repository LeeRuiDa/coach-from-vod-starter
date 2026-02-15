from __future__ import annotations

import numpy as np


def mean_abs_diff_gray(a_bgr: np.ndarray, b_bgr: np.ndarray) -> float:
    """Mean absolute pixel difference on grayscale images."""
    a = a_bgr
    b = b_bgr
    if a.ndim == 3:
        a = a.mean(axis=2)
    if b.ndim == 3:
        b = b.mean(axis=2)
    return float(np.mean(np.abs(a.astype(np.float32) - b.astype(np.float32))))


def moving_average(x: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return x
    window = int(window)
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(x, kernel, mode="same")
