#!/usr/bin/env bash
set -euo pipefail

# Example:
#   bash scripts/run_demo_local.sh data/raw_vods/match.mp4 1920x1080
#
# This script assumes you've installed the package:
#   pip install -e ".[dev]"
INPUT="${1:-}"
PROFILE="${2:-1920x1080}"
if [[ -z "$INPUT" ]]; then
  echo "Usage: $0 path/to/vod.mp4 [profile]"
  exit 1
fi

vod-highlighter run --input "$INPUT" --profile "$PROFILE" --out outputs/run_local
# Eval is optional; will skip if GT path doesn't exist
if [[ -f "data/samples/sample_events_gt.json" ]]; then
  vod-highlighter eval --pred outputs/run_local/events_pred.json --gt data/samples/sample_events_gt.json --out outputs/run_local/metrics.json || true
fi

echo "Done. See outputs/run_local/"
