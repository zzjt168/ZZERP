#!/usr/bin/env bash
# 直连 vps-new 被网络设备 RST/卡死时，自动改走 SSH 别名 vps-new-via-vps（~/.ssh/config 里 ProxyJump vps）。
# 由 push_zzerp_db_vps.sh / deploy_zzerp_dual.sh source；调用方需先设好 VPS_HOST。
#
# 环境变量：
#   ZZERP_VPS_FALLBACK        0 = 关闭回退（默认 1）
#   ZZERP_VPS_FALLBACK_HOST   回退别名，默认 vps-new-via-vps
#   ZZERP_PUSH_FALLBACK_ALIAS_OK  测试钩子：1 = 当作别名存在；0 = 当作不存在；不设 = 用 ssh -G 真查
#
# 别名示例（~/.ssh/config）：
#   Host vps-new-via-vps
#     HostName 72.60.232.173
#     User root
#     IdentityFile ~/.ssh/id_ed25519
#     IdentitiesOnly yes
#     ProxyJump vps

VPS_HOST_PRIMARY="${VPS_HOST_PRIMARY:-${VPS_HOST:-}}"
VPS_FALLBACK_HOST="${ZZERP_VPS_FALLBACK_HOST:-vps-new-via-vps}"
VPS_FALLBACK_USED=0

vps_fb_log() {
  if declare -F log >/dev/null 2>&1; then
    log "$@"
  else
    printf '[%s] %s\n' "$(date +%Y-%m-%dT%H:%M:%S)" "$*" | tee -a "${ZZERP_PUSH_LOG:-/tmp/zzerp_push_db.log}" >&2
  fi
}

vps_fallback_alias_exists() {
  case "${ZZERP_PUSH_FALLBACK_ALIAS_OK:-}" in
    1) return 0 ;;
    0) return 1 ;;
  esac
  local resolved
  resolved="$(ssh -G "$VPS_FALLBACK_HOST" 2>/dev/null | awk '$1=="hostname"{print $2; exit}')"
  [[ -n "$resolved" && "$resolved" != "$VPS_FALLBACK_HOST" ]]
}

# 成功切换返回 0（调用方应重试）；无可用回退返回 1。每个进程最多切一次/记一次日志。
vps_try_fallback() {
  [[ "${ZZERP_VPS_FALLBACK:-1}" == "1" ]] || return 1
  [[ "$VPS_FALLBACK_USED" == "1" ]] && return 1
  [[ "$VPS_HOST" == "$VPS_FALLBACK_HOST" ]] && return 1
  # 跳板别名只指向海外 vps-new；国内主站等其它主机失败时不得改道到海外机
  [[ "$VPS_HOST" == "vps-new" ]] || return 1
  case "$VPS_HOST" in vps | vps-ts | vps-tailnet) return 1 ;; esac
  VPS_FALLBACK_USED=1
  if ! vps_fallback_alias_exists; then
    vps_fb_log "FALLBACK_SKIP：直连 ${VPS_HOST} 失败，但 SSH 别名 ${VPS_FALLBACK_HOST} 不存在，不回退（见 scripts/lib_vps_fallback.sh 头部示例）"
    return 1
  fi
  vps_fb_log "FALLBACK：直连 ${VPS_HOST} 传输失败/超时，改用跳板别名 ${VPS_FALLBACK_HOST}（ProxyJump vps）重试"
  VPS_HOST="$VPS_FALLBACK_HOST"
  return 0
}

# with_fallback cmd…：先跑一次；失败且可回退则切别名后再跑一次。cmd 必须在调用时读取 $VPS_HOST（用函数包装）。
with_fallback() {
  if "$@"; then return 0; fi
  if vps_try_fallback; then "$@"; return $?; fi
  return 1
}
