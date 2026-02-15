# MASTER_CODEX_TASKS — curated prompts for extending this repo

Use these prompts with your coding assistant to implement features incrementally. Each task should include:
- acceptance criteria (tests or measurable behavior)
- a small demo command

## MVP hardening
1) **Stream processing for killfeed diff**
   - Replace disk-based frame sampling with ffmpeg piping raw frames.
   - Acceptance: identical killfeed timestamps (±0.2s) on a test clip; 50% less disk usage.

2) **Better killfeed event detection**
   - Add adaptive thresholding + refractory period based on local noise.
   - Acceptance: FP/hour decreases on a 40-min VOD without reducing recall on a labeled subset.

3) **Template capture UX**
   - Add a preview of crop and confirmation step in CLI.
   - Acceptance: user sees crop and can accept/retry.

## ML verifier (next stage)
4) **Clip classifier over HUD crops**
   - Train a small CNN classifier on center_banner crops to predict planted/defused/none.
   - Acceptance: >95% precision on a held-out set; export weights and inference path.

5) **Audio+Vision fusion verifier**
   - Add audio spectrogram branch and fuse with vision embedding.
   - Acceptance: improves recall on planted/defused when banner is partially occluded.

## Coach analytics (future)
6) **Round segmentation**
   - Detect round start/end from top bar.
   - Acceptance: output per-round timeline with accurate round boundaries.

7) **Player identity**
   - Detect IGN in killfeed with OCR + string matching to classify kill_by_me vs death_of_me.
   - Acceptance: correct attribution on a labeled sample of 100 killfeed events.

## Quality / DevEx
8) **Add GitHub Actions CI**
   - Run ruff + pytest on push.
   - Acceptance: passing pipeline with status badge.

