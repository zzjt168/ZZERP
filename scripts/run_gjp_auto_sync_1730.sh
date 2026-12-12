#!/usr/bin/env bash
# 北京时间每天 17:30 窗口内跑管家婆→泽众只读增量复制。
# LaunchAgent 可每 15 分钟唤醒本脚本；非窗口且未设 GJP_SYNC_FORCE=1 则直接退出。
# 失败重试 / 告警由 zezong.gjp_auto_sync 负责（GJP_SYNC_RETRIES、sync_alert.json）。
# 复制成功后默认把库三件套推到 vps-new（可用 GJP_SYNC_PUSH_VPS=0 关闭）。
# 本脚本不写死 host，推库交给 push_zzerp_db_vps.sh；直连 vps-new 被设备干扰时它会自动改走 vps-new-via-vps（ProxyJump vps）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
export TZ="${TZ:-Asia/Shanghai}"
# 默认重试 3 次；窗口外 FORCE 补跑同样生效
export GJP_SYNC_RETRIES="${GJP_SYNC_RETRIES:-3}"
export GJP_SYNC_RETRY_SLEEP="${GJP_SYNC_RETRY_SLEEP:-45}"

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

set +e
"$PY" -u -m zezong.gjp_auto_sync
SYNC_RC=$?
set -e

if [[ "$SYNC_RC" -ne 0 ]]; then
  echo "[FAIL] gjp_auto_sync rc=${SYNC_RC}；跳过推 VPS（见 /tmp/gjp_auto_sync.log 与 data_hub/_系统/sync_alert.json）"
  exit "$SYNC_RC"
fi

# 同步成功 → 推水位到生产 VPS（trap 保启服，避免 502）
if [[ "${GJP_SYNC_PUSH_VPS:-1}" == "1" ]]; then
  echo "[PUSH] sync ok → push_zzerp_db_vps.sh"
  if bash "${ROOT}/scripts/push_zzerp_db_vps.sh"; then
    echo "[PUSH] VPS db watermark updated"
  else
    echo "[PUSH][ALERT] 推库失败（本机同步已成功）。补跑：bash scripts/push_zzerp_db_vps.sh" >&2
    # 不把推库失败当成同步失败退出码，避免 LaunchAgent 反复重跑整段同步；
    # 告警写入可读日志，由运维巡检 / 人工补推。
    {
      echo "$(date '+%Y-%m-%dT%H:%M:%S') push_vps_failed after sync_ok"
    } >> /tmp/gjp_auto_sync.log 2>/dev/null || true
  fi
else
  echo "[PUSH] skipped (GJP_SYNC_PUSH_VPS=0)"
fi

exit 0
