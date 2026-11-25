#!/usr/bin/env bash
# 泽众智管双端上映：本机 :8765 + 新 VPS /srv/zzerp/
#
# 默认生产目标：SSH Host「vps-new」（72.60.232.173）。旧机 Host「vps」不再作为生产目标。
#
# 用法：
#   bash scripts/deploy_zzerp_dual.sh
#   NEW_VPS_HOST=vps-new ZZERP_PUSH_DB=0 bash scripts/deploy_zzerp_dual.sh   # 只推代码/静态
#   ZZERP_SYNC_CODE=0 bash scripts/deploy_zzerp_dual.sh                     # 只推静态（+默认库）
#   ZZERP_ALLOW_OLD_VPS=1 ZZERP_VPS_HOST=vps bash scripts/deploy_zzerp_dual.sh  # 显式旧机（不推荐）
#
# 环境变量：
#   NEW_VPS_HOST / ZZERP_VPS_HOST  默认 vps-new
#   ZZERP_VPS_ROOT                 默认 /srv/zzerp
#   ZZERP_DATA_HUB                 本机资料库根（默认读 config.json data_hub，否则 /Users/kk/zzerp/data）
#   ZZERP_SYNC_CODE                默认 1：rsync zezong 包（py + static）
#   ZZERP_PUSH_DB                  默认 1：推库三文件（先 backup → 停服务 → checkpoint → rsync → 启服务）
#   ZZERP_RESTART                  默认：推了代码或库则重启；仅静态且未推库可不重启
#
# 勿把密码 / Token / 会话内容写入仓库；本脚本只 rsync 本机已有本地文件到 VPS。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STATIC_FILES=(
  zezong/static/gjp_web.html
  zezong/static/gjp_web.css
  zezong/static/gjp_web.js
)

# --- 目标主机：新 VPS ---
VPS_HOST="${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-vps-new}}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
SYNC_CODE="${ZZERP_SYNC_CODE:-1}"
PUSH_DB="${ZZERP_PUSH_DB:-1}"
NEED_RESTART=0
DID_SERVICE_CYCLE=0
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=12)
RSYNC_SSH="ssh -o BatchMode=yes -o ConnectTimeout=12"

if [[ "$VPS_HOST" == "vps" || "$VPS_HOST" == "vps-ts" || "$VPS_HOST" == "vps-tailnet" ]]; then
  if [[ "${ZZERP_ALLOW_OLD_VPS:-0}" != "1" ]]; then
    echo "拒绝：Host=${VPS_HOST} 指向旧机（31.220.60.129），公网 erp 在 vps-new。" >&2
    echo "请用默认 vps-new，或 NEW_VPS_HOST=…；确需旧机时设 ZZERP_ALLOW_OLD_VPS=1。" >&2
    exit 1
  fi
  echo "警告：ZZERP_ALLOW_OLD_VPS=1，正在部署到旧机 Host=${VPS_HOST}" >&2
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

echo "==> 校验静态文件"
for f in "${STATIC_FILES[@]}"; do
  test -f "$f" || { echo "missing $f"; exit 1; }
done

echo "==> 检查 SSH ${VPS_HOST}"
if ! ssh "${SSH_OPTS[@]}" "$VPS_HOST" "test -d ${VPS_ROOT}/zezong/static"; then
  echo "VPS: SSH 不可用或缺少 ${VPS_ROOT}/zezong/static（Host=${VPS_HOST}），中止" >&2
  exit 1
fi

echo "==> 同步静态 → ${VPS_HOST}:${VPS_ROOT}"
for f in "${STATIC_FILES[@]}"; do
  scp "${SSH_OPTS[@]}" "$f" "${VPS_HOST}:${VPS_ROOT}/${f}"
done
echo "VPS: 静态已更新"

if [[ "$SYNC_CODE" == "1" ]]; then
  echo "==> 同步必要代码 zezong/（排除缓存）→ ${VPS_HOST}:${VPS_ROOT}/zezong/"
  rsync -az \
    --exclude '__pycache__/' \
    --exclude '*.pyc' \
    --exclude '.DS_Store' \
    --exclude '*.local.json' \
    --exclude '*.db' \
    --exclude '*.db-*' \
    -e "$RSYNC_SSH" \
    "$ROOT/zezong/" \
    "${VPS_HOST}:${VPS_ROOT}/zezong/"
  NEED_RESTART=1
  echo "VPS: 代码已更新"
fi

if [[ "$PUSH_DB" == "1" ]]; then
  DATA_HUB="$(resolve_data_hub)"
  LOCAL_SYS="${DATA_HUB}/_系统"
  REMOTE_SYS="${VPS_ROOT}/data/_系统"

  echo "==> 推库水位文件 → ${VPS_HOST}:${REMOTE_SYS}/"
  for name in zezong_erp.db last_auto_sync.json gjp_web_session.local.json; do
    test -f "${LOCAL_SYS}/${name}" || {
      echo "缺少本机文件: ${LOCAL_SYS}/${name}" >&2
      exit 1
    }
  done

  STAMP="$(date +%Y%m%d_%H%M%S)"
  echo "    1) 远端备份 + 停 zzerp"
  ssh "${SSH_OPTS[@]}" "$VPS_HOST" bash -s -- "$REMOTE_SYS" "$STAMP" <<'REMOTE'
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
REMOTE

  echo "    2) 本机 WAL checkpoint"
  if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 "${LOCAL_SYS}/zezong_erp.db" "PRAGMA wal_checkpoint(TRUNCATE);"
  else
    echo "警告: 无 sqlite3，跳过 checkpoint（仍继续 rsync）" >&2
  fi

  echo "    3) rsync 三文件（db / last_auto_sync / session）"
  rsync -az -e "$RSYNC_SSH" \
    "${LOCAL_SYS}/zezong_erp.db" \
    "${LOCAL_SYS}/last_auto_sync.json" \
    "${LOCAL_SYS}/gjp_web_session.local.json" \
    "${VPS_HOST}:${REMOTE_SYS}/"

  echo "    4) 启 zzerp"
  ssh "${SSH_OPTS[@]}" "$VPS_HOST" "systemctl start zzerp && systemctl is-active zzerp"
  DID_SERVICE_CYCLE=1
  NEED_RESTART=0
  echo "VPS: 库/会话水位已推送并启动服务"
fi

if [[ "$DID_SERVICE_CYCLE" != "1" && ( "$NEED_RESTART" == "1" || "${ZZERP_RESTART:-0}" == "1" ) ]]; then
  echo "==> systemctl restart zzerp"
  ssh "${SSH_OPTS[@]}" "$VPS_HOST" "systemctl restart zzerp && systemctl is-active zzerp"
  NEED_RESTART=1
fi

echo "==> 本机 :8765"
if curl -fsS -o /dev/null --connect-timeout 2 "http://127.0.0.1:8765/" 2>/dev/null; then
  echo "本机: 8765 在跑（静态 no-cache，强刷即可）"
else
  echo "本机: 8765 未检测到（需 python -m zezong.seal_mobile_server）"
fi

echo "==> 完成 Host=${VPS_HOST} sync_code=${SYNC_CODE} push_db=${PUSH_DB} restart_flag=${NEED_RESTART}"
echo "    公网演示 https://erp.zzjt.net ；旧机勿再当生产目标。"
