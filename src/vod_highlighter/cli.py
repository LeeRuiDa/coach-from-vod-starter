from __future__ import annotations

import json
import logging
import pathlib
import time
from typing import Optional

import typer
import yaml

from vod_highlighter.config import load_app_config, load_profile, load_thresholds, update_hud_profiles
from vod_highlighter.eval.metrics import compute_metrics
from vod_highlighter.events.schemas import EventFile
from vod_highlighter.ffmpeg_utils import (
    FfmpegNotFoundError,
    extract_frame_png,
    get_video_duration_sec,
)
from vod_highlighter.utils.logging import setup_logging
from vod_highlighter.vision.crops import Rect, crop

app = typer.Typer(add_completion=False, help="Coach from VOD — Valorant highlight detector (baseline).")
logger = logging.getLogger(__name__)


def _default_out_dir() -> pathlib.Path:
    ts = time.strftime("%Y%m%d_%H%M%S")
    return pathlib.Path("outputs") / f"run_{ts}"


def _probe_duration_or_exit(input_path: pathlib.Path) -> float:
    try:
        return get_video_duration_sec(input_path)
    except FfmpegNotFoundError as e:
        typer.secho(str(e), err=True)
        raise typer.Exit(code=1)
    except Exception as e:
        typer.secho(f"Failed to probe video duration for {input_path}: {e}", err=True)
        raise typer.Exit(code=1)


def _validate_timestamp(input_path: pathlib.Path, timestamp: float) -> float:
    if timestamp < 0:
        raise typer.BadParameter("Timestamp must be >= 0 seconds.")
    duration = _probe_duration_or_exit(input_path)
    if timestamp > duration:
        raise typer.BadParameter(
            f"Timestamp {timestamp:.3f} exceeds video duration {duration:.3f} seconds."
        )
    return duration


def _clamp_rect(r: Rect, max_w: int, max_h: int) -> Rect:
    x = max(0, min(int(r.x), max_w - 1))
    y = max(0, min(int(r.y), max_h - 1))
    w = max(1, min(int(r.w), max_w - x))
    h = max(1, min(int(r.h), max_h - y))
    return Rect(x=x, y=y, w=w, h=h)


@app.command()
def run(
    input: pathlib.Path = typer.Option(..., exists=True, help="Path to input mp4"),
    profile: str = typer.Option(..., help="HUD profile name (e.g., 1920x1080)"),
    out: pathlib.Path = typer.Option(None, help="Output directory (default: outputs/run_YYYYMMDD_HHMMSS)"),
    config: pathlib.Path = typer.Option("configs/default.yaml", help="Path to default config YAML"),
    override: Optional[pathlib.Path] = typer.Option(None, help="Optional config override YAML"),
) -> None:
    """Run the end-to-end baseline pipeline."""
    from vod_highlighter.pipeline import run_pipeline

    out_dir = out or _default_out_dir()
    cfg = load_app_config(pathlib.Path(config), override_yaml=override)
    thr = load_thresholds(cfg.paths.thresholds)
    prof = load_profile(cfg.paths.hud_profiles, profile)

    log_file = out_dir / "logs" / "run.log"
    setup_logging(log_file=log_file, level=cfg.project.log_level)

    logger.info("Output dir: %s", out_dir)
    logger.info("Profile: %s", prof.name)
    artifacts = run_pipeline(input_mp4=input, profile=prof, cfg=cfg, thr=thr, out_dir=out_dir)

    logger.info("Wrote: %s", artifacts.events_path)
    logger.info("Clips: %s", artifacts.clips_dir)


