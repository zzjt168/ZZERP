#!/usr/bin/env bash
# 启动带 CDP 的 Chrome（独立配置，首次需微信扫码）
set -euo pipefail
PORT="${1:-9222}"
DIR="${GJP_CHROME_PROFILE:-/Users/admin/AI_Workspace/zezong-zhiguan/tmp/chrome-gjp-profile}"
mkdir -p "$DIR"
if curl -sS -m 1 "http://127.0.0.1:${PORT}/json/version" >/dev/null 2>&1; then
  echo "CDP already up on :${PORT}"
  exit 0
fi
nohup "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port="$PORT" \
  --user-data-dir="$DIR" \
  --no-first-run \
  --no-default-browser-check \
  "https://web.graspishop.com/" \
  >/tmp/chrome-gjp-cdp.log 2>&1 &
sleep 2
curl -sS -m 3 "http://127.0.0.1:${PORT}/json/version" | head -c 200 || true
echo
echo "CDP http://127.0.0.1:${PORT}  profile=$DIR"
