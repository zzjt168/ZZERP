#!/usr/bin/env bash
# 等管家婆登录成功后，自动抓核心页图纸（SingleFile）
# ⚠️ 2026-07-28：登录只允许在 Cursor 右侧；本脚本只监视已有 CDP，禁止再开 Chrome 扫码。
# 用法: bash scripts/gjp_wait_login_and_capture.sh [端口] [最长等待秒]
set -euo pipefail
PORT="${1:-9226}"
MAX_WAIT="${2:-600}"
CDP="http://127.0.0.1:${PORT}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "等待管家婆登录（最长 ${MAX_WAIT}s）CDP=${CDP}"
echo "提示：请只在 Cursor 右侧登录；此处不要另开 Chrome 扫码。"
start=$(date +%s)
while true; do
  now=$(date +%s)
  if (( now - start > MAX_WAIT )); then
    echo "超时：仍未登录。请到 Cursor 右侧登录管家婆后再试。" >&2
    exit 1
  fi
  if ! curl -sf -m 2 "${CDP}/json/list" >/dev/null 2>&1; then
    echo "CDP 未就绪（不会自动开登录窗）。请用 Cursor 右侧已登录态，或仅导出 session。"
    sleep 5
    continue
  fi
  state=$(curl -sf -m 3 "${CDP}/json/list" | python3 -c '
import sys,json
d=json.load(sys.stdin)
ok=False; login=False; url=""
for x in d:
  u=x.get("url") or ""
  if "graspishop.com" not in u: continue
  url=u
  if "/login" in u: login=True
  if "version/" in u and "/login" not in u: ok=True
print("ready" if ok else ("login" if login else "other"), url[:120])
' 2>/dev/null || echo "down")
  echo "  $(date +%H:%M:%S) $state"
  if [[ "$state" == ready* ]]; then
    echo "已进工作台，开始抓核心页…"
    python3 scripts/gjp_capture_page_html.py --cdp "$CDP" --batch-priority --mode singlefile
    exit $?
  fi
  sleep 5
done
