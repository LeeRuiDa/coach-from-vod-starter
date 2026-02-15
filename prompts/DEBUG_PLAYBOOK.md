# DEBUG_PLAYBOOK — diagnosing common failures

## 1) No events detected
Checklist:
- Confirm ffmpeg extracted frames and audio into `outputs/.../tmp/`.
- Run `vod-highlighter calibrate-hud ...` and confirm rectangles align with HUD.
- Ensure templates exist at `assets/templates/<profile>/spike_planted.png` and `spike_defused.png`.
- Lower thresholds in `configs/thresholds.yaml` temporarily to test sensitivity.

## 2) Lots of false multikills
Cause: killfeed diff spikes on animations/flash effects.
Fix:
- tighten `kill_feed` crop to only include kill text/icons
- increase `killfeed_change.k_std`
- increase `killfeed_change.cooldown_sec`
- drop `ffmpeg.frames_fps` to 5 (less sensitivity)

## 3) Spike planted/defused not detected
Cause: template mismatch (different language / UI scale / bloom)
Fix:
- capture templates from your own footage (same settings)
- re-run with OCR mode (optional)
- ensure `center_banner` crop is tight and includes the text

## 4) Clips are empty / cut at wrong time
Cause: stream-copy cut can land on non-keyframes.
Fix:
- pipeline auto-fallbacks to re-encode; if your ffmpeg errors persist, set:
  clip_export.prefer_stream_copy: false

## 5) OCR outputs gibberish
Fix:
- increase crop tightness
- use higher resolution recordings
- tweak preprocessing in `ocr_optional.py`
- set Tesseract language packs correctly (system install)

## 6) Time drift between audio and frames
If audio peaks don’t align with banner frames:
- rely less on audio peaks (increase fallback scanning)
- verify FPS and that frame sampling started at t=0
- if needed, implement direct frame extraction at exact candidate timestamps

