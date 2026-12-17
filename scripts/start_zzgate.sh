#!/bin/bash
# ZZGate API Server Startup Script
set -e

cd /srv/zzerp/zzgate/src
source /srv/zzerp/venv/bin/activate
export PYTHONPATH="/srv/zzerp/zzgate/src:$PYTHONPATH"
export PYTHONUNBUFFERED=1

# Run FastAPI server with uvicorn
exec python3 -m uvicorn zzgate.api.app:app --host 0.0.0.0 --port 8765
