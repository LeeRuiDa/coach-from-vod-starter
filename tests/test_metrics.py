from __future__ import annotations

from vod_highlighter.eval.metrics import compute_metrics
from vod_highlighter.events.schemas import Event, EventFile


def test_metrics_precision_recall():
    pred = EventFile(
        video_id="x",
        fps=60,
        duration_sec=120.0,
        events=[
            Event(type="spike_planted", t_start=10.0, t_end=12.0, confidence=0.9),
            Event(type="spike_defused", t_start=50.0, t_end=51.0, confidence=0.9),  # FP
        ],
    )
    gt = EventFile(
        video_id="x",
        fps=60,
        duration_sec=120.0,
        events=[
            Event(type="spike_planted", t_start=10.5, t_end=12.2, confidence=1.0),
        ],
    )
    m = compute_metrics(pred, gt, iou_threshold=0.3)
    planted = m["per_type"]["spike_planted"]
    assert planted["tp"] == 1
    assert planted["fp"] == 0
    assert planted["fn"] == 0

    defused = m["per_type"]["spike_defused"]
    assert defused["tp"] == 0
    assert defused["fp"] == 1
