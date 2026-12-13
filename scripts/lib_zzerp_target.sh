#!/usr/bin/env bash
# 部署目标解析：国内主站（腾讯云广州 zzjt-cn-gz）+ 海外备选（vps-new）。
# 由 deploy_zzerp_dual.sh source。SSH 别名在 ~/.ssh/config（勿把密码/密钥写进仓库）。
#
#   NEW_CN_HOST        国内主站别名，默认 vps-cn（123.207.244.17）
#   NEW_OVERSEAS_HOST  海外备选别名，默认 vps-new（72.60.232.173）
#   ZZERP_TARGET       auto（默认）| cn | overseas | both
#     auto      国内机 SSH 可登录 → 先推国内、再推海外（备选保持同步）；国内不可登录 → 只推海外并提示
#     cn        只推国内；不可登录则中止（不静默改道）
#     overseas  只推海外备选
#     both      国内 + 海外，国内不可登录则中止
#   NEW_VPS_HOST / ZZERP_VPS_HOST  显式单机，优先于 ZZERP_TARGET（兼容旧用法）
#   ZZERP_SKIP_OVERSEAS=1          auto/both 时不推海外

CN_HOST="${NEW_CN_HOST:-vps-cn}"
OVERSEAS_HOST="${NEW_OVERSEAS_HOST:-vps-new}"

zz_host_reachable() {
  ssh -o BatchMode=yes -o ConnectTimeout=6 -o StrictHostKeyChecking=accept-new "$1" true >/dev/null 2>&1
}

# 输出目标主机列表（空格分隔，先主后备）；失败返回 1
zz_resolve_targets() {
  if [[ -n "${NEW_VPS_HOST:-${ZZERP_VPS_HOST:-}}" ]]; then
    printf '%s\n' "${NEW_VPS_HOST:-${ZZERP_VPS_HOST}}"
    return 0
  fi
  local mode="${ZZERP_TARGET:-auto}" out=()
  case "$mode" in
    overseas) out=("$OVERSEAS_HOST") ;;
    cn)
      zz_host_reachable "$CN_HOST" || { echo "国内主站 ${CN_HOST} SSH 不可登录，中止（ZZERP_TARGET=cn 不会改道）" >&2; return 1; }
      out=("$CN_HOST")
      ;;
    both)
      zz_host_reachable "$CN_HOST" || { echo "国内主站 ${CN_HOST} SSH 不可登录，中止" >&2; return 1; }
      out=("$CN_HOST")
      [[ "${ZZERP_SKIP_OVERSEAS:-0}" == "1" ]] || out+=("$OVERSEAS_HOST")
      ;;
    auto)
      if zz_host_reachable "$CN_HOST"; then
        out=("$CN_HOST")
        [[ "${ZZERP_SKIP_OVERSEAS:-0}" == "1" ]] || out+=("$OVERSEAS_HOST")
      else
        echo "提示：国内主站 ${CN_HOST} 暂不可登录，本次只推海外 ${OVERSEAS_HOST}" >&2
        out=("$OVERSEAS_HOST")
      fi
      ;;
    *) echo "ZZERP_TARGET 无效：${mode}（auto|cn|overseas|both）" >&2; return 1 ;;
  esac
  printf '%s\n' "${out[*]}"
}
