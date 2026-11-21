#!/usr/bin/env bash
# 北京时间每天 17:30 窗口内跑管家婆→泽众只读增量复制。
# LaunchAgent 可每 15 分钟唤醒本脚本；非窗口且未设 GJP_SYNC_FORCE=1 则直接退出。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export TZ="${TZ:-Asia/Shanghai}"

PY="${ROOT}/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="$(command -v python3)"
fi

# 北京时间墙钟：17:25–17:40 为执行窗；FORCE 可随时补跑
if [[ "${GJP_SYNC_FORCE:-0}" != "1" ]]; then
  HM="$("$PY" - <<'PY'
from datetime import datetime
from zoneinfo import ZoneInfo
now = datetime.now(ZoneInfo("Asia/Shanghai"))
print(f"{now.hour:02d}{now.minute:02d}")
PY
)"
  if [[ "$HM" < "1725" || "$HM" > "1740" ]]; then
    echo "[SKIP] Beijing HM=${HM} outside 17:25-17:40 (set GJP_SYNC_FORCE=1 to run now)"
    exit 0
  fi
fi

exec "$PY" -u -m zezong.gjp_auto_sync
