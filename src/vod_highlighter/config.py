from __future__ import annotations

import dataclasses
import pathlib
from dataclasses import dataclass
from typing import Any, Dict, Optional

import yaml

from vod_highlighter.vision.crops import Rect


@dataclass(frozen=True)
class AudioPeakConfig:
    window_ms: int = 100
    hop_ms: int = 50
    k_std: float = 2.5
    cooldown_sec: float = 1.0
    min_peak_sec: float = 0.0


@dataclass(frozen=True)
class BannerTemplateConfig:
    threshold_planted: float = 0.65
    threshold_defused: float = 0.65
    interval_halfwidth_sec: float = 1.0


@dataclass(frozen=True)
class KillfeedChangeConfig:
    k_std: float = 3.0
    cooldown_sec: float = 0.35
    smooth_window: int = 3


@dataclass(frozen=True)
class MultikillConfig:
    window_sec: float = 8.0
    tail_pad_sec: float = 1.0


@dataclass(frozen=True)
class StitchingConfig:
    merge_gap_sec: float = 0.75
    min_duration_sec: float = 0.15


@dataclass(frozen=True)
class MetricsConfig:
    iou_threshold: float = 0.3


@dataclass(frozen=True)
class Thresholds:
    audio_peaks: AudioPeakConfig
    banner_template_match: BannerTemplateConfig
    killfeed_change: KillfeedChangeConfig
    multikill: MultikillConfig
    stitching: StitchingConfig
    metrics: MetricsConfig


@dataclass(frozen=True)
class Profile:
    name: str
    width: int
    height: int
    regions: Dict[str, Rect]


@dataclass(frozen=True)
class FfmpegConfig:
    audio_sr: int = 16000
    audio_channels: int = 1
    frames_fps: int = 10


@dataclass(frozen=True)
class ClipExportConfig:
    pre_padding_sec: float = 8.0
    post_padding_sec: float = 4.0
    prefer_stream_copy: bool = True


@dataclass(frozen=True)
class PathsConfig:
    hud_profiles: pathlib.Path
    thresholds: pathlib.Path
    templates_dir: pathlib.Path


@dataclass(frozen=True)
class VisionConfig:
    use_ocr_if_available: bool = False


@dataclass(frozen=True)
class PipelineConfig:
    banner_scan_fallback_every_sec: float = 5.0


@dataclass(frozen=True)
class ProjectConfig:
    seed: int = 1337
    log_level: str = "INFO"


@dataclass(frozen=True)
class IOConfig:
    out_dir: pathlib.Path
    keep_temps: bool = False


@dataclass(frozen=True)
class AppConfig:
    project: ProjectConfig
    io: IOConfig
    ffmpeg: FfmpegConfig
    pipeline: PipelineConfig
    clip_export: ClipExportConfig
    paths: PathsConfig
    vision: VisionConfig


def _load_yaml(path: pathlib.Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping at {path}")
    return data


def load_app_config(default_yaml: pathlib.Path, override_yaml: Optional[pathlib.Path] = None) -> AppConfig:
    """Load config from YAML and apply optional override.

    We keep configuration simple: `default.yaml` contains top-level settings and pointers
    to `hud_profiles.yaml` and `thresholds.yaml`.
    """
    base = _load_yaml(default_yaml)
    if override_yaml is not None:
        override = _load_yaml(override_yaml)
        base = deep_merge_dicts(base, override)

    # IO out_dir is resolved relative to repo root if needed by caller; we keep it as-is.
    out_dir = pathlib.Path(base.get("io", {}).get("out_dir", "outputs/run_default"))

    cfg = AppConfig(
        project=ProjectConfig(**(base.get("project", {}) or {})),
        io=IOConfig(out_dir=out_dir, keep_temps=bool(base.get("io", {}).get("keep_temps", False))),
        ffmpeg=FfmpegConfig(**(base.get("ffmpeg", {}) or {})),
        pipeline=PipelineConfig(**(base.get("pipeline", {}) or {})),
        clip_export=ClipExportConfig(**(base.get("clip_export", {}) or {})),
        paths=PathsConfig(
            hud_profiles=pathlib.Path(base.get("paths", {}).get("hud_profiles", "configs/hud_profiles.yaml")),
            thresholds=pathlib.Path(base.get("paths", {}).get("thresholds", "configs/thresholds.yaml")),
            templates_dir=pathlib.Path(base.get("paths", {}).get("templates_dir", "assets/templates")),
        ),
        vision=VisionConfig(**(base.get("vision", {}) or {})),
    )
    return cfg


def load_thresholds(thresholds_yaml: pathlib.Path) -> Thresholds:
    raw = _load_yaml(thresholds_yaml)
    return Thresholds(
        audio_peaks=AudioPeakConfig(**(raw.get("audio_peaks", {}) or {})),
        banner_template_match=BannerTemplateConfig(**(raw.get("banner_template_match", {}) or {})),
        killfeed_change=KillfeedChangeConfig(**(raw.get("killfeed_change", {}) or {})),
        multikill=MultikillConfig(**(raw.get("multikill", {}) or {})),
        stitching=StitchingConfig(**(raw.get("stitching", {}) or {})),
        metrics=MetricsConfig(**(raw.get("metrics", {}) or {})),
    )


def load_profile(hud_profiles_yaml: pathlib.Path, profile_name: str) -> Profile:
    raw = _load_yaml(hud_profiles_yaml)
    profiles = raw.get("profiles", {}) or {}
    if profile_name not in profiles:
        raise KeyError(f"Profile '{profile_name}' not found in {hud_profiles_yaml}")
    pr = profiles[profile_name]
    regions_raw = (pr.get("regions", {}) or {})
    regions: Dict[str, Rect] = {}
    for k, v in regions_raw.items():
        regions[k] = Rect(**v)
    return Profile(name=profile_name, width=int(pr["width"]), height=int(pr["height"]), regions=regions)


def update_hud_profiles(
    raw: Dict[str, Any],
    profile_name: str,
    width: int,
    height: int,
    regions: Dict[str, Rect],
) -> Dict[str, Any]:
    """Return updated HUD profiles mapping with the given profile updated/added.

    This function preserves other profiles and unknown keys in the YAML structure.
    """
    if not isinstance(raw, dict):
        raise ValueError("Expected HUD profiles YAML to be a mapping.")

    out = dict(raw)
    profiles_raw = out.get("profiles", {}) or {}
    if not isinstance(profiles_raw, dict):
        raise ValueError("Expected 'profiles' to be a mapping in HUD profiles YAML.")

    profiles = dict(profiles_raw)
    current_profile = profiles.get(profile_name, {}) or {}
    if not isinstance(current_profile, dict):
        raise ValueError(f"Expected profile '{profile_name}' to be a mapping.")

    updated_profile = dict(current_profile)
    updated_profile["width"] = int(width)
    updated_profile["height"] = int(height)

    existing_regions = updated_profile.get("regions", {}) or {}
    if not isinstance(existing_regions, dict):
        raise ValueError(f"Expected regions for profile '{profile_name}' to be a mapping.")

    merged_regions = dict(existing_regions)
    for name, rect in regions.items():
        merged_regions[name] = {"x": int(rect.x), "y": int(rect.y), "w": int(rect.w), "h": int(rect.h)}
    updated_profile["regions"] = merged_regions

    profiles[profile_name] = updated_profile
    out["profiles"] = profiles
    return out


def deep_merge_dicts(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge dict b into dict a, returning a new dict."""
    out = dict(a)
    for k, v in b.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = deep_merge_dicts(out[k], v)
        else:
            out[k] = v
    return out
