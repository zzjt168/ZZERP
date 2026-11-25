#!/usr/bin/env bash
# 把本机泽众库三件套安全推到 vps-new（生产 72.60.232.173）。
#
# 三件套：zezong_erp.db / last_auto_sync.json / gjp_web_session.local.json
# 流程：远端备份 → 停 zzerp → WAL checkpoint → tar.gz scp → 解压 → 启 zzerp
# 硬规则：任何失败路径都用 trap 保证 systemctl start zzerp，避免公网 502。
# 传输用 tar.gz（~5MB）而非整库 rsync，降低 SSH 抖动导致中断的概率。
#
# 用法：
#   bash scripts/push_zzerp_db_vps.sh
#   NEW_VPS_HOST=vps-new ZZERP_DATA_HUB=/Users/kk/zzerp/data bash scripts/push_zzerp_db_vps.sh
#
# 环境变量：
#   NEW_VPS_HOST / ZZERP_VPS_HOST  默认 vps-new
#   ZZERP_VPS_ROOT                 默认 /srv/zzerp
#   ZZERP_DATA_HUB                 本机资料库根（默认读 config.json data_hub，否则 /Users/kk/zzerp/data）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VPS_HOST="${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-vps-new}}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
REMOTE_SYS="${VPS_ROOT}/data/_系统"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=25 -o ServerAliveInterval=8 -o ServerAliveCountMax=4)
STAMP="$(date +%Y%m%d_%H%M%S)"
STARTED=0
PACK="/tmp/zzerp_db_three_${STAMP}.tgz"

if [[ "$VPS_HOST" == "vps" || "$VPS_HOST" == "vps-ts" || "$VPS_HOST" == "vps-tailnet" ]]; then
  if [[ "${ZZERP_ALLOW_OLD_VPS:-0}" != "1" ]]; then
    echo "拒绝：Host=${VPS_HOST} 指向旧机，公网 erp 在 vps-new。" >&2
    exit 1
  fi
fi

resolve_data_hub() {
  if [[ -n "${ZZERP_DATA_HUB:-}" ]]; then
    printf '%s' "$ZZERP_DATA_HUB"
    return
  fi
  if [[ -f "$ROOT/config.json" ]] && command -v python3 >/dev/null 2>&1; then
    local hub
    hub="$(python3 -c "
import json,sys
try:
  d=json.load(open(sys.argv[1],encoding='utf-8'))
  print(d.get('data_hub') or '')
except Exception:
  print('')
" "$ROOT/config.json" 2>/dev/null || true)"
    if [[ -n "$hub" ]]; then
      printf '%s' "$hub"
      return
    fi
  fi
  printf '%s' "/Users/kk/zzerp/data"
}

ssh_retry() {
  local n=0
  while true; do
    n=$((n + 1))
    if ssh "${SSH_OPTS[@]}" "$VPS_HOST" "$@"; then
      return 0
    fi
    echo "ssh_retry fail n=${n}" >&2
    sleep $(( (n < 8 ? n : 8) * 3 ))
    if [[ $n -ge 12 ]]; then
      return 1
    fi
  done
}

ensure_start() {
  local rc="${1:-1}"
  if [[ "$STARTED" == "1" ]]; then
    return 0
  fi
  echo "==> TRAP ensure start zzerp (rc=${rc})" >&2
  if ssh_retry "systemctl start zzerp; systemctl is-active zzerp"; then
    STARTED=1
    echo "TRAP: zzerp active" >&2
  else
    echo "TRAP: start zzerp FAILED — 请人工 ssh ${VPS_HOST} systemctl start zzerp" >&2
  fi
}
cleanup_pack() { rm -f "$PACK" 2>/dev/null || true; }
on_exit() {
  local rc=$?
  cleanup_pack
  ensure_start "$rc"
  return "$rc"
}
trap 'on_exit' EXIT

DATA_HUB="$(resolve_data_hub)"
LOCAL_SYS="${DATA_HUB}/_系统"

echo "==> 推库三件套 → ${VPS_HOST}:${REMOTE_SYS}/ (hub=${DATA_HUB})"
for name in zezong_erp.db last_auto_sync.json gjp_web_session.local.json; do
  test -f "${LOCAL_SYS}/${name}" || {
    echo "缺少本机文件: ${LOCAL_SYS}/${name}" >&2
    exit 1
  }
done

echo "    0) 本机 WAL checkpoint + 打包 tar.gz"
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "${LOCAL_SYS}/zezong_erp.db" "PRAGMA wal_checkpoint(TRUNCATE);" || true
fi
# 禁 macOS xattr，避免 Linux tar 报 LIBARCHIVE 警告
COPYFILE_DISABLE=1 tar -C "${LOCAL_SYS}" -czf "$PACK" \
  zezong_erp.db last_auto_sync.json gjp_web_session.local.json
ls -la "$PACK"

echo "    1) 远端备份 + 停 zzerp"
ssh_retry bash -s -- "$REMOTE_SYS" "$STAMP" <<'REMOTE'
set -euo pipefail
REMOTE_SYS="$1"
STAMP="$2"
mkdir -p "${REMOTE_SYS}/backups"
systemctl stop zzerp
for name in zezong_erp.db last_auto_sync.json gjp_web_session.local.json; do
  if [[ -f "${REMOTE_SYS}/${name}" ]]; then
    cp -a "${REMOTE_SYS}/${name}" "${REMOTE_SYS}/backups/${name}.pre-push-${STAMP}"
  fi
done
echo stopped_ok
REMOTE

echo "    2) scp tar.gz"
SCP_OK=0
for i in 1 2 3 4 5 6; do
  if scp "${SSH_OPTS[@]}" "$PACK" "${VPS_HOST}:/tmp/zzerp_db_three.tgz"; then
    SCP_OK=1
    echo "SCP_OK attempt=${i}"
    break
  fi
  echo "scp fail attempt=${i}" >&2
  sleep $((i * 4))
done
[[ "$SCP_OK" == "1" ]] || {
  echo "SCP_FAILED" >&2
  exit 1
}

echo "    3) 解压 + 启 zzerp"
ssh_retry bash -s -- "$REMOTE_SYS" <<'REMOTE'
set -euo pipefail
REMOTE_SYS="$1"
tar -C "$REMOTE_SYS" -xzf /tmp/zzerp_db_three.tgz
rm -f /tmp/zzerp_db_three.tgz
ls -la "${REMOTE_SYS}/zezong_erp.db" "${REMOTE_SYS}/last_auto_sync.json"
systemctl start zzerp
systemctl is-active zzerp
REMOTE
STARTED=1
cleanup_pack
trap - EXIT

echo "==> 完成 Host=${VPS_HOST} stamp=${STAMP}"
echo "    公网 https://erp.zzjt.net"
