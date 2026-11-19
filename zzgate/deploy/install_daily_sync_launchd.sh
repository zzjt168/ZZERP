#!/usr/bin/env bash
# 安装 / 卸载 ZZGate 每日 17:30 同步 LaunchAgent（macOS）
# 用法：
#   bash zzgate/deploy/install_daily_sync_launchd.sh install
#   bash zzgate/deploy/install_daily_sync_launchd.sh uninstall
#   bash zzgate/deploy/install_daily_sync_launchd.sh run-once   # 手动补跑
set -euo pipefail

LABEL=com.zzgate.daily-sync
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ZZGATE_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SRC_PLIST="${SCRIPT_DIR}/${LABEL}.plist"
DST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_NUM="$(id -u)"

# 优先仓库 venv，否则 python3
if [[ -x "${ZZGATE_ROOT}/.venv/bin/python" ]]; then
  PY="${ZZGATE_ROOT}/.venv/bin/python"
else
  PY="$(command -v python3)"
fi

CONFIG="${ZZ_CONFIG_YAML:-${ZZGATE_ROOT}/config/settings.example.yaml}"
cmd="${1:-install}"

render_plist() {
  local tmp
  tmp="$(mktemp)"
  sed \
    -e "s|__ZZGATE_PYTHON__|${PY}|g" \
    -e "s|__ZZGATE_ROOT__|${ZZGATE_ROOT}|g" \
    -e "s|__ZZGATE_CONFIG__|${CONFIG}|g" \
    "${SRC_PLIST}" > "${tmp}"
  echo "${tmp}"
}

run_once() {
  cd "${ZZGATE_ROOT}"
  export PYTHONPATH="${ZZGATE_ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"
  export TZ=Asia/Shanghai
  "${PY}" -u -m zzgate.tasks.scheduler --once --daily --force --config "${CONFIG}"
  "${PY}" -u -m zzgate sync-status --config "${CONFIG}" || true
}

if [[ "$cmd" == "uninstall" ]]; then
  launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  launchctl unload "$DST" 2>/dev/null || true
  rm -f "$DST"
  echo "uninstalled $LABEL"
  exit 0
fi

if [[ "$cmd" == "run-once" ]]; then
  run_once
  exit 0
fi

if [[ "$cmd" != "install" ]]; then
  echo "usage: $0 [install|uninstall|run-once]" >&2
  exit 2
fi

mkdir -p "$HOME/Library/LaunchAgents"
TMP_PLIST="$(render_plist)"
cp -f "${TMP_PLIST}" "$DST"
rm -f "${TMP_PLIST}"

launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
if ! launchctl bootstrap "gui/${UID_NUM}" "$DST" 2>/tmp/zzgate_launch_bootstrap.err; then
  launchctl unload "$DST" 2>/dev/null || true
  launchctl load "$DST" 2>/tmp/zzgate_launch_load.err || true
fi

echo "installed $DST"
echo "schedule: every day 17:30 local (set TZ/Asia/Shanghai); logs: /tmp/zzgate_daily_sync.{out,err}"
launchctl print "gui/${UID_NUM}/${LABEL}" 2>/dev/null | head -25 || launchctl list | grep zzgate || true
echo "tip: bash $0 run-once   # 手动补跑并看 sync-status"
