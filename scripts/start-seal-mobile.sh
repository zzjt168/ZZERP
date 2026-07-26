#!/usr/bin/env bash
# 启动泽众智管手机服务 + 给已连接华为机做 adb reverse
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PORT="${1:-8765}"
export PATH="/opt/homebrew/opt/openjdk@17/bin:$PATH"

if ! adb devices | grep -q $'\tdevice$'; then
  echo "没检测到手机。请打开 USB 调试并授权。"
  exit 1
fi
adb reverse "tcp:${PORT}" "tcp:${PORT}" || true
echo "adb reverse ok → 手机可访问 127.0.0.1:${PORT}"

# 若已有服务则跳过
if curl -sf "http://127.0.0.1:${PORT}/api/users" >/dev/null 2>&1; then
  echo "泽众智管服务已在跑"
else
  # shellcheck disable=SC1091
  source .venv/bin/activate
  nohup python -m zezong.seal_mobile_server >/tmp/zezong-seal-mobile.log 2>&1 &
  echo $! >/tmp/zezong-seal-mobile.pid
  sleep 1
  echo "服务已启动 pid=$(cat /tmp/zezong-seal-mobile.pid) 日志 /tmp/zezong-seal-mobile.log"
fi
