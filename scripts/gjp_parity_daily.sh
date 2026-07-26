#!/usr/bin/env bash
# 每日：三端同一壳对照 ≥1000 轮 + 管家婆数据吸收/备份
# 见 docs/GJP_SHELL_TAKEOVER.md · zezong/shell_contract.py · zezong/gjp_data_sync.py
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source .venv/bin/activate
export PYTHONPATH=.

echo "[1/2] 壳对照 1000 轮（同一契约，不三端分叉） $(date '+%F %T')"
python -m zezong.gjp_parity_loop --rounds 1000 --browser

echo "[2/2] 管家婆数据吸收 + 镜像备份 $(date '+%F %T')"
python -m zezong.gjp_data_sync --absorb

echo "[gjp_parity_daily] done $(date '+%F %T')"
