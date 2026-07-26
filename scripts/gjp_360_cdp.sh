#!/usr/bin/env bash
set -euo pipefail
PORT="${1:-9225}"
DIR="${GJP_360_PROFILE:-/Users/admin/AI_Workspace/zezong-zhiguan/tmp/360-gjp-profile}"
mkdir -p "$DIR"
if curl -sS -m 1 "http://127.0.0.1:${PORT}/json/version" >/dev/null 2>&1; then
  echo "360 CDP already up on :${PORT}"
  curl -sS -m 2 "http://127.0.0.1:${PORT}/json/list" | python3 -c 'import sys,json;d=json.load(sys.stdin);print("tabs",len(d));
[print((x.get("title") or "")[:40],"|",(x.get("url") or "")[:100]) for x in d if "graspishop" in (x.get("url") or "") or "weixin" in (x.get("url") or "")]'
  exit 0
fi
nohup "/Applications/360Chrome.app/Contents/MacOS/360Chrome" \
  --remote-debugging-port="$PORT" \
  --user-data-dir="$DIR" \
  --no-first-run \
  --no-default-browser-check \
  "https://web.graspishop.com/login/index.html" \
  >/tmp/360-gjp-cdp.log 2>&1 &
sleep 4
curl -sS -m 3 "http://127.0.0.1:${PORT}/json/version" | head -c 200 || true
echo
echo "360 CDP http://127.0.0.1:${PORT}  profile=$DIR"
