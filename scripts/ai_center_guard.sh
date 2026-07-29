#!/usr/bin/env bash
# Optional pre-commit / pre-push: Architecture Guard
# Usage: bash scripts/ai_center_guard.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH=.
python scripts/ai_center.py guard
