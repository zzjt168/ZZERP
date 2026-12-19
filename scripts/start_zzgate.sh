#!/bin/bash
# ZZGate API Server Startup Script
set -e

cd /srv/zzerp/zzgate/src
source /srv/zzerp/venv/bin/activate
export PYTHONPATH="/srv/zzerp/zzgate/src:$PYTHONPATH"
export PYTHONUNBUFFERED=1

# Run FastAPI server with uvicorn
# 8765 归主站 zzerp（seal_mobile_server）；ZZGate 独立端口默认 8768，避免端口冲突导致站挂
exec python3 -m uvicorn zzgate.api.app:app --host 0.0.0.0 --port "${ZZGATE_PORT:-8768}"
