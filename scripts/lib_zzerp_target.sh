#!/usr/bin/env bash
# zz_resolve_targets: 返回部署目标主机列表
# 支持：cn (广州 vps-cn), overseas (海外备选)
# 使用 SSH 主机别名：vps-cn, vps-new, vps-overseas

zz_resolve_targets() {
  local targets=""
  
  # 尝试连接广州 VPS
  if ssh -o BatchMode=yes -o ConnectTimeout=5 vps-cn "test -d /srv/zzerp" 2>/dev/null; then
    targets="vps-cn"
  else
    echo "警告：广州 VPS (vps-cn) 无法连接" >&2
    # 如果广州 VPS 不可用，尝试海外 VPS
    if ssh -o BatchMode=yes -o ConnectTimeout=5 vps-new "test -d /srv/zzerp" 2>/dev/null; then
      targets="vps-new"
    else
      echo "错误：所有 VPS 都无法连接" >&2
      return 1
    fi
  fi
  
  printf '%s' "$targets"
}
