#!/usr/bin/env bash
# 把本机泽众库三件套安全推到 vps-new（生产 72.60.232.173）。
#
# 三件套：zezong_erp.db / last_auto_sync.json / gjp_web_session.local.json
#
# 新顺序（停机只发生在最后几秒，传不过去就根本不停服务）：
#   0) 本机 WAL checkpoint → 打包 tar.gz，算大小 + sha256
#   1) 上传到 VPS /tmp（rsync --partial，带重试）→ 远端校验大小/sha256；传不过去 → 记日志、退出 2，服务全程没动
#   2) 远端预解压到 _系统/.incoming-<stamp>/（服务仍在跑）→ 校验三文件 + PRAGMA integrity_check
#   3) 才 stop → 旧文件 mv 到 backups/*.pre-push-<stamp> → 新文件 mv 就位（同盘，瞬时）→ start → 等 /api/health
#      任一步失败 → 回滚旧文件并 start；本机 EXIT trap 兜底（只在已进入第 3 步时才 start）
#
# 用法：
#   bash scripts/push_zzerp_db_vps.sh
#   ZZERP_PUSH_DRY_RUN=1 bash scripts/push_zzerp_db_vps.sh     # 只跑 0–2（上传+预校验），不 stop、不替换；可在白天安全演练
#   NEW_VPS_HOST=vps-new ZZERP_DATA_HUB=/Users/kk/zzerp/data bash scripts/push_zzerp_db_vps.sh
#
# 环境变量：
#   NEW_VPS_HOST / ZZERP_VPS_HOST  默认 vps-new（ZZERP_TARGET=cn 时默认 NEW_CN_HOST=vps-cn）
#   ZZERP_VPS_ROOT                 默认 /srv/zzerp
#   ZZERP_DATA_HUB                 本机资料库根（默认读 config.json data_hub，否则 /Users/kk/zzerp/data）
#   ZZERP_PUSH_DRY_RUN             1 = 只传输 + 预校验
#   ZZERP_PUSH_LOG                 日志文件（默认 /tmp/zzerp_push_db.log）
#   ZZERP_HEALTH_URL / ZZERP_HEALTH_TRIES  start 后健康检查（默认 /api/health，最多 30 秒）
#   ZZERP_PUSH_UPLOAD_TRIES        上传重试次数（默认 8）
#   ZZERP_PUSH_FALLBACK_AFTER      直连上传连续失败几次后改走跳板别名（默认 2；见 lib_vps_fallback.sh）
#   ZZERP_VPS_FALLBACK=0           关闭跳板回退；ZZERP_VPS_FALLBACK_HOST 默认 vps-new-via-vps（ProxyJump vps，别名不存在则跳过并写日志）
#   ZZERP_PUSH_FAIL_PUT_PRIMARY    1 = 测试：仅直连主机时 rput 失败，回退别名后成功
#   ZZERP_PUSH_LOCAL_TEST          1 = 测试模式：不走 ssh，在本机 bash 里执行“远端”脚本，上传用 cp（scripts/test_push_zzerp_db_vps.sh 用）
#
# 退出码：0 成功 | 2 上传/校验失败（服务未停） | 5 预校验失败（服务未停） | 4 替换失败已回滚 | 其它 = 本机前置错误
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

_zz_default_host="vps-new"
[[ "${ZZERP_TARGET:-}" == "cn" ]] && _zz_default_host="${NEW_CN_HOST:-vps-cn}"
VPS_HOST="${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-$_zz_default_host}}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
REMOTE_SYS="${ZZERP_REMOTE_SYS:-${VPS_ROOT}/data/_系统}"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=25 -o ServerAliveInterval=8 -o ServerAliveCountMax=4)
STAMP="$(date +%Y%m%d_%H%M%S)"
PACK="/tmp/zzerp_db_three_${STAMP}.tgz"
REMOTE_TGZ="${ZZERP_REMOTE_TGZ:-/tmp/zzerp_incoming_${STAMP}.tgz}"
DRY_RUN="${ZZERP_PUSH_DRY_RUN:-0}"
LOCAL_TEST="${ZZERP_PUSH_LOCAL_TEST:-0}"
LOG="${ZZERP_PUSH_LOG:-/tmp/zzerp_push_db.log}"
UPLOAD_TRIES="${ZZERP_PUSH_UPLOAD_TRIES:-8}"
STOP_ATTEMPTED=0
SWAP_OK=0
FILES=(zezong_erp.db last_auto_sync.json gjp_web_session.local.json)

