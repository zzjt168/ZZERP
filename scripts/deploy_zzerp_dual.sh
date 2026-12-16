#!/usr/bin/env bash
# 泽众智管双端上映：本机 :8765 + 国内主站（腾讯云广州 vps-cn）+ 海外备选（vps-new）/srv/zzerp/
#
# 目标由 scripts/lib_zzerp_target.sh 解析：默认 ZZERP_TARGET=auto（国内可登录 → 推国内再推海外；
# 国内暂不可登录 → 只推 vps-new 并提示）。旧机 Host「vps」不再作为生产目标。
#   ZZERP_TARGET=cn|overseas|both  NEW_CN_HOST=vps-cn  NEW_OVERSEAS_HOST=vps-new  ZZERP_SKIP_OVERSEAS=1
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
#   ZZERP_SYNC_WEB                 默认 1：新版网页端（web/dist → ${ZZERP_VPS_ROOT}/web/dist/，由 :8765 在 /web/ 下只读托管）
#                                  有 node 则先 bash scripts/build_web.sh 构建；没有 node 就跳过构建并提示，
#                                  已有 web/dist 且基路径正确则照推；0 = 完全不碰 web/
#   ZZERP_VPS_FALLBACK             默认 1：直连 vps-new 传输失败/超时 → 自动改用 SSH 别名 vps-new-via-vps（ProxyJump vps）重试；
#                                  别名不存在则跳过并写日志；0 = 关闭（见 scripts/lib_vps_fallback.sh）
#
# 勿把密码 / Token / 会话内容写入仓库；本脚本只 rsync 本机已有本地文件到 VPS。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STATIC_FILES=(
  zezong/static/gjp_web.html
  zezong/static/gjp_web.css
  zezong/static/gjp_web.js
  zezong/static/tokens.css
  zezong/static/erp_table.css
  zezong/static/erp_table.js
)

# shellcheck source=lib_zzerp_target.sh
source "$ROOT/scripts/lib_zzerp_target.sh"

# 多目标：逐台自调用（每台一个独立子进程，库推送/回退逻辑互不影响）；国内（主）失败即中止，海外（备）失败最后报非 0
if [[ -z "${ZZERP_DEPLOY_INNER:-}" ]]; then
  TARGETS="$(zz_resolve_targets)" || exit 1
  read -r -a TARGET_ARR <<<"$TARGETS"
  if [[ "${#TARGET_ARR[@]}" -gt 1 || "${TARGET_ARR[0]}" != "${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-}}" ]]; then
    echo "==> 部署目标：${TARGETS}"
    rc=0
    for h in "${TARGET_ARR[@]}"; do
      echo "==================== 目标 ${h} ===================="
      if ! ZZERP_DEPLOY_INNER=1 NEW_VPS_HOST="$h" bash "$0" "$@"; then
        echo "目标 ${h} 部署失败" >&2
        [[ "$h" == "${TARGET_ARR[0]}" && "${#TARGET_ARR[@]}" -gt 1 ]] && { echo "主站失败，不再继续备选" >&2; exit 1; }
        rc=1
      fi
    done
    exit "$rc"
  fi
fi

# --- 目标主机（单机）---
VPS_HOST="${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-vps-new}}"
VPS_ROOT="${ZZERP_VPS_ROOT:-/srv/zzerp}"
SYNC_CODE="${ZZERP_SYNC_CODE:-1}"
SYNC_WEB="${ZZERP_SYNC_WEB:-1}"
PUSH_DB="${ZZERP_PUSH_DB:-1}"
NEED_RESTART=0
DID_SERVICE_CYCLE=0
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=12 -o ServerAliveInterval=8 -o ServerAliveCountMax=3)
RSYNC_SSH="ssh -o BatchMode=yes -o ConnectTimeout=12 -o ServerAliveInterval=8 -o ServerAliveCountMax=3"
# shellcheck source=lib_vps_fallback.sh
source "$ROOT/scripts/lib_vps_fallback.sh"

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

# 以下函数在调用时才读 $VPS_HOST，配合 with_fallback 可在直连失败后切到跳板别名重试
vps_check_ssh() { ssh "${SSH_OPTS[@]}" "$VPS_HOST" "test -d ${VPS_ROOT}/zezong/static"; }
vps_push_static() {
  local f
  for f in "${STATIC_FILES[@]}"; do
    scp "${SSH_OPTS[@]}" "$f" "${VPS_HOST}:${VPS_ROOT}/${f}" || return 1
  done
}
vps_push_code() {
  rsync -az --partial --timeout=300 --progress \
    --exclude '__pycache__/' \
    --exclude '*.pyc' \
    --exclude '.DS_Store' \
    --exclude '*.local.json' \
    --exclude '*.db' \
    --exclude '*.db-*' \
    -e "$RSYNC_SSH" \
    "$ROOT/zezong/" \
    "${VPS_HOST}:${VPS_ROOT}/zezong/"
}
vps_push_web() {
  ssh "${SSH_OPTS[@]}" "$VPS_HOST" "mkdir -p ${VPS_ROOT}/web/dist" \
    && rsync -az --partial --timeout=60 --delete -e "$RSYNC_SSH" "$ROOT/web/dist/" "${VPS_HOST}:${VPS_ROOT}/web/dist/"
}
vps_restart() {
  local sc="systemctl"
  [[ "$(ssh -G "$VPS_HOST" 2>/dev/null | awk '$1=="user"{print $2; exit}')" == "root" ]] || sc="sudo -n systemctl"
  ssh "${SSH_OPTS[@]}" "$VPS_HOST" "$sc restart zzerp && $sc is-active zzerp"
}

