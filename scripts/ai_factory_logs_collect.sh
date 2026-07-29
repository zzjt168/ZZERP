#!/usr/bin/env bash
# AI Factory · 日志汇总（不跟密钥）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/ai-center/factory/logs"
mkdir -p "$DEST"/{ollama,omlx,marvis,openclaw,factory}
DAY="$(date +%Y-%m-%d)"

# Ollama
{ echo "=== ollama list @ $DAY ==="; /opt/homebrew/bin/ollama list 2>/dev/null || true
  echo "=== api tags ==="; curl -sf -m 2 http://127.0.0.1:11434/api/tags 2>/dev/null | head -c 2000 || echo down
} > "$DEST/ollama/${DAY}.txt" || true

# oMLX
{ echo "=== omlx :8000 ==="
  curl -s -m 2 http://127.0.0.1:8000/v1/models 2>&1 | head -c 500 || true
  echo
  tail -n 40 /tmp/omlx-serve.stdout.log 2>/dev/null || true
  tail -n 20 /tmp/omlx-serve.stderr.log 2>/dev/null || true
} > "$DEST/omlx/${DAY}.txt" || true

# Marvis
{ echo "=== marvis daemon ==="
  launchctl print "gui/$(id -u)/com.tencent.mac.marvis.daemon" 2>&1 | head -30 || true
  tail -n 40 "$HOME/Library/Logs/com.tencent.mac.marvis/daemon-stdout.log" 2>/dev/null || true
} > "$DEST/marvis/${DAY}.txt" || true

# OpenClaw (best-effort)
{ echo "=== openclaw ==="
  command -v openclaw >/dev/null && openclaw --version 2>&1 || true
} > "$DEST/openclaw/${DAY}.txt" || true

echo "logs → $DEST/*/${DAY}.txt"
