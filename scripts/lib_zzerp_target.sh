#!/usr/bin/env bash
# zz_resolve_targets: 返回部署目标主机列表
# 支持：cn (广州 123.207.244.17), overseas (马来西亚)
zz_resolve_targets() {
  local targets=""
  
  # 广州 VPS (主)
  if ssh -o BatchMode=yes -o ConnectTimeout=5 admin@123.207.244.17 "test -d /srv/zzerp" 2>/dev/null; then
    targets="vps-cn"
  else
    echo "警告：广州 VPS (123.207.244.17) 无法连接" >&2
    # 如果广州 VPS 不可用，尝试海外 VPS
    if ssh -o BatchMode=yes -o ConnectTimeout=5 admin@72.60.232.173 "test -d /srv/zzerp" 2>/dev/null; then
      targets="vps-overseas"
    else
      echo "错误：所有 VPS 都无法连接" >&2
      return 1
    fi
  fi
  
  printf '%s' "$targets"
}