echo "==> 检查 SSH ${VPS_HOST}"
if ! with_fallback vps_check_ssh; then
  echo "VPS: SSH 不可用或缺少 ${VPS_ROOT}/zezong/static（Host=${VPS_HOST}），中止" >&2
  exit 1
fi

echo "==> 同步静态 → ${VPS_HOST}:${VPS_ROOT}"
with_fallback vps_push_static
echo "VPS: 静态已更新"

if [[ "$SYNC_CODE" == "1" ]]; then
  echo "==> 同步必要代码 zezong/（排除缓存）→ ${VPS_HOST}:${VPS_ROOT}/zezong/"
  with_fallback vps_push_code
  NEED_RESTART=1
  echo "VPS: 代码已更新"
fi

# --- 新版网页端 web/dist（可选；任何一步不满足都只提示、不让部署失败）---
if [[ "$SYNC_WEB" == "1" ]]; then
  echo "==> 新版网页端 web/dist"
  if command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
    if ! bash "$ROOT/scripts/build_web.sh"; then
      echo "提示：新版网页端构建失败，跳过 web/ 同步（旧版与后端部署不受影响）" >&2
      SYNC_WEB=0
    fi
  else
    echo "提示：本机没有 node，跳过构建（若已有 web/dist 则照常同步）"
  fi
  if [[ "$SYNC_WEB" == "1" ]]; then
    if [[ -f "$ROOT/web/dist/index.html" ]] && grep -q 'src="/web/assets/' "$ROOT/web/dist/index.html"; then
      # dist 是纯构建产物，--delete 只清理这个目录里的旧 hash 文件；失败只提示，不拖垮整次部署
      if with_fallback vps_push_web; then
        echo "VPS: 新版网页端已更新 → https://erp.zzjt.net/web/（静态，无需重启）"
      else
        echo "提示：新版网页端同步失败（旧版与后端部署不受影响），可稍后单独重试" >&2
      fi
    else
      echo "提示：没有可用的 web/dist（不存在，或不是 /web/ 基路径构建），跳过新版网页端同步。先跑 bash scripts/build_web.sh"
    fi
  fi
fi

if [[ "$PUSH_DB" == "1" ]]; then
  # 委托 push_zzerp_db_vps.sh：内置 trap，失败也会 systemctl start zzerp，避免 502
  echo "==> 推库水位文件（trap 保启服）→ ${VPS_HOST}"
  NEW_VPS_HOST="$VPS_HOST" \
  ZZERP_VPS_ROOT="$VPS_ROOT" \
  ZZERP_DATA_HUB="$(resolve_data_hub)" \
    bash "$ROOT/scripts/push_zzerp_db_vps.sh"
  DID_SERVICE_CYCLE=1
  NEED_RESTART=0
  echo "VPS: 库/会话水位已推送并启动服务"
fi

if [[ "$DID_SERVICE_CYCLE" != "1" && ( "$NEED_RESTART" == "1" || "${ZZERP_RESTART:-0}" == "1" ) ]]; then
  echo "==> systemctl restart zzerp"
  with_fallback vps_restart
  NEED_RESTART=1
fi

echo "==> 本机 :8765"
if curl -fsS -o /dev/null --connect-timeout 2 "http://127.0.0.1:8765/" 2>/dev/null; then
  echo "本机: 8765 在跑（静态 no-cache，强刷即可）"
else
  echo "本机: 8765 未检测到（需 python -m zezong.seal_mobile_server）"
fi

echo "==> 完成 Host=${VPS_HOST} sync_code=${SYNC_CODE} sync_web=${SYNC_WEB} push_db=${PUSH_DB} restart_flag=${NEED_RESTART}"
echo "    公网演示 https://erp.zzjt.net ；旧机勿再当生产目标。"
echo "    提示：登录库（zezong_login.local.json）不随本脚本推送；故障切换（DNS 切到海外备选）前先跑 bash scripts/sync_login_cn_to_overseas.sh（见 docs/OPS_LOGIN_SYNC.md）。"
