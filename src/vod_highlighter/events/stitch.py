from __future__ import annotations

from typing import Iterable, List

from vod_highlighter.events.schemas import Event
from vod_highlighter.utils.time import clamp


def merge_events(events: Iterable[Event], merge_gap_sec: float, min_duration_sec: float, duration_sec: float) -> List[Event]:
    """Merge adjacent intervals of the same type within merge_gap_sec.

    Also clamps events into [0, duration] and removes intervals shorter than min_duration_sec.
    """
    evs = sorted(list(events), key=lambda e: (e.type, e.t_start))
    out: List[Event] = []
    for e in evs:
        s = clamp(float(e.t_start), 0.0, duration_sec)
        t = clamp(float(e.t_end), 0.0, duration_sec)
        if t < s:
            s, t = t, s
        if (t - s) < min_duration_sec:
            continue
        e = Event(type=e.type, t_start=s, t_end=t, confidence=float(e.confidence), meta=dict(e.meta))
        if not out or out[-1].type != e.type:
            out.append(e)
            continue
        prev = out[-1]
        if e.t_start <= prev.t_end + merge_gap_sec:
            prev.t_end = max(prev.t_end, e.t_end)
            prev.confidence = max(prev.confidence, e.confidence)
            # merge meta conservatively
            if "count" in e.meta:
                prev.meta["count"] = max(int(prev.meta.get("count", 0)), int(e.meta["count"]))
        else:
            out.append(e)
    return out
