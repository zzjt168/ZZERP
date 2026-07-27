#!/usr/bin/env bash
# 本机 AI 强度每日评比（Cursor 总指挥出具）
set -euo pipefail
ROOT="/Users/admin/AI_Workspace/zezong-zhiguan"
cd "$ROOT"
export PYTHONPATH=.
export PYTHONUNBUFFERED=1
# shellcheck disable=SC1091
source .venv/bin/activate
mkdir -p tmp/logs
python -m zezong.ai_daily_score >>"tmp/logs/ai_daily_score_$(date +%Y%m%d).log" 2>&1
# 同步一份到桌面方便老板打开（可选）
HUB="${HUB:-/Users/admin/ai-hq/泽众人效管理系统}"
cp -a "$HUB/_系统/ai_daily_scores/latest.md" "$HUB/_系统/AI强度日报-最新.md" 2>/dev/null || true
echo "DONE $(date +%Y-%m-%dT%H:%M:%S)"
