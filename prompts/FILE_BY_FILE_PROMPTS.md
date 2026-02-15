# FILE_BY_FILE_PROMPTS — per-module responsibilities & acceptance checks

## src/vod_highlighter/pipeline.py
Prompt:
- Refactor pipeline into explicit stages (audio, frames, banner, killfeed, multikill, export).
- Add timing logs per stage and surface a structured RunSummary object.

Acceptance:
- `vod-highlighter run ...` prints per-stage durations.
- All previous outputs remain identical.

## src/vod_highlighter/vision/killfeed_change.py
Prompt:
- Implement SSIM-based diff as optional path; fall back to mean abs diff.
- Add a unit test validating SSIM reduces false triggers in synthetic noise.

Acceptance:
- tests pass without extra deps
- SSIM path guarded behind optional dependency

## src/vod_highlighter/vision/ocr_optional.py
Prompt:
- Improve OCR preprocessing for UI text: contrast enhancement, morphology ops.
- Add language whitelist configuration.

Acceptance:
- OCR still optional; runs without pytesseract installed.

## src/vod_highlighter/eval/metrics.py
Prompt:
- Add segment-level average precision (mAP) style metric over confidence thresholds.
- Keep current precision/recall outputs unchanged.

Acceptance:
- metrics.json includes `average_precision` per type.

## src/vod_highlighter/coach/*
Prompt:
- Define stable interfaces for coach analytics modules; add placeholder tests.

Acceptance:
- mypy/ruff pass, and stubs remain importable.

