#!/bin/bash
# Claude Code 本地版 — 双击启动（oMLX + 工作区）
# 若无法双击运行: chmod +x ~/Desktop/Claude本地.command

set -euo pipefail

WORKSPACE="/Users/admin/.qclaw/workspace"
OMLX_URL="http://127.0.0.1:8000"
OMLX_KEY="123456"

if [ ! -x "$0" ]; then
  chmod +x "$0"
  exec "$0" "$@"
fi

echo ""
echo "╔══════════════════════════════════════════════╗"
echo "║   Claude Code · 本地 oMLX                   ║"
echo "╚══════════════════════════════════════════════╝"
echo ""

# 本地 API 不走代理
unset all_proxy ALL_PROXY http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

echo "📡 检查 oMLX ..."
if ! curl -sf --max-time 5 "${OMLX_URL}/health" >/dev/null; then
  echo "❌ oMLX 未运行 (${OMLX_URL})"
  echo "   请先启动: omlx start"
  echo ""
  read -p "按 Enter 退出..."
  exit 1
fi
echo "✅ oMLX 正常"
echo "📂 工作目录: ${WORKSPACE}"
echo ""

cd "$WORKSPACE"
# 使用 oMLX 官方集成：直连 8000，模型 ID 为本地 MLX 名称（非 claude-* 别名）
exec /opt/homebrew/bin/omlx launch claude --host 127.0.0.1 --port 8000 --api-key "$OMLX_KEY"
