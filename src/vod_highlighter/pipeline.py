from __future__ import annotations

import json
import logging
import pathlib
import random
import shutil
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import cv2
import librosa
import numpy as np
from tqdm import tqdm

from vod_highlighter.audio.features import rms_energy
from vod_highlighter.audio.peak_detect import Peak, detect_peaks
from vod_highlighter.config import AppConfig, Profile, Thresholds
from vod_highlighter.events.multikill import detect_multikill_intervals
from vod_highlighter.events.schemas import Event, EventFile
from vod_highlighter.events.stitch import merge_events
from vod_highlighter.export.clip_cutter import cut_clip
from vod_highlighter.ffmpeg_utils import (
    extract_audio_wav,
    get_video_duration_sec,
    sample_frames,
)
from vod_highlighter.utils.time import clamp
from vod_highlighter.vision.crops import crop
from vod_highlighter.vision.killfeed_change import mean_abs_diff_gray, moving_average
from vod_highlighter.vision.ocr_optional import ocr_text
from vod_highlighter.vision.template_match import load_template_gray, match_template_normcorr

logger = logging.getLogger(__name__)


@dataclass
class RunArtifacts:
    events_path: pathlib.Path
    clips_dir: pathlib.Path
    logs_path: pathlib.Path
    tmp_dir: pathlib.Path


def set_determinism(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)


def run_pipeline(
    input_mp4: pathlib.Path,
    profile: Profile,
    cfg: AppConfig,
    thr: Thresholds,
    out_dir: pathlib.Path,
    video_id: Optional[str] = None,
) -> RunArtifacts:
    """Run baseline pipeline end-to-end."""
    out_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = out_dir / "clips"
    logs_dir = out_dir / "logs"
    tmp_dir = out_dir / "tmp"
    clips_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    set_determinism(cfg.project.seed)

    duration = get_video_duration_sec(input_mp4)
    vid = video_id or input_mp4.stem
    logger.info("Video duration: %.2fs", duration)

    # Extract audio
    wav_path = tmp_dir / "audio.wav"
    extract_audio_wav(input_mp4, wav_path, sr=cfg.ffmpeg.audio_sr, channels=cfg.ffmpeg.audio_channels)

    y, sr = librosa.load(str(wav_path), sr=cfg.ffmpeg.audio_sr, mono=True)
    times, rms = rms_energy(
        y=y, sr=sr, window_ms=thr.audio_peaks.window_ms, hop_ms=thr.audio_peaks.hop_ms
    )
    peaks = detect_peaks(
        times_sec=times,
        values=rms,
        k_std=thr.audio_peaks.k_std,
        cooldown_sec=thr.audio_peaks.cooldown_sec,
        min_peak_sec=thr.audio_peaks.min_peak_sec,
    )
    logger.info("Audio peaks: %d", len(peaks))

    # Sample frames for killfeed processing
    frames_dir = tmp_dir / "frames"
    sample_frames(input_mp4, frames_dir, fps=cfg.ffmpeg.frames_fps)
    frame_paths = sorted(frames_dir.glob("*.jpg"))
    if not frame_paths:
        raise RuntimeError("No frames extracted; check ffmpeg and input file.")

    fps = float(cfg.ffmpeg.frames_fps)
    logger.info("Sampled %d frames at %.1f fps", len(frame_paths), fps)

    # Kill feed change detection
    kill_times = detect_killfeed_events(frame_paths, fps, profile, thr)
    logger.info("Kill-feed change events: %d", len(kill_times))

    # Multikill
    multikill_events = detect_multikill_intervals(
        kill_times_sec=kill_times,
        window_sec=thr.multikill.window_sec,
        tail_pad_sec=thr.multikill.tail_pad_sec,
        duration_sec=duration,
    )

    # Banner detection (templates first; optional OCR)
    banner_events = detect_banner_events(
        frame_paths=frame_paths,
        fps=fps,
        peaks=peaks,
        profile=profile,
        cfg=cfg,
        thr=thr,
        duration=duration,
    )
    logger.info("Banner events: %d", len(banner_events))

    events = banner_events + multikill_events
    events = merge_events(
        events,
        merge_gap_sec=thr.stitching.merge_gap_sec,
        min_duration_sec=thr.stitching.min_duration_sec,
        duration_sec=duration,
    )

    # Export clips
    exported = export_clips(
        input_mp4=input_mp4,
        clips_dir=clips_dir,
        events=events,
        duration=duration,
        pre_pad=cfg.clip_export.pre_padding_sec,
        post_pad=cfg.clip_export.post_padding_sec,
        prefer_stream_copy=cfg.clip_export.prefer_stream_copy,
    )
    logger.info("Exported clips: %d", exported)

    event_file = EventFile(video_id=vid, fps=60.0, duration_sec=duration, events=events)
    events_path = out_dir / "events_pred.json"
    with open(events_path, "w", encoding="utf-8") as f:
        json.dump(event_file.to_dict(), f, indent=2)

    # Save resolved config snapshot for reproducibility
    (out_dir / "configs").mkdir(exist_ok=True)
    shutil.copyfile(cfg.paths.hud_profiles, out_dir / "configs" / "hud_profiles.yaml")
    shutil.copyfile(cfg.paths.thresholds, out_dir / "configs" / "thresholds.yaml")


    # Cleanup temp artifacts unless configured to keep them
    if not cfg.io.keep_temps:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return RunArtifacts(
        events_path=events_path,
        clips_dir=clips_dir,
        logs_path=logs_dir / "run.log",
        tmp_dir=tmp_dir,
    )


