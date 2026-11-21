#!/usr/bin/env bash
# 安装 / 卸载泽众「管家婆每天北京时间 17:30 增量复制」LaunchAgent
# 用法：
#   bash scripts/install_gjp_auto_sync.sh install
#   bash scripts/install_gjp_auto_sync.sh uninstall
#   bash scripts/install_gjp_auto_sync.sh run-once   # 立即补跑（FORCE）
set -euo pipefail

LABEL=com.zezong.gjp-auto-sync
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
SRC_PLIST="${SCRIPT_DIR}/${LABEL}.plist"
DST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_NUM="$(id -u)"

cmd="${1:-install}"

render_plist() {
  local tmp
  tmp="$(mktemp)"
  sed -e "s|__ZZ_ROOT__|${ROOT}|g" "${SRC_PLIST}" > "${tmp}"
  echo "${tmp}"
}

run_once() {
  cd "$ROOT"
  GJP_SYNC_FORCE=1 bash "${SCRIPT_DIR}/run_gjp_auto_sync_1730.sh"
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

chmod +x "${SCRIPT_DIR}/run_gjp_auto_sync_1730.sh"
mkdir -p "$HOME/Library/LaunchAgents"
TMP_PLIST="$(render_plist)"
cp -f "$TMP_PLIST" "$DST"
rm -f "$TMP_PLIST"

launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
if ! launchctl bootstrap "gui/${UID_NUM}" "$DST" 2>/tmp/gjp_launch_bootstrap.err; then
  launchctl unload "$DST" 2>/dev/null || true
  launchctl load "$DST" 2>/tmp/gjp_launch_load.err || true
fi

echo "installed $DST"
echo "schedule: poll every 15m; runs only in Asia/Shanghai 17:25-17:40"
echo "logs: /tmp/gjp_auto_sync.{out,err,log}"
launchctl print "gui/${UID_NUM}/${LABEL}" 2>/dev/null | head -30 || launchctl list | grep zezong || true
echo "tip: bash $0 run-once   # 立刻补跑（需有效管家婆会话）"
