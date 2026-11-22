#!/usr/bin/env bash
# 对给定项目目录执行 npm ci
# 用法: bash 31_npm_ci_fix.sh /path/to/project [/path2 ...]
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

if [[ "$#" -lt 1 ]]; then
  echo "用法: bash $0 <project_dir> [more_dirs...]"
  echo "或:   bash $0 --from-list   # 读取 state/npm_ci_targets.txt"
  migrate_result NEED_INPUT "未给项目目录"
  exit 2
fi

require_cmd npm || { migrate_result FAIL "未安装 npm"; exit 1; }

DIRS=()
if [[ "$1" == "--from-list" ]]; then
  list="${STATE_DIR}/npm_ci_targets.txt"
  if [[ ! -f "$list" ]]; then
    migrate_result FAIL "缺少 $list（先跑 30_find_node_modules.sh）"
    exit 1
  fi
  while IFS= read -r line; do
    [[ -z "$line" ]] && continue
    DIRS+=("$line")
  done <"$list"
else
  DIRS=("$@")
fi

STATUS=OK
for dir in "${DIRS[@]}"; do
  echo "==> npm ci @ $dir"
  if [[ ! -d "$dir" ]]; then
    echo "FAIL: 目录不存在"
    STATUS=FAIL
    continue
  fi
  if [[ ! -f "$dir/package.json" ]]; then
    echo "FAIL: 无 package.json"
    STATUS=FAIL
    continue
  fi
  if [[ ! -f "$dir/package-lock.json" && ! -f "$dir/npm-shrinkwrap.json" ]]; then
    echo "FAIL: 无 lockfile，拒绝盲目 npm install（避免非确定性）"
    STATUS=NEED_INPUT
    continue
  fi
  if (cd "$dir" && npm ci); then
    echo "OK: $dir"
  else
    echo "FAIL: npm ci 失败 @ $dir"
    STATUS=FAIL
  fi
done

migrate_result "$STATUS"
[[ "$STATUS" == "OK" ]]
