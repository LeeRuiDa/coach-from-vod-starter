from __future__ import annotations

from vod_highlighter.events.schemas import Event
from vod_highlighter.events.stitch import merge_events


def test_merge_events_by_type_and_gap():
    events = [
        Event(type="spike_planted", t_start=1.0, t_end=2.0, confidence=0.8),
        Event(type="spike_planted", t_start=2.5, t_end=3.0, confidence=0.7),
        Event(type="multikill", t_start=10.0, t_end=12.0, confidence=0.9),
        Event(type="multikill", t_start=12.1, t_end=13.0, confidence=0.8),
    ]
    merged = merge_events(events, merge_gap_sec=0.6, min_duration_sec=0.1, duration_sec=100.0)
    assert len(merged) == 2
    assert merged[0].type == "multikill" or merged[0].type == "spike_planted"
    # Find planted merged interval
    planted = [e for e in merged if e.type == "spike_planted"][0]
    assert planted.t_start == 1.0
    assert planted.t_end == 3.0
