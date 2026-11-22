#!/usr/bin/env bash
# 生成本机 /etc/hosts 预览绑定说明 + curl 自检清单（切 DNS 前）
# 自检通过后写 marker：CONFIRM_HOSTS_OK=YES 或 --mark-ok
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
MARK_OK=0
RUN_CHECKS=1
for arg in "$@"; do
  case "$arg" in
    --mark-ok) MARK_OK=1 ;;
    --no-check) RUN_CHECKS=0 ;;
  esac
done
if [[ "${CONFIRM_HOSTS_OK:-}" == "YES" ]]; then
  MARK_OK=1
fi

HOSTS=(
  zzjt.net
  www.zzjt.net
  rbjtglobal.com
  www.rbjtglobal.com
)

echo "==> /etc/hosts 预览（切 DNS 前绑定到新 VPS ${NEW_IP}）"
echo
echo "# --- paste below into /etc/hosts (temporary) ---"
for h in "${HOSTS[@]}"; do
  echo "${NEW_IP}  ${h}"
done
echo "# --- end ---"
echo
echo "macOS / Linux 示例："
echo "写入示例（root）：把上面四行追加到 /etc/hosts，测完删除。"
echo "测完记得删掉这些行。"
echo
echo "也可用 --resolve 不改 hosts："
for h in "${HOSTS[@]}"; do
  echo "  curl -sIk --resolve ${h}:443:${NEW_IP} https://${h}/ | head"
  echo "  curl -sI  --resolve ${h}:80:${NEW_IP}  http://${h}/  | head"
done

if [[ "$RUN_CHECKS" -eq 1 ]]; then
  echo
  echo "==> curl 自检（--resolve → ${NEW_IP}）"
  require_cmd curl || { migrate_result FAIL "缺 curl"; exit 1; }
  for h in "${HOSTS[@]}"; do
    echo "-- ${h}"
    http_c="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 20 \
      --resolve "${h}:80:${NEW_IP}" "http://${h}/" 2>/dev/null || echo 000)"
    https_c="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 20 \
      -k --resolve "${h}:443:${NEW_IP}" "https://${h}/" 2>/dev/null || echo 000)"
    echo "  http=${http_c}  https(k)=${https_c}"
    # 准备阶段允许 200/301/302；000 视为未就绪
    if [[ "$http_c" == "000" && "$https_c" == "000" ]]; then
      echo "  FAIL: 源站不可达 — 先跑 10_prepare_sites_nginx.sh"
      STATUS=FAIL
    fi
  done
fi

echo
echo "自检通过后打标记（供 run_cutover_sites.sh / 12 使用）："
echo "  CONFIRM_HOSTS_OK=YES bash $0 --mark-ok"
echo "  或: bash $0 --mark-ok"
echo "标记文件: $HOSTS_PREVIEW_OK_MARKER"

if [[ "$MARK_OK" -eq 1 ]]; then
  if [[ "$STATUS" != "OK" && "${FORCE_HOSTS_OK:-}" != "YES" ]]; then
    migrate_result FAIL "自检未通过；若坚持打标设 FORCE_HOSTS_OK=YES"
    exit 1
  fi
  date -u +"%Y-%m-%dT%H:%M:%SZ hosts_preview.ok NEW_IP=${NEW_IP}" >"$HOSTS_PREVIEW_OK_MARKER"
  echo "已写入 $HOSTS_PREVIEW_OK_MARKER"
fi

if [[ -f "$HOSTS_PREVIEW_OK_MARKER" ]]; then
  echo "当前标记: $(cat "$HOSTS_PREVIEW_OK_MARKER")"
else
  if [[ "$STATUS" == "OK" ]]; then
    STATUS=NEED_INPUT
  fi
fi

migrate_result "$STATUS"
[[ "$STATUS" == "OK" ]]
