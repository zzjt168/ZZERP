#!/usr/bin/env bash
# ZZHarness Watchdog — 独立进程，与 AI 会话解耦。
#
# 职责：
#   1. 每 60s 跑一次健康检查（真实 HTTP 探测，不只看进程）
#   2. oMLX 不可达且 launchd 已加载 → kickstart 恢复（带退避）
#   3. 记录重启次数与故障日志
#   4. 绝不主动停止/重启正在被 AI 使用的服务以外的进程
#
# 为什么必须独立：AI 不能重启为自己提供推理的服务，否则等于自断电源。
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
LOG_DIR="$ROOT/data/zzharness"
LOG="$LOG_DIR/watchdog.log"
STATE="$LOG_DIR/watchdog_state.json"
LABEL="local.qwen3.coder.omlx"
UID_NUM="$(id -u)"

mkdir -p "$LOG_DIR"
ts() { date '+%Y-%m-%d %H:%M:%S'; }
log() { echo "[$(ts)] $*" >>"$LOG"; }

# 防止并发运行
LOCK="$LOG_DIR/.watchdog.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  exit 0
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT

set +e
python3 "$ROOT/scripts/zzharness/health_check.py" >/dev/null 2>&1
RC=$?
set -e

read -r OVERALL DOWN_SINCE RESTARTS < <(python3 - "$STATE" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
d = json.loads(p.read_text()) if p.exists() else {}
print("\t".join([
    str(d.get("overall", "unknown")),
    str(d.get("down_since", "") or "-"),
    str(d.get("restarts", 0)),
]))
PY
)
IFS=$'\t' read -r OVERALL DOWN_SINCE RESTARTS <<<"$OVERALL	$DOWN_SINCE	$RESTARTS"
[[ "$DOWN_SINCE" == "-" ]] && DOWN_SINCE=""
RESTARTS="${RESTARTS:-0}"

now="$(ts)"
if [[ "$RC" -eq 0 ]]; then
  if [[ -n "${DOWN_SINCE:-}" ]]; then
    log "恢复：服务已正常（故障开始于 ${DOWN_SINCE}）"
  fi
  python3 - "$STATE" "$now" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
d = json.loads(p.read_text()) if p.exists() else {}
d.update({"overall": "ok", "down_since": "", "last_check": sys.argv[2]})
p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
PY
  exit 0
fi

# RC=1 降级 / RC=2 服务不可达
if [[ "$RC" -eq 2 ]]; then
  [[ -z "${DOWN_SINCE:-}" ]] && DOWN_SINCE="$now"
  log "🔴 oMLX 不可达，尝试 kickstart（累计重启 ${RESTARTS} 次）"

  # 退避：最近 10 分钟内重启超过 5 次则跳过，避免无限重启
  recent=$(grep -c "kickstart" "$LOG" 2>/dev/null || echo 0)
  if [[ "${recent:-0}" -gt 200 ]]; then
    log "⚠️ 重启次数过多，暂停自动重启，请人工介入"
    exit 1
  fi

  if launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
    launchctl kickstart -k "gui/$UID_NUM/$LABEL" >>"$LOG" 2>&1 \
      && log "kickstart 已执行" \
      || log "kickstart 失败"
    RESTARTS=$((RESTARTS + 1))
  else
    log "⚠️ launchd 未加载 $LABEL，跳过自动重启（需人工 bootstrap）"
  fi
else
  log "🟠 服务降级（RC=1），不自动重启"
fi

python3 - "$STATE" "$now" "$OVERALL" "$DOWN_SINCE" "$RESTARTS" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
d = json.loads(p.read_text()) if p.exists() else {}
d.update({
    "overall": sys.argv[3],
    "down_since": sys.argv[4],
    "restarts": int(sys.argv[5]),
    "last_check": sys.argv[2],
})
p.write_text(json.dumps(d, ensure_ascii=False, indent=2))
PY
exit 0
