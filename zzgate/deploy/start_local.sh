#!/usr/bin/env bash
# ZZGate 本机一键起服 + 依赖探测 + health 巡检（必做包 C / ZZ-21）
# 用法：bash deploy/start_local.sh
# 无真实密钥；演示主密钥仅本地临时环境变量。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

API_HOST="${ZZ_API_HOST:-127.0.0.1}"
API_PORT="${ZZ_API_PORT:-8000}"
HEALTH_URL="http://${API_HOST}:${API_PORT}/api/v1/health"
PID_FILE="${ROOT}/.zzgate_api.pid"
LOG_FILE="${ROOT}/.zzgate_api.log"

echo "==> ZZGate local start (root=${ROOT})"

have_cmd() { command -v "$1" >/dev/null 2>&1; }

probe() {
  local name="$1"
  local ok="$2"
  local detail="$3"
  if [[ "$ok" == "ok" ]]; then
    echo "  [ok] ${name}: ${detail}"
  else
    echo "  [degraded] ${name}: ${detail}"
  fi
}

# --- 依赖探测 ---
echo "==> Dependency probe"
PYTHON_BIN=""
if have_cmd python3; then
  PYTHON_BIN="python3"
elif have_cmd python; then
  PYTHON_BIN="python"
fi
if [[ -n "$PYTHON_BIN" ]]; then
  probe python ok "$($PYTHON_BIN --version 2>&1)"
else
  probe python degraded "python3 not found"
  exit 1
fi

DOCKER_OK=0
if have_cmd docker && docker info >/dev/null 2>&1; then
  probe docker ok "available"
  DOCKER_OK=1
else
  probe docker degraded "docker unavailable — skip compose Postgres"
fi

# --- 可选起 Postgres ---
if [[ "$DOCKER_OK" -eq 1 ]]; then
  echo "==> docker compose up -d (Postgres)"
  (cd deploy && docker compose up -d)
  export ZZ_DB_URL="${ZZ_DB_URL:-postgresql+psycopg://zzgate:zzgate_dev_only@127.0.0.1:5432/zzgate}"
  # 等待 ready
  for i in $(seq 1 30); do
    if (cd deploy && docker compose exec -T postgres pg_isready -U zzgate -d zzgate) >/dev/null 2>&1; then
      probe postgres ok "pg_isready"
      break
    fi
    sleep 1
  done
  if [[ -d db ]] && have_cmd alembic || $PYTHON_BIN -m alembic --help >/dev/null 2>&1; then
    echo "==> alembic upgrade head"
    (cd db && $PYTHON_BIN -m alembic upgrade head) || echo "  [warn] alembic upgrade skipped/failed"
  fi
else
  export ZZ_DB_URL="${ZZ_DB_URL:-}"
  probe postgres degraded "no docker — API will report database degraded"
fi

# 演示主密钥（非生产）
export ZZ_MASTER_KEY="${ZZ_MASTER_KEY:-zzgate-local-dev-master-key-not-real}"
export ZZ_ENV="${ZZ_ENV:-dev}"
if [[ -z "${ZZ_VERSION:-}" ]] && have_cmd git; then
  export ZZ_VERSION="$(git -C "$ROOT/.." rev-parse --short HEAD 2>/dev/null || true)"
fi

# --- 安装（可编辑） ---
if [[ ! -d .venv ]]; then
  echo "==> creating .venv"
  $PYTHON_BIN -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt
pip install -q -e ".[dev]"

# --- 停旧进程 ---
if [[ -f "$PID_FILE" ]]; then
  old_pid="$(cat "$PID_FILE" || true)"
  if [[ -n "${old_pid}" ]] && kill -0 "$old_pid" 2>/dev/null; then
    echo "==> stopping previous API pid=${old_pid}"
    kill "$old_pid" 2>/dev/null || true
    sleep 1
  fi
  rm -f "$PID_FILE"
fi

# --- 起 API ---
echo "==> starting uvicorn on ${API_HOST}:${API_PORT}"
nohup .venv/bin/uvicorn zzgate.api.app:create_app --factory \
  --host "$API_HOST" --port "$API_PORT" \
  >"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"
API_PID="$(cat "$PID_FILE")"
echo "  pid=${API_PID} log=${LOG_FILE}"

# --- curl health ---
echo "==> waiting for health"
ok=0
for i in $(seq 1 40); do
  if have_cmd curl; then
    if body="$(curl -fsS "$HEALTH_URL" 2>/dev/null)"; then
      echo "$body" | $PYTHON_BIN -m json.tool || echo "$body"
      ok=1
      break
    fi
  else
    if $PYTHON_BIN - <<PY
import urllib.request
urllib.request.urlopen("${HEALTH_URL}", timeout=1).read()
PY
    then
      $PYTHON_BIN - <<PY
import json, urllib.request
print(json.dumps(json.loads(urllib.request.urlopen("${HEALTH_URL}", timeout=2).read()), indent=2, ensure_ascii=False))
PY
      ok=1
      break
    fi
  fi
  sleep 0.25
done

if [[ "$ok" -ne 1 ]]; then
  echo "ERROR: health check failed; see ${LOG_FILE}" >&2
  tail -n 50 "$LOG_FILE" >&2 || true
  exit 1
fi

echo "==> optional: data-health demo"
if have_cmd curl; then
  curl -fsS "http://${API_HOST}:${API_PORT}/api/v1/data-health" | $PYTHON_BIN -m json.tool | head -n 40 || true
fi

echo "==> done. API listening at ${HEALTH_URL}"
echo "    stop: kill \$(cat ${PID_FILE})"
