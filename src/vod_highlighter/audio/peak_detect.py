from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np


@dataclass(frozen=True)
class Peak:
    t: float
    score: float


def detect_peaks(
    times_sec: np.ndarray,
    values: np.ndarray,
    k_std: float = 2.5,
    cooldown_sec: float = 1.0,
    min_peak_sec: float = 0.0,
) -> List[Peak]:
    """Detect peaks in a 1D curve using a global threshold: mean + k*std.

    A cooldown enforces spacing between peaks.
    """
    if len(values) == 0:
        return []

    mu = float(values.mean())
    sigma = float(values.std() + 1e-12)
    thr = mu + k_std * sigma

    peaks: List[Peak] = []
    last_t = -1e9
    for t, v in zip(times_sec.tolist(), values.tolist()):
        if t < min_peak_sec:
            continue
        if v > thr and (t - last_t) >= cooldown_sec:
            peaks.append(Peak(t=float(t), score=float(v)))
            last_t = float(t)

    return peaks
