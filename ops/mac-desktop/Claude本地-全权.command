#!/bin/bash
# Claude Code 本地版 · 全权模式 — 类似 Codex，自动执行命令/改文件
# ⚠️ 仅在本机可信环境使用
# 若无法双击运行: chmod +x ~/Desktop/Claude本地-全权.command
# 默认模型: Qwen3.5-VL-122B-A10B-4bit-MLX-CRACK-X

set -euo pipefail

WORKSPACE="/Users/admin/.qclaw/workspace"
HOME_DIR="/Users/admin"
OMLX_URL="http://127.0.0.1:8000"
OMLX_KEY="123456"
OMLX_MODEL="Qwen3.5-VL-122B-A10B-4bit-MLX-CRACK-X"

if [ ! -x "$0" ]; then
  chmod +x "$0"
  exec "$0" "$@"
fi

echo ""
echo "╔══════════════════════════════════════════════╗"
echo "║   Claude Code · 本地 oMLX · 全权模式        ║"
echo "╚══════════════════════════════════════════════╝"
echo "⚠️  将自动执行命令和修改文件，请确认环境可信"
echo "🧠 模型: ${OMLX_MODEL}"
echo ""

unset all_proxy ALL_PROXY http_proxy https_proxy HTTP_PROXY HTTPS_PROXY

export ANTHROPIC_BASE_URL="$OMLX_URL"
export ANTHROPIC_AUTH_TOKEN="$OMLX_KEY"
export ANTHROPIC_API_KEY=""
export ANTHROPIC_MODEL="$OMLX_MODEL"
export CLAUDE_CODE_ATTRIBUTION_HEADER="0"
export API_TIMEOUT_MS="3000000"
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1"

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
echo "🔓 权限: bypassPermissions + 全盘可读"
echo ""

cd "$WORKSPACE"
exec /opt/homebrew/bin/claude \
  --model "$OMLX_MODEL" \
  --dangerously-skip-permissions \
  --add-dir "$HOME_DIR" \
  --add-dir "$WORKSPACE" \
  --add-dir "/Users/admin/AI-HQ" \
  --add-dir "/Applications"
