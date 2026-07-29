#!/usr/bin/env bash
# Q3 战时：本机 AI 车道开机（M3 Ultra 96GB）
# 安全：不启动 Comfy Wan；不自动加载 32B；oMLX 保持手动/已有进程。
set -euo pipefail

echo "== Wartime local AI boot =="
echo "host: $(sysctl -n machdep.cpu.brand_string) · RAM $(sysctl -n hw.memsize | awk '{printf "%.0fGB",$1/1024/1024/1024}')"

# 1) Marvis daemon + app
if [[ -d /Applications/Marvis.app ]]; then
  open -a Marvis >/dev/null 2>&1 || true
  launchctl kickstart -k "gui/$(id -u)/com.tencent.mac.marvis.daemon" 2>/dev/null || true
  echo "[ok] Marvis open/kickstart attempted"
else
  echo "[miss] Marvis.app not in /Applications — install from Tencent Marvis"
fi

# 2) Ollama 24h duty (embed lane)
if command -v brew >/dev/null 2>&1; then
  brew services start ollama >/dev/null 2>&1 || true
fi
if ! curl -sf -m 2 http://127.0.0.1:11434/api/tags >/dev/null; then
  echo "[warn] ollama API not up yet — trying serve in background"
  (OLLAMA_FLASH_ATTENTION=1 /opt/homebrew/bin/ollama serve >/tmp/ollama-wartime.log 2>&1 &) || true
  sleep 2
fi

if curl -sf -m 3 http://127.0.0.1:11434/api/tags >/dev/null; then
  echo "[ok] Ollama :11434 up"
  /opt/homebrew/bin/ollama list || true
else
  echo "[fail] Ollama not reachable"
fi

# 3) Ensure embed model (small) — pull if missing
if command -v ollama >/dev/null 2>&1; then
  if ! ollama list 2>/dev/null | grep -q 'nomic-embed-text'; then
    echo "[pull] nomic-embed-text …"
    ollama pull nomic-embed-text || true
  else
    echo "[ok] nomic-embed-text present"
  fi
fi

# 4) oMLX status (do NOT autostart LaunchAgent — keep DISABLED per dual-stack policy)
if curl -sf -m 2 http://127.0.0.1:8000/v1/models >/dev/null 2>&1 \
  || curl -s -m 2 http://127.0.0.1:8000/v1/models 2>&1 | grep -q 'API key\|authentication\|model'; then
  echo "[ok] oMLX :8000 responding (auth may be required)"
else
  echo "[info] oMLX :8000 down — start manually via omlx_manual_start.sh when needed"
fi

# 5) Hard ban reminder
if pgrep -lf '[Cc]omfy|[Ww]an' >/dev/null 2>&1; then
  if pgrep -lf 'omlx-server|oMLX' >/dev/null 2>&1; then
    echo "[DANGER] Comfy/Wan + oMLX both seen — STOP Wan or stop oMLX (AP watchdog risk)"
  fi
fi

echo "== done · see ai-center/HARDWARE_CAPACITY.md =="