def detect_killfeed_events(
    frame_paths: List[pathlib.Path],
    fps: float,
    profile: Profile,
    thr: Thresholds,
) -> List[float]:
    rect = profile.regions.get("kill_feed")
    if rect is None:
        logger.warning("No kill_feed region configured for profile '%s'; skipping killfeed detection.", profile.name)
        return []

    diffs = []
    prev_crop = None
    times = []

    for idx, p in enumerate(tqdm(frame_paths, desc="Killfeed diff", leave=False)):
        img = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if img is None:
            continue
        c = crop(img, rect)
        if prev_crop is None:
            prev_crop = c
            diffs.append(0.0)
            times.append(idx / fps)
            continue
        d = mean_abs_diff_gray(prev_crop, c)
        prev_crop = c
        diffs.append(d)
        times.append(idx / fps)

    diffs_arr = np.asarray(diffs, dtype=np.float32)
    diffs_s = moving_average(diffs_arr, window=thr.killfeed_change.smooth_window)

    mu = float(diffs_s.mean())
    sigma = float(diffs_s.std() + 1e-12)
    threshold = mu + thr.killfeed_change.k_std * sigma

    events = []
    last_t = -1e9
    for t, d in zip(times, diffs_s.tolist()):
        if d > threshold and (t - last_t) >= thr.killfeed_change.cooldown_sec:
            events.append(float(t))
            last_t = float(t)

    return events


def detect_banner_events(
    frame_paths: List[pathlib.Path],
    fps: float,
    peaks: List[Peak],
    profile: Profile,
    cfg: AppConfig,
    thr: Thresholds,
    duration: float,
) -> List[Event]:
    rect = profile.regions.get("center_banner")
    if rect is None:
        logger.warning("No center_banner region configured; skipping banner detection.")
        return []

    templates_dir = pathlib.Path(cfg.paths.templates_dir) / profile.name
    planted_t = load_template_gray(templates_dir / "spike_planted.png")
    defused_t = load_template_gray(templates_dir / "spike_defused.png")

    have_templates = planted_t is not None and defused_t is not None
    if not have_templates and not cfg.vision.use_ocr_if_available:
        logger.warning(
            "Templates missing in %s and OCR disabled -> skipping banner detection.",
            templates_dir,
        )
        return []

    candidate_ts = [p.t for p in peaks]
    if not candidate_ts:
        # Fallback: scan at fixed intervals to avoid total failure if audio is muted.
        step = max(1.0, float(cfg.pipeline.banner_scan_fallback_every_sec))
        candidate_ts = list(np.arange(0.0, max(0.0, duration - 0.001), step).tolist())
        logger.info("No audio peaks; fallback scanning every %.1fs (%d candidates).", step, len(candidate_ts))

    events: List[Event] = []
    half = float(thr.banner_template_match.interval_halfwidth_sec)

    for t in tqdm(candidate_ts, desc="Banner detect", leave=False):
        idx = int(round(t * fps))
        idx = max(0, min(len(frame_paths) - 1, idx))
        img = cv2.imread(str(frame_paths[idx]), cv2.IMREAD_COLOR)
        if img is None:
            continue
        c = crop(img, rect)

        # Template matching
        best_type = None
        best_score = -1.0
        if planted_t is not None:
            r = match_template_normcorr(c, planted_t)
            if r.score > best_score:
                best_score = r.score
                best_type = "spike_planted"
        if defused_t is not None:
            r = match_template_normcorr(c, defused_t)
            if r.score > best_score:
                best_score = r.score
                best_type = "spike_defused"

        if best_type == "spike_planted" and best_score >= thr.banner_template_match.threshold_planted:
            events.append(
                Event(
                    type="spike_planted",
                    t_start=clamp(t - half, 0.0, duration),
                    t_end=clamp(t + half, 0.0, duration),
                    confidence=float(best_score),
                    meta={"source": "template"},
                )
            )
            continue
        if best_type == "spike_defused" and best_score >= thr.banner_template_match.threshold_defused:
            events.append(
                Event(
                    type="spike_defused",
                    t_start=clamp(t - half, 0.0, duration),
                    t_end=clamp(t + half, 0.0, duration),
                    confidence=float(best_score),
                    meta={"source": "template"},
                )
            )
            continue

        # Optional OCR confirmation if enabled and available
        if cfg.vision.use_ocr_if_available:
            txt = ocr_text(c)
            if not txt:
                continue
            up = txt.upper()
            if "SPIKE" in up and "PLANT" in up:
                events.append(
                    Event(
                        type="spike_planted",
                        t_start=clamp(t - half, 0.0, duration),
                        t_end=clamp(t + half, 0.0, duration),
                        confidence=0.6,
                        meta={"source": "ocr", "text": txt},
                    )
                )
            elif "SPIKE" in up and ("DEFUSE" in up or "DEFUSED" in up):
                events.append(
                    Event(
                        type="spike_defused",
                        t_start=clamp(t - half, 0.0, duration),
                        t_end=clamp(t + half, 0.0, duration),
                        confidence=0.6,
                        meta={"source": "ocr", "text": txt},
                    )
                )

    return events


def export_clips(
    input_mp4: pathlib.Path,
    clips_dir: pathlib.Path,
    events: List[Event],
    duration: float,
    pre_pad: float,
    post_pad: float,
    prefer_stream_copy: bool = True,
) -> int:
    count = 0
    for e in tqdm(events, desc="Export clips", leave=False):
        start = clamp(e.t_start - pre_pad, 0.0, duration)
        end = clamp(e.t_end + post_pad, 0.0, duration)
        if end <= start:
            continue
        stamp = f"{e.t_start:0.1f}".replace(".", "p")
        out = clips_dir / f"{e.type}_{stamp}.mp4"
        cut_clip(
            input_path=input_mp4,
            output_path=out,
            start_sec=start,
            end_sec=end,
            prefer_stream_copy=prefer_stream_copy,
        )
        count += 1
    return count
