#!/usr/bin/env bash
# ⚠️ 已废弃「在此窗登录管家婆」用法（2026-07-28 定案）
# 管家婆只能一处在线：请只在 Cursor 右侧浏览器登录。
# 本脚本若再开 Chrome 扫码，会把右侧登录态挤下线。
# 需要 CDP 抓包时：优先用 Cursor 右侧已登录态 / 导出 session，不要在本窗登录。
# 强行启动请设：GJP_FORCE_CDP_CHROME=1
set -euo pipefail
if [[ "${GJP_FORCE_CDP_CHROME:-}" != "1" ]]; then
  cat <<'EOF' >&2
[停] 管家婆登录已定案：只在 Cursor 右侧浏览器登录，禁止本脚本再开 Chrome 扫码。
     否则会挤下线。若你确认需要无登录态的调试窗，再执行：
       GJP_FORCE_CDP_CHROME=1 bash scripts/gjp_chrome_cdp.sh
EOF
  exit 2
fi
# 管家婆专用 Chrome（独立端口，不碰泽众 :9222）
# 用法: GJP_FORCE_CDP_CHROME=1 bash scripts/gjp_chrome_cdp.sh [端口]
# 默认端口 9226
PORT="${1:-9226}"
DIR="${GJP_CHROME_PROFILE:-/Users/admin/AI_Workspace/zezong-zhiguan/tmp/chrome-gjp-profile}"
mkdir -p "$DIR"
if curl -sS -m 1 "http://127.0.0.1:${PORT}/json/version" >/dev/null 2>&1; then
  echo "GJP CDP already up on :${PORT}"
  curl -sS -m 2 "http://127.0.0.1:${PORT}/json/list" | python3 -c '
import sys,json
d=json.load(sys.stdin)
print("tabs",len(d))
for x in d:
  u=x.get("url") or ""
  if "graspishop" in u or "weixin" in u:
    print((x.get("title") or "")[:40],"|",u[:100])
'
  exit 0
fi
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [[ ! -x "$CHROME" ]]; then
  echo "Chrome not found: $CHROME" >&2
  exit 1
fi
nohup "$CHROME" \
  --remote-debugging-port="$PORT" \
  --remote-allow-origins="*" \
  --user-data-dir="$DIR" \
  --no-first-run \
  --no-default-browser-check \
  "about:blank" \
  >/tmp/chrome-gjp-cdp-${PORT}.log 2>&1 &
sleep 2.5
curl -sS -m 3 "http://127.0.0.1:${PORT}/json/version" | head -c 220 || true
echo
echo "GJP CDP http://127.0.0.1:${PORT}  profile=$DIR"
echo "⚠️ 请勿在此窗登录管家婆。登录只在 Cursor 右侧。"
echo "抓包脚本: python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:${PORT} ..."
