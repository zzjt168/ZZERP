#!/usr/bin/env bash
# 扫大备份包大小/进度线索（rsync partial、常见 backup 路径）
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
MIN_MB="${BACKUP_MIN_MB:-50}"

echo "==> 备份线索扫描（只读）"
echo "根: ${BACKUP_SCAN_ROOTS[*]}"
echo "阈值: ≥ ${MIN_MB} MB"
echo

human() {
  local b="$1"
  if command -v numfmt >/dev/null 2>&1; then
    numfmt --to=iec --suffix=B "$b" 2>/dev/null || echo "${b}B"
  else
    echo "${b}B"
  fi
}

echo "-- 常见备份目录/文件名"
for root in "${BACKUP_SCAN_ROOTS[@]}"; do
  [[ -d "$root" ]] || continue
  echo "## $root"
  find "$root" -xdev \( -type f -o -type d \) \( \
      -iname '*backup*' -o -iname '*bak*' -o -iname '*.tar.gz' -o -iname '*.tgz' \
      -o -iname '*.sql.gz' -o -iname '*.sql' -o -iname '*.dump' \
      -o -iname '*rsync*' -o -iname '.~tmp*' -o -iname '*partial*' \
    \) 2>/dev/null | head -n 200 | while read -r p; do
    if [[ -f "$p" ]]; then
      sz="$(stat -c%s "$p" 2>/dev/null || stat -f%z "$p" 2>/dev/null || echo 0)"
      mb=$((sz / 1024 / 1024))
      if [[ "$mb" -ge "$MIN_MB" ]]; then
        echo "  FILE $(human "$sz")  $p"
      fi
    elif [[ -d "$p" ]]; then
      echo "  DIR            $p"
    fi
  done
done

echo
echo "-- rsync 未完成线索"
for root in "${BACKUP_SCAN_ROOTS[@]}"; do
  [[ -d "$root" ]] || continue
  find "$root" -xdev -type d \( -name '.~tmp*' -o -name '*rsync-partial*' -o -name '.rsync-partial*' \) 2>/dev/null \
    | head -n 50 | while read -r d; do
    echo "  PARTIAL_DIR $d"
  done
  find "$root" -xdev -type f \( -name '*.partial' -o -iname '*partial*' \) 2>/dev/null \
    | head -n 50 | while read -r f; do
    echo "  PARTIAL_FILE $f"
  done
done

echo
echo "-- 磁盘概览"
df -h / /srv /var 2>/dev/null || df -h

echo
echo "说明: 本脚本只报告线索，不删不搬。发现 PARTIAL 表示 rsync 可能未完成。"
# STATUS 在子 shell 里改不到父 — 再快速检测一次
if find "${BACKUP_SCAN_ROOTS[@]}" -xdev -type d \( -name '.~tmp*' -o -name '*rsync-partial*' \) 2>/dev/null | grep -q .; then
  STATUS=NEED_INPUT
fi

migrate_result "$STATUS"