@app.command("capture-template")
def capture_template(
    input: pathlib.Path = typer.Option(..., exists=True, help="Path to input mp4"),
    profile: str = typer.Option(..., help="HUD profile name (e.g., 1920x1080)"),
    timestamp: float = typer.Option(..., help="Timestamp (sec) to capture"),
    region: str = typer.Option(..., help="Region name (center_banner)"),
    out: pathlib.Path = typer.Option(..., help="Output directory (e.g., assets/templates/1920x1080/)"),
    label: str = typer.Option(..., help="Label name (spike_planted or spike_defused). Saved as <label>.png"),
    force: bool = typer.Option(False, help="Overwrite existing template if it already exists"),
    config: pathlib.Path = typer.Option("configs/default.yaml", help="Path to config YAML (for hud_profiles path)"),
) -> None:
    """Capture a template crop from a video at a timestamp."""
    duration = _validate_timestamp(input, timestamp)
    cfg = load_app_config(pathlib.Path(config))
    prof = load_profile(cfg.paths.hud_profiles, profile)

    if region != "center_banner":
        raise typer.BadParameter("Only 'center_banner' is supported for template capture.")
    if region not in prof.regions:
        raise typer.BadParameter(f"Region '{region}' not found in profile '{profile}'.")

    allowed_labels = {"spike_planted", "spike_defused"}
    if label not in allowed_labels:
        raise typer.BadParameter("Label must be one of: spike_planted, spike_defused.")
    rect = prof.regions[region]

    out.mkdir(parents=True, exist_ok=True)
    out_png = out / f"{label}.png"
    if out_png.exists() and not force:
        typer.secho(f"Template already exists: {out_png}. Use --force to overwrite.", err=True)
        raise typer.Exit(code=1)

    tmp_png = pathlib.Path(".") / f"_frame_{timestamp:.3f}.png"
    try:
        logger.info("Extracting template frame at %.3fs (duration %.3fs)", timestamp, duration)
        extract_frame_png(input, timestamp, tmp_png)

        import cv2

        img = cv2.imread(str(tmp_png), cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("Failed to load extracted frame.")
        c = crop(img, rect)
        if c.size == 0:
            raise RuntimeError("Crop region is empty. Recheck HUD profile coordinates.")

        cv2.imwrite(str(out_png), c)
    finally:
        tmp_png.unlink(missing_ok=True)

    typer.echo(f"Saved template: {out_png}")


@app.command()
def eval(
    pred: pathlib.Path = typer.Option(..., exists=True, help="Predicted events JSON"),
    gt: pathlib.Path = typer.Option(..., exists=True, help="Ground truth events JSON"),
    out: pathlib.Path = typer.Option(..., help="Output metrics JSON path"),
    iou_threshold: Optional[float] = typer.Option(None, help="Override IoU threshold"),
    config: pathlib.Path = typer.Option("configs/default.yaml", help="Config YAML (for thresholds path)"),
) -> None:
    """Evaluate predicted events against ground truth."""
    cfg = load_app_config(pathlib.Path(config))
    thr = load_thresholds(cfg.paths.thresholds)
    out.parent.mkdir(parents=True, exist_ok=True)

    with open(pred, "r", encoding="utf-8") as f:
        pred_file = EventFile.from_dict(json.load(f))
    with open(gt, "r", encoding="utf-8") as f:
        gt_file = EventFile.from_dict(json.load(f))

    iou = float(iou_threshold) if iou_threshold is not None else float(thr.metrics.iou_threshold)
    metrics = compute_metrics(pred_file=pred_file, gt_file=gt_file, iou_threshold=iou)

    with open(out, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    typer.echo(f"Wrote metrics: {out}")


@app.command("calibrate-hud")
def calibrate_hud(
    input: pathlib.Path = typer.Option(..., exists=True, help="Input mp4"),
    profile: str = typer.Option(..., help="Profile name to edit/create (e.g., 1920x1080)"),
    timestamp: float = typer.Option(60.0, help="Timestamp to grab a frame for calibration"),
    out: pathlib.Path = typer.Option("configs/hud_profiles.yaml", help="Path to write updated profiles YAML"),
    region: str = typer.Option("center_banner", help="Region to edit first (center_banner/kill_feed/top_bar)"),
) -> None:
    """Interactive HUD region calibration using OpenCV mouse drag.

    Controls:
      - Drag mouse to draw rectangle for current region.
      - Press 1/2/3 to select region (1=center_banner, 2=kill_feed, 3=top_bar).
      - Use arrow keys to nudge the active rectangle.
      - Use +/- to resize the active rectangle.
      - Press 's' to save.
      - Press 'q' to quit without saving.

    Notes:
      - Requires a GUI environment (won't work in headless servers).
    """
    from vod_highlighter.ffmpeg_utils import extract_frame_png
    import cv2

    _validate_timestamp(input, timestamp)
    out_path = pathlib.Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Load existing yaml (if exists)
    if out_path.exists():
        with open(out_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    else:
        raw = {"profiles": {}}

    tmp = pathlib.Path(".") / f"_calib_frame_{timestamp:.3f}.png"
    try:
        extract_frame_png(input, timestamp, tmp)
        img = cv2.imread(str(tmp), cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("Failed to read calibration frame.")
        h, w = img.shape[:2]
    finally:
        tmp.unlink(missing_ok=True)

    # Ensure profile exists
    profiles = raw.setdefault("profiles", {})
    pr = profiles.setdefault(profile, {"width": int(w), "height": int(h), "regions": {}})
    pr["width"] = int(w)
    pr["height"] = int(h)
    regions_raw = pr.setdefault("regions", {})
    regions: dict[str, Rect] = {}
    for rn, rv in regions_raw.items():
        try:
            regions[rn] = Rect(**rv)
        except TypeError:
            continue

    region_names = ["center_banner", "kill_feed", "top_bar"]
    current_region = region if region in region_names else "center_banner"

    drawing = False
    x0 = y0 = x1 = y1 = 0

    def get_rect(name: str) -> Optional[Rect]:
        return regions.get(name)

    def set_rect(name: str, r: Rect) -> None:
        regions[name] = _clamp_rect(r, w, h)

    def on_mouse(event, x, y, flags, param):
        nonlocal drawing, x0, y0, x1, y1
        if event == cv2.EVENT_LBUTTONDOWN:
            drawing = True
            x0, y0 = x, y
            x1, y1 = x, y
        elif event == cv2.EVENT_MOUSEMOVE and drawing:
            x1, y1 = x, y
        elif event == cv2.EVENT_LBUTTONUP:
            drawing = False
            x1, y1 = x, y
            x_min, x_max = sorted([x0, x1])
            y_min, y_max = sorted([y0, y1])
            r = Rect(x=int(x_min), y=int(y_min), w=int(x_max - x_min), h=int(y_max - y_min))
            set_rect(current_region, r)

    def adjust_rect(dx: int = 0, dy: int = 0, delta: int = 0) -> None:
        r = get_rect(current_region)
        if r is None:
            return
        if delta != 0:
            r = Rect(
                x=r.x - delta // 2,
                y=r.y - delta // 2,
                w=r.w + delta,
                h=r.h + delta,
            )
        else:
            r = Rect(x=r.x + dx, y=r.y + dy, w=r.w, h=r.h)
        set_rect(current_region, r)

    win = "HUD Calibrator"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win, on_mouse)

    while True:
        canvas = img.copy()

        # draw existing rects
        for rn in region_names:
            r = get_rect(rn)
            if r is None:
                continue
            color = (0, 255, 0) if rn == current_region else (180, 180, 180)
            cv2.rectangle(canvas, (r.x, r.y), (r.x + r.w, r.y + r.h), color, 2)
            cv2.putText(canvas, rn, (r.x, max(20, r.y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        # draw currently drawn preview
        if drawing:
            x_min, x_max = sorted([x0, x1])
            y_min, y_max = sorted([y0, y1])
            cv2.rectangle(canvas, (x_min, y_min), (x_max, y_max), (0, 255, 255), 2)

        active_rect = get_rect(current_region)
        coords = "unset"
        if active_rect is not None:
            coords = f"x={active_rect.x} y={active_rect.y} w={active_rect.w} h={active_rect.h}"
        cv2.putText(
            canvas,
            f"Editing: {current_region} | {coords}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            canvas,
            "Mouse drag = draw | 1/2/3 switch | arrows move | +/- resize | s save | q quit",
            (10, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            1,
        )

        cv2.imshow(win, canvas)
        key = cv2.waitKey(20)
        key_low = key & 0xFF
        if key_low == ord("q"):
            break
        if key_low == ord("s"):
            updated = update_hud_profiles(raw, profile, w, h, regions)
            with open(out_path, "w", encoding="utf-8") as f:
                yaml.safe_dump(updated, f, sort_keys=False)
            raw = updated
            typer.echo(f"Saved HUD profiles: {out_path}")
        if key_low == ord("1"):
            current_region = "center_banner"
        if key_low == ord("2"):
            current_region = "kill_feed"
        if key_low == ord("3"):
            current_region = "top_bar"
        if key in (82, 2490368, 65362):
            adjust_rect(dy=-2)
        if key in (84, 2621440, 65364):
            adjust_rect(dy=2)
        if key in (81, 2424832, 65361):
            adjust_rect(dx=-2)
        if key in (83, 2555904, 65363):
            adjust_rect(dx=2)
        if key_low in (ord("+"), ord("=")):
            adjust_rect(delta=6)
        if key_low in (ord("-"), ord("_")):
            adjust_rect(delta=-6)

    cv2.destroyAllWindows()


@app.command("debug-template-score")
def debug_template_score(
    input: pathlib.Path = typer.Option(..., exists=True, help="Input mp4"),
    profile: str = typer.Option(..., help="HUD profile name (e.g., 1920x1080)"),
    timestamp: float = typer.Option(..., help="Timestamp (sec) to capture"),
    template_label: str = typer.Option(..., help="Template label (spike_planted or spike_defused)"),
    region: str = typer.Option("center_banner", help="Region name (center_banner)"),
    config: pathlib.Path = typer.Option("configs/default.yaml", help="Path to config YAML"),
) -> None:
    """Print template match score for a single frame crop."""
    from vod_highlighter.vision.template_match import load_template_gray, match_template_normcorr

    _validate_timestamp(input, timestamp)
    cfg = load_app_config(pathlib.Path(config))
    prof = load_profile(cfg.paths.hud_profiles, profile)

    if region != "center_banner":
        raise typer.BadParameter("Only 'center_banner' is supported for template scoring.")
    if region not in prof.regions:
        raise typer.BadParameter(f"Region '{region}' not found in profile '{profile}'.")

    allowed_labels = {"spike_planted", "spike_defused"}
    if template_label not in allowed_labels:
        raise typer.BadParameter("Template label must be one of: spike_planted, spike_defused.")

    template_path = pathlib.Path(cfg.paths.templates_dir) / profile / f"{template_label}.png"
    template = load_template_gray(template_path)
    if template is None:
        typer.secho(
            "Template not found. Capture it with:\n"
            f"  vod-highlighter capture-template --input <vod.mp4> --profile {profile} "
            f"--timestamp <sec> --region center_banner --label {template_label} --out {template_path.parent}",
            err=True,
        )
        raise typer.Exit(code=1)

    rect = prof.regions[region]
    tmp_png = pathlib.Path(".") / f"_debug_frame_{timestamp:.3f}.png"
    try:
        extract_frame_png(input, timestamp, tmp_png)
        import cv2

        img = cv2.imread(str(tmp_png), cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("Failed to read debug frame.")
        crop_img = crop(img, rect)
        if crop_img.size == 0:
            raise RuntimeError("Crop region is empty. Recheck HUD profile coordinates.")

        result = match_template_normcorr(crop_img, template)
    finally:
        tmp_png.unlink(missing_ok=True)

    typer.echo(f"{result.score:.4f}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
