#!/usr/bin/env bash
# 安装泽众手机/网页服务 LaunchAgent（KeepAlive）
set -euo pipefail
LABEL=com.zezong.seal-mobile
ROOT="/Users/admin/AI_Workspace/zezong-zhiguan"
SRC="$ROOT/scripts/${LABEL}.plist"
DST="$HOME/Library/LaunchAgents/${LABEL}.plist"
UID_NUM="$(id -u)"
PY="$ROOT/.venv/bin/python"
if [[ ! -x "$PY" ]]; then PY="$(command -v python3)"; fi

# 刷新 plist 内 python 路径
tmp="$(mktemp)"
sed "s|/Users/admin/AI_Workspace/zezong-zhiguan/.venv/bin/python|${PY}|g" "$SRC" > "$tmp"

cmd="${1:-install}"
if [[ "$cmd" == "uninstall" ]]; then
  launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  rm -f "$DST"
  echo "uninstalled $LABEL"
  exit 0
fi

# 先杀掉手启残留，避免端口占用
pkill -f 'zezong.seal_mobile_server' 2>/dev/null || true
sleep 1

mkdir -p "$HOME/Library/LaunchAgents"
cp -f "$tmp" "$DST"
rm -f "$tmp"
launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
if ! launchctl bootstrap "gui/${UID_NUM}" "$DST" 2>/tmp/zezong_mobile_bootstrap.err; then
  launchctl unload "$DST" 2>/dev/null || true
  launchctl load "$DST" 2>/tmp/zezong_mobile_load.err || true
fi
echo "installed $DST"
sleep 2
curl -s "http://127.0.0.1:8765/api/health" || true
echo
launchctl print "gui/${UID_NUM}/${LABEL}" 2>/dev/null | head -15 || true
