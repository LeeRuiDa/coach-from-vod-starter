# Coach from VOD — Valorant VOD Review / Highlight Detector (Baseline)

**Goal (MVP):** Given a Valorant recorded VOD (`.mp4`), automatically detect key moments (**spike planted/defused + multi-kill**), output a JSON timeline, and export highlight clips.

This repository ships a **HUD + Audio first** baseline that is:
- fast and local (no external APIs, no GPU required),
- configurable by resolution HUD profiles,
- easy to extend into deeper “coach analytics” later.

> **Ethics / Legal note**  
> Use **permissioned footage only** (your own gameplay recordings or content you are authorized to process).  
> This project is for analysis/highlight generation, not cheating or automation in live play.

---

## Quickstart

### 0) Prereqs
- **Python 3.11+**
- **ffmpeg** installed and available on PATH (`ffmpeg`, `ffprobe`)
- On macOS: `brew install ffmpeg`  
  On Ubuntu: `sudo apt-get install ffmpeg`

### 1) Install
Recommended (editable):
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[demo,dev]"   # demo optional; dev optional
```

### 2) Calibrate HUD regions (important)
Coordinates vary with recording resolution/HUD scale/overlays.

```bash
vod-highlighter calibrate-hud --input path/to/vod.mp4 --profile 1920x1080 --timestamp 60 --out configs/hud_profiles.yaml
```

### 3) Capture templates (for spike planted/defused)
Pick timestamps where the banner is clearly visible:

```bash
vod-highlighter capture-template --input vod.mp4 --profile 1920x1080 --timestamp 812.3 --region center_banner --label spike_planted --out assets/templates/1920x1080/
vod-highlighter capture-template --input vod.mp4 --profile 1920x1080 --timestamp 945.1 --region center_banner --label spike_defused --out assets/templates/1920x1080/
```
If a template already exists, add `--force` to overwrite it.

### Calibration checklist
- Choose the correct profile for your recording resolution (e.g., `1920x1080`).
- Run `calibrate-hud` and adjust `center_banner`, `kill_feed`, and `top_bar` until crops are tight.
- Verify crops by re-opening the calibrator and confirming coordinates persist in `configs/hud_profiles.yaml`.
- Capture `spike_planted` and `spike_defused` templates from clear frames.
- Run a quick match check and confirm the score clears your threshold (default ~0.65 in `configs/thresholds.yaml`).
- Restart and re-run once to ensure the saved profile still matches your HUD.
- Common failure: wrong HUD scale, stretched resolution, or overlays covering the HUD.

Quick match check example:
```bash
vod-highlighter debug-template-score --input vod.mp4 --profile 1920x1080 --timestamp 812.3 --template-label spike_planted
```

### 4) Run pipeline
```bash
vod-highlighter run --input path/to/vod.mp4 --profile 1920x1080 --out outputs/run_001
```

Outputs:
- `outputs/run_001/events_pred.json`
- `outputs/run_001/clips/*.mp4`
- `outputs/run_001/logs/run.log`

### 5) Evaluate (optional, if you have GT annotations)
```bash
vod-highlighter eval --pred outputs/run_001/events_pred.json --gt data/annotations/match_001_events_gt.json --out outputs/run_001/metrics.json
```

---

## Demo (Streamlit)

```bash
streamlit run demo/streamlit_app.py
```

Upload an mp4, select a profile, run detection, view events + download clips.

---

## Baseline algorithms (implemented)

### 1) Audio RMS peak detection
- RMS over audio with **window=100ms**, **hop=50ms**
- Peak if: `RMS > mean + k*std` (k in `configs/thresholds.yaml`)
- Cooldown: default **1.0s**
- Produces candidate timestamps for banner detection (reduces compute)

### 2) Center banner detection (template matching default)
- Crop `center_banner` region from frames near candidate timestamps
- `cv2.matchTemplate` normalized correlation
- If score > threshold ⇒ event interval `[t-1s, t+1s]` with confidence=score
- Optional OCR mode exists behind extra dependency (see below)

### 3) Kill feed “new entry” detection (no OCR)
- Crop `kill_feed` from sampled frames at `frames_fps` (default 10fps)
- Compute frame-to-frame diff metric: mean absolute difference (grayscale)
- Detect spikes in diff metric ⇒ timestamps of kill feed updates

### 4) Multikill logic
- Sliding window `W=8s`
- If `>=2` kills within window ⇒ `multikill` interval from first kill to last kill + tail padding
- Labels in meta: `double/triple/quad/ace` based on count

### 5) Stitching / hysteresis
- Merge adjacent intervals within gap `merge_gap_sec`
- Remove tiny intervals < `min_duration_sec`

### 6) Clip export (ffmpeg)
- For each event interval `[t0, t1]`, export `[t0-8s, t1+4s]` (clamped)
- First attempt: stream copy (`-c copy`)
- Auto fallback: re-encode (`libx264` + `aac`) if copy fails due to keyframes

---

## Configuration

- `configs/default.yaml` — pipeline settings
- `configs/thresholds.yaml` — detection thresholds
- `configs/hud_profiles.yaml` — crop rectangles per resolution profile
- `assets/templates/<profile>/` — banner templates captured from your footage

---

## Annotation format & evaluation methodology

### Event schema
```json
{
  "video_id": "match_001",
  "fps": 60,
  "duration_sec": 2400.0,
  "events": [
    {"type": "spike_planted", "t_start": 812.3, "t_end": 814.1, "confidence": 0.92, "meta": {"source": "template"}}
  ]
}
```

### Matching for metrics
We match predicted and GT events **per type** using **interval IoU**:
- `IoU = overlap / union`
- A match occurs if `IoU >= iou_threshold` (default 0.3)
- Greedy matching (highest IoU first)

Metrics:
- Precision/Recall per event type
- FP/hour (false positives per hour of video)
- Mean start/end time offset for matched events

See: `src/vod_highlighter/eval/metrics.py`

---

## Known failure modes (and fixes)

1) **HUD scale changed / overlays covering kill feed**  
   → re-run `calibrate-hud`, ensure overlays do not block regions.

2) **Template mismatch (different language, gamma, UI scale)**  
   → recapture templates from your recordings; consider OCR mode.

3) **Kill feed diff spikes from camera flashes / UI animations**  
   → adjust `killfeed_change.k_std`, increase cooldown, tighten crop region.

4) **Muted audio / music drowns announcer**  
   → audio peaks produce fewer candidates; enable fallback banner scan.

---

## Roadmap (scaffolded, not implemented)
- `coach/analytics.py`: scoreboard/economy/round parsing
- `coach/player_identity.py`: distinguish kill_by_me vs death_of_me by detecting IGN in kill feed
- `coach/tracker_link.py`: structured match metadata (manual entry now; integrations later)
- ML verifier: replace templates/diffs with a small trained verifier over HUD crops + audio

---

## OCR optional
Install:
```bash
pip install -e ".[ocr]"
```
Also install Tesseract binary for your OS, then set:
- `vision.use_ocr_if_available: true` in `configs/default.yaml`

OCR is **optional** and the MVP runs without it.
