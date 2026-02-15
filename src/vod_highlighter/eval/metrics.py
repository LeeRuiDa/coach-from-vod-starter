from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

from vod_highlighter.events.schemas import Event, EventFile


def interval_iou(a: Event, b: Event) -> float:
    left = max(a.t_start, b.t_start)
    right = min(a.t_end, b.t_end)
    inter = max(0.0, right - left)
    union = max(1e-12, (a.t_end - a.t_start) + (b.t_end - b.t_start) - inter)
    return float(inter / union)


@dataclass
class Match:
    pred: Event
    gt: Event
    iou: float


def greedy_match_by_iou(pred: List[Event], gt: List[Event], iou_threshold: float) -> Tuple[List[Match], List[Event], List[Event]]:
    """Greedily match pred and gt events using IoU.

    We compute all pairwise IoUs for same type, sort by IoU desc, then match each event at most once.
    """
    pairs: List[Tuple[float, int, int]] = []
    for i, p in enumerate(pred):
        for j, g in enumerate(gt):
            if p.type != g.type:
                continue
            iou = interval_iou(p, g)
            if iou >= iou_threshold:
                pairs.append((iou, i, j))
    pairs.sort(reverse=True, key=lambda x: x[0])

    matched_pred = set()
    matched_gt = set()
    matches: List[Match] = []
    for iou, i, j in pairs:
        if i in matched_pred or j in matched_gt:
            continue
        matched_pred.add(i)
        matched_gt.add(j)
        matches.append(Match(pred=pred[i], gt=gt[j], iou=float(iou)))

    fp = [p for i, p in enumerate(pred) if i not in matched_pred]
    fn = [g for j, g in enumerate(gt) if j not in matched_gt]
    return matches, fp, fn


def compute_metrics(pred_file: EventFile, gt_file: EventFile, iou_threshold: float = 0.3) -> Dict[str, object]:
    pred = pred_file.events
    gt = gt_file.events

    types = sorted(set([e.type for e in pred] + [e.type for e in gt]))
    per_type = {}

    total_fp = 0
    for t in types:
        pred_t = [e for e in pred if e.type == t]
        gt_t = [e for e in gt if e.type == t]
        matches, fp, fn = greedy_match_by_iou(pred_t, gt_t, iou_threshold=iou_threshold)

        tp = len(matches)
        fp_n = len(fp)
        fn_n = len(fn)
        total_fp += fp_n

        precision = tp / max(1, tp + fp_n)
        recall = tp / max(1, tp + fn_n)

        start_offsets = [m.pred.t_start - m.gt.t_start for m in matches]
        end_offsets = [m.pred.t_end - m.gt.t_end for m in matches]

        per_type[t] = {
            "tp": tp,
            "fp": fp_n,
            "fn": fn_n,
            "precision": precision,
            "recall": recall,
            "mean_start_offset_sec": float(np.mean(start_offsets)) if start_offsets else None,
            "mean_end_offset_sec": float(np.mean(end_offsets)) if end_offsets else None,
        }

    hours = max(1e-12, pred_file.duration_sec / 3600.0)
    fp_per_hour = total_fp / hours

    return {
        "video_id": pred_file.video_id,
        "duration_sec": pred_file.duration_sec,
        "iou_threshold": iou_threshold,
        "fp_per_hour": fp_per_hour,
        "per_type": per_type,
    }