if [[ "$VPS_HOST" == "vps" || "$VPS_HOST" == "vps-ts" || "$VPS_HOST" == "vps-tailnet" ]]; then
  if [[ "${ZZERP_ALLOW_OLD_VPS:-0}" != "1" ]]; then
    echo "拒绝：Host=${VPS_HOST} 指向旧机，公网 erp 在 vps-new。" >&2
    exit 1
  fi
fi

# shellcheck source=lib_vps_fallback.sh
source "$ROOT/scripts/lib_vps_fallback.sh"
FALLBACK_AFTER="${ZZERP_PUSH_FALLBACK_AFTER:-2}"

log() { printf '[%s] %s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$*" | tee -a "$LOG" >&2; }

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

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# 远端非 root（如国内机 ubuntu）：只给 systemctl 套 sudo，文件仍归服务用户所有
remote_is_non_root() {
  [[ "${ZZERP_REMOTE_SUDO:-auto}" == "1" ]] && return 0
  [[ "${ZZERP_REMOTE_SUDO:-auto}" == "0" ]] && return 1
  local u
  u="$(ssh -G "$VPS_HOST" 2>/dev/null | awk '$1=="user"{print $2; exit}')"
  [[ -n "$u" && "$u" != "root" ]]
}

# 在“远端”执行脚本：stdin = 脚本文本，参数经 printf %q 转义
rsh() {
  local script="$1"; shift
  if [[ "$LOCAL_TEST" == "1" ]]; then
    printf '%s\n' "$script" | bash -s -- "$@"
    return
  fi
  if remote_is_non_root; then
    script="systemctl() { sudo -n /usr/bin/systemctl \"\$@\"; }"$'\n'"$script"
  fi
  local cmd="bash -s --" a
  for a in "$@"; do cmd+=" $(printf '%q' "$a")"; done
  printf '%s\n' "$script" | ssh "${SSH_OPTS[@]}" "$VPS_HOST" "$cmd"
}

rsh_retry() {
  local tries="$1" script="$2"; shift 2
  local n=0
  while true; do
    n=$((n + 1))
    if rsh "$script" "$@"; then
      return 0
    fi
    echo "rsh_retry fail n=${n}" >&2
    vps_try_fallback || true
    [[ $n -ge $tries ]] && return 1
    sleep $(( (n < 6 ? n : 6) * 3 ))
  done
}

rput() {
  if [[ "$LOCAL_TEST" == "1" ]]; then
    [[ "${ZZERP_PUSH_FAIL_PUT:-0}" == "1" ]] && return 1
    [[ "${ZZERP_PUSH_FAIL_PUT_PRIMARY:-0}" == "1" && "$VPS_HOST" == "$VPS_HOST_PRIMARY" ]] && return 1
    cp "$1" "$2"
    return
  fi
  rsync -t --partial --timeout=40 -e "ssh ${SSH_OPTS[*]}" "$1" "${VPS_HOST}:$2"
}

ensure_start() {
  [[ "$STOP_ATTEMPTED" == "1" && "$SWAP_OK" != "1" ]] || return 0
  log "TRAP: 已进入停机步骤但未确认成功，兜底 start zzerp"
  if rsh_retry 12 'systemctl start zzerp; systemctl is-active zzerp'; then
    log "TRAP: zzerp active"
  else
    log "TRAP: start zzerp FAILED — 请人工 ssh ${VPS_HOST} systemctl start zzerp"
  fi
}
on_exit() {
  local rc=$?
  rm -f "$PACK" 2>/dev/null || true
  ensure_start
  return "$rc"
}
trap 'on_exit' EXIT

DATA_HUB="$(resolve_data_hub)"
LOCAL_SYS="${DATA_HUB}/_系统"

log "==> 推库三件套 → ${VPS_HOST}:${REMOTE_SYS}/ (hub=${DATA_HUB} stamp=${STAMP} dry_run=${DRY_RUN})"
for name in "${FILES[@]}"; do
  test -f "${LOCAL_SYS}/${name}" || {
    log "缺少本机文件: ${LOCAL_SYS}/${name}"
    exit 1
  }
done

log "    0) 本机 WAL checkpoint + 打包 tar.gz"
if command -v sqlite3 >/dev/null 2>&1; then
  sqlite3 "${LOCAL_SYS}/zezong_erp.db" "PRAGMA wal_checkpoint(TRUNCATE);" || true
fi
# 禁 macOS xattr，避免 Linux tar 报 LIBARCHIVE 警告
COPYFILE_DISABLE=1 tar -C "${LOCAL_SYS}" -czf "$PACK" "${FILES[@]}"
LOCAL_SIZE="$(wc -c < "$PACK" | tr -d ' ')"
LOCAL_SHA="$(sha256_of "$PACK")"
log "    pack=${PACK} size=${LOCAL_SIZE} sha256=${LOCAL_SHA}"

read -r -d '' REMOTE_CHECK <<'REMOTE' || true
f="$1"
[[ -f "$f" ]] || { echo "MISSING"; exit 0; }
size=$(wc -c < "$f" | tr -d ' ')
if command -v sha256sum >/dev/null 2>&1; then sum=$(sha256sum "$f" | cut -d' ' -f1); else sum=$(shasum -a 256 "$f" | cut -d' ' -f1); fi
echo "$size $sum"
REMOTE

log "    1) 上传到 ${REMOTE_TGZ}（服务不受影响；失败不停服务）"
UPLOAD_OK=0
for ((i = 1; i <= UPLOAD_TRIES; i++)); do
  if rput "$PACK" "$REMOTE_TGZ"; then
    got="$(rsh "$REMOTE_CHECK" "$REMOTE_TGZ" 2>/dev/null | tail -n1 || true)"
    if [[ "$got" == "${LOCAL_SIZE} ${LOCAL_SHA}" ]]; then
      UPLOAD_OK=1
      log "    UPLOAD_OK attempt=${i} (size+sha256 校验一致)"
      break
    fi
    log "    校验不一致 attempt=${i} remote='${got}'，删除远端半成品后重试"
    rsh 'rm -f "$1"' "$REMOTE_TGZ" >/dev/null 2>&1 || true
  else
    log "    上传失败 attempt=${i}/${UPLOAD_TRIES} via=${VPS_HOST}"
  fi
  if [[ $i -ge $FALLBACK_AFTER ]]; then vps_try_fallback || true; fi
  [[ $i -lt $UPLOAD_TRIES ]] && sleep $(( (i < 6 ? i : 6) * 4 ))
done
if [[ "$UPLOAD_OK" != "1" ]]; then
  log "TRANSFER_FAILED：上传/校验 ${UPLOAD_TRIES} 次均失败。zzerp 全程未停止、线上未受影响，本次推库放弃（稍后重跑 bash scripts/push_zzerp_db_vps.sh）"
  exit 2
fi

read -r -d '' REMOTE_STAGE <<'REMOTE' || true
set -euo pipefail
REMOTE_SYS="$1"; STAMP="$2"; TGZ="$3"; VPS_ROOT="$4"
STAGE="${REMOTE_SYS}/.incoming-${STAMP}"
find /tmp -maxdepth 1 -name 'zzerp_incoming_*.tgz' -mmin +1440 -delete 2>/dev/null || true
find "$REMOTE_SYS" -maxdepth 1 -name '.incoming-*' -mmin +1440 -exec rm -rf {} + 2>/dev/null || true
rm -rf "$STAGE"; mkdir -p "$STAGE"
tar -C "$STAGE" -xzf "$TGZ"
for n in zezong_erp.db last_auto_sync.json gjp_web_session.local.json; do
  [[ -s "$STAGE/$n" ]] || { echo "STAGE_FAIL missing/empty $n"; rm -rf "$STAGE"; exit 3; }
done
res=""
if command -v sqlite3 >/dev/null 2>&1; then
  res="$(sqlite3 "$STAGE/zezong_erp.db" 'PRAGMA integrity_check;' 2>&1 || true)"
else
  py="${VPS_ROOT}/venv/bin/python"; [[ -x "$py" ]] || py=python3
  res="$("$py" -c "import sqlite3,sys;print(sqlite3.connect(sys.argv[1]).execute('PRAGMA integrity_check').fetchone()[0])" "$STAGE/zezong_erp.db" 2>&1 || true)"
fi
if [[ "$res" != "ok" ]]; then
  echo "STAGE_FAIL integrity_check=${res}"; rm -rf "$STAGE"; exit 3
fi
echo "STAGE_OK ${STAGE} integrity_check=ok"
REMOTE

log "    2) 远端预解压 + integrity_check（服务仍在线）"
if ! rsh_retry 4 "$REMOTE_STAGE" "$REMOTE_SYS" "$STAMP" "$REMOTE_TGZ" "$VPS_ROOT"; then
  log "STAGE_FAILED：预校验失败。zzerp 未停止、线上未受影响，本次推库放弃"
  rsh 'rm -f "$1"' "$REMOTE_TGZ" >/dev/null 2>&1 || true
  exit 5
fi

if [[ "$DRY_RUN" == "1" ]]; then
  log "DRY_RUN：上传 + 预校验通过，未 stop、未替换。清理远端临时文件"
  rsh 'rm -rf "$1" "$2"' "$REMOTE_TGZ" "${REMOTE_SYS}/.incoming-${STAMP}" >/dev/null 2>&1 || true
  exit 0
fi

read -r -d '' REMOTE_SWAP <<'REMOTE' || true
set -uo pipefail
trap '' HUP
REMOTE_SYS="$1"; STAMP="$2"; TGZ="$3"; HEALTH_URL="${4:-http://127.0.0.1:8765/api/health}"; HEALTH_TRIES="${5:-30}"
STAGE="${REMOTE_SYS}/.incoming-${STAMP}"
BK="${REMOTE_SYS}/backups"
MARK="${REMOTE_SYS}/.swap-done-${STAMP}"
FILES=(zezong_erp.db last_auto_sync.json gjp_web_session.local.json)
SIDE=(zezong_erp.db-wal zezong_erp.db-shm)
if [[ -f "$MARK" ]]; then echo "SWAP_OK_ALREADY"; exit 0; fi
[[ -d "$STAGE" ]] || { echo "SWAP_ABORT no stage dir (服务未动)"; exit 6; }
mkdir -p "$BK"
placed=(); backed=()
rollback() {
  echo "ROLLBACK: 恢复旧文件并启动"
  systemctl stop zzerp 2>/dev/null || true
  for n in "${placed[@]:-}"; do [[ -n "$n" ]] && rm -f "${REMOTE_SYS}/${n}"; done
  for n in "${backed[@]:-}"; do [[ -n "$n" ]] && mv -f "${BK}/${n}.pre-push-${STAMP}" "${REMOTE_SYS}/${n}"; done
  systemctl start zzerp
  systemctl is-active zzerp
}
t0=$(date +%s)
systemctl stop zzerp || { echo "systemctl stop failed"; systemctl start zzerp; exit 4; }
for n in "${FILES[@]}" "${SIDE[@]}"; do
  if [[ -e "${REMOTE_SYS}/${n}" ]]; then
    mv -f "${REMOTE_SYS}/${n}" "${BK}/${n}.pre-push-${STAMP}" && backed+=("$n") || { rollback; exit 4; }
  fi
done
for n in "${FILES[@]}"; do
  mv -f "${STAGE}/${n}" "${REMOTE_SYS}/${n}" && placed+=("$n") || { rollback; exit 4; }
done
systemctl start zzerp || { rollback; exit 4; }
ok=0
for _ in $(seq 1 "$HEALTH_TRIES"); do
  if curl -fsS -m 3 -o /dev/null "$HEALTH_URL" 2>/dev/null; then ok=1; break; fi
  sleep 1
done
[[ "$ok" == "1" ]] || { echo "health check failed after start"; rollback; exit 4; }
t1=$(date +%s)
: > "$MARK"
rm -rf "$STAGE" "$TGZ"
find "$REMOTE_SYS" -maxdepth 1 -name '.swap-done-*' -mmin +1440 -delete 2>/dev/null || true
echo "SWAP_OK downtime_sec=$((t1 - t0)) active=$(systemctl is-active zzerp)"
REMOTE

log "    3) stop → 备份旧库(mv) → 就位新库(mv) → start → 等 health（停机目标秒级）"
STOP_ATTEMPTED=1
if out="$(rsh_retry 6 "$REMOTE_SWAP" "$REMOTE_SYS" "$STAMP" "$REMOTE_TGZ" "${ZZERP_HEALTH_URL:-http://127.0.0.1:8765/api/health}" "${ZZERP_HEALTH_TRIES:-30}" 2>&1)"; then
  SWAP_OK=1
  printf '%s\n' "$out" | tee -a "$LOG" >&2
else
  printf '%s\n' "$out" | tee -a "$LOG" >&2
  log "SWAP_FAILED：替换失败，远端已回滚并启动（或由本机 trap 兜底 start）。旧文件在 ${REMOTE_SYS}/backups/*.pre-push-${STAMP}"
  exit 4
fi

log "==> 完成 Host=${VPS_HOST} stamp=${STAMP}"
echo "    公网 https://erp.zzjt.net"
