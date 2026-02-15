from __future__ import annotations

from dataclasses import dataclass
from typing import List

from vod_highlighter.events.schemas import Event
from vod_highlighter.utils.time import clamp


def _label_from_count(count: int) -> str:
    if count >= 5:
        return "ace"
    if count == 4:
        return "quad"
    if count == 3:
        return "triple"
    if count == 2:
        return "double"
    return "single"


def detect_multikill_intervals(
    kill_times_sec: List[float],
    window_sec: float = 8.0,
    tail_pad_sec: float = 1.0,
    duration_sec: float | None = None,
) -> List[Event]:
    """Group kill timestamps into multikill events using a sliding window.

    Strategy:
      - For each kill time as a potential window start, count kills within [t, t+W].
      - If count >= 2, create an interval [first_kill, last_kill + tail_pad].
      - Then merge overlapping intervals and keep best counts.

    Returns:
      Events of type 'multikill' with meta: {'count': N, 'label': 'double'/'triple'/...}
    """
    if not kill_times_sec:
        return []

    times = sorted([float(t) for t in kill_times_sec])
    intervals: List[Event] = []

    n = len(times)
    j = 0
    for i in range(n):
        start = times[i]
        while j < n and times[j] <= start + window_sec:
            j += 1
        count = j - i
        if count >= 2:
            end = times[j - 1] + tail_pad_sec
            if duration_sec is not None:
                end = clamp(end, 0.0, duration_sec)
            intervals.append(
                Event(
                    type="multikill",
                    t_start=start,
                    t_end=end,
                    confidence=min(0.99, 0.5 + 0.1 * count),
                    meta={"count": int(count), "label": _label_from_count(int(count))},
                )
            )

    # Merge overlapping multikill intervals, keeping max count
    intervals.sort(key=lambda e: e.t_start)
    merged: List[Event] = []
    for e in intervals:
        if not merged:
            merged.append(e)
            continue
        prev = merged[-1]
        if e.t_start <= prev.t_end:
            prev.t_end = max(prev.t_end, e.t_end)
            prev.confidence = max(prev.confidence, e.confidence)
            prev.meta["count"] = max(int(prev.meta.get("count", 0)), int(e.meta.get("count", 0)))
            prev.meta["label"] = _label_from_count(int(prev.meta["count"]))
        else:
            merged.append(e)
    return merged
