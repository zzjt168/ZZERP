#!/usr/bin/env bash
# 安装 / 卸载泽众「管家婆定时增量」LaunchAgent（每小时）
set -euo pipefail
LABEL=com.zezong.gjp-auto-sync
SRC="/Users/admin/AI_Workspace/zezong-zhiguan/scripts/${LABEL}.plist"
DST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_NUM="$(id -u)"

cmd="${1:-install}"
if [[ "$cmd" == "uninstall" ]]; then
  launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  rm -f "$DST"
  echo "uninstalled $LABEL"
  exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents"
cp -f "$SRC" "$DST"
launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
if ! launchctl bootstrap "gui/${UID_NUM}" "$DST" 2>/tmp/gjp_launch_bootstrap.err; then
  # 沙箱/权限失败时退回 load（旧接口）
  launchctl unload "$DST" 2>/dev/null || true
  launchctl load "$DST" 2>/tmp/gjp_launch_load.err || true
fi
echo "installed $DST"
launchctl print "gui/${UID_NUM}/${LABEL}" 2>/dev/null | head -20 || launchctl list | grep zezong || true
# 立刻跑一轮
cd /Users/admin/AI_Workspace/zezong-zhiguan
PYTHONPATH=. ./.venv/bin/python -m zezong.gjp_auto_sync || true
