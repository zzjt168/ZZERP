#!/usr/bin/env bash
# AI Factory · 一键恢复（骨架）— 新机/重装后快速回到可生产状态
# 不含密钥与数据库；只恢复算力工厂骨架。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
echo "== AI Factory recover =="
echo "repo: $ROOT"

# 1) brew tools
if command -v brew >/dev/null; then
  brew list ollama >/dev/null 2>&1 || brew install ollama
  brew services start ollama || true
fi

# 2) core models (disk only)
if command -v ollama >/dev/null; then
  ollama pull nomic-embed-text || true
  # 14b 可选：网络慢时可注释
  # ollama pull qwen2.5:14b || true
  # ollama pull deepseek-r1:14b || true
fi

# 3) wartime boot (Marvis + ollama green)
bash "$ROOT/scripts/local_ai_wartime_boot.sh" || true

# 4) sync org runtime
cd "$ROOT"
PYTHONPATH=. python scripts/ai_center.py sync || true
PYTHONPATH=. python scripts/ai_center.py factory || true

echo
echo "下一步人工："
echo "  - 装 Marvis.app（若缺失）"
echo "  - 手动启动 oMLX：见 models/_audit omlx_manual_start.sh（勿开 autostart）"
echo "  - 恢复资料库 DB / 密钥（不在本脚本）"
echo "  - 禁止：oMLX warm 时开 Comfy Wan"
echo "== done =="
