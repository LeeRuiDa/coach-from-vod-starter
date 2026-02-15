from __future__ import annotations

import numpy as np

from vod_highlighter.audio.peak_detect import detect_peaks


def test_detect_peaks_cooldown():
    times = np.linspace(0, 10, 101)
    values = np.zeros_like(times)
    values[10] = 10.0
    values[11] = 9.0  # within cooldown, should be suppressed if cooldown > time delta
    values[50] = 10.0

    peaks = detect_peaks(times, values, k_std=2.0, cooldown_sec=1.0, min_peak_sec=0.0)
    # With global threshold, both high points should pass, but cooldown keeps them spaced
    assert len(peaks) == 2
    assert abs(peaks[0].t - times[10]) < 1e-6
    assert abs(peaks[1].t - times[50]) < 1e-6
