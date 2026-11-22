#!/usr/bin/env bash
# 官网切流：10 → 11 人工确认标记 → 12（需 CONFIRM_CUTOVER=YES）
# 不自动回滚；不改橙→灰。
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=00_env.sh
source "$DIR/00_env.sh"

echo "==> 官网切流编排"
echo_kv "NEW_IP" "$NEW_IP"
echo_kv "CONFIRM_CUTOVER" "${CONFIRM_CUTOVER:-}"
echo_kv "hosts marker" "$HOSTS_PREVIEW_OK_MARKER"
echo
echo "前提：第2步 erp/zz 已切；手机确认「通过，继续」后才跑本脚本。"
echo "建议先: bash $DIR/02_check_erp_zz.sh"
echo

# --- 10 ---
echo ">> [10] prepare nginx (默认仅预览；VPS 上设 APPLY_NGINX=YES 落盘)"
set +e
bash "$DIR/10_prepare_sites_nginx.sh"
rc10=$?
set -e
if [[ "$rc10" -ne 0 && "$rc10" -ne 2 ]]; then
  migrate_result FAIL "10_prepare_sites_nginx.sh 失败 rc=$rc10"
  exit 1
fi

# --- 11 ---
echo
echo ">> [11] hosts preview + 自检"
set +e
bash "$DIR/11_hosts_preview.sh"
set -e

if [[ ! -f "$HOSTS_PREVIEW_OK_MARKER" ]]; then
  cat <<EOF

尚未写入人工确认标记。
在 hosts/--resolve 自检通过后执行：

  CONFIRM_HOSTS_OK=YES bash $DIR/11_hosts_preview.sh --mark-ok

然后再：

  CONFIRM_CUTOVER=YES bash $0
EOF
  migrate_result NEED_INPUT "等待 hosts 确认标记"
  exit 2
fi

# --- 12 ---
if [[ "${CONFIRM_CUTOVER:-}" != "YES" ]]; then
  cat <<EOF

hosts 标记已存在: $(cat "$HOSTS_PREVIEW_OK_MARKER")
最后一步改 DNS 需显式确认：

  CONFIRM_CUTOVER=YES bash $0

或单独：

  CONFIRM_CUTOVER=YES bash $DIR/12_cutover_apex_dns.sh
EOF
  migrate_result NEED_INPUT "等待 CONFIRM_CUTOVER=YES"
  exit 2
fi

echo
echo ">> [12] cutover apex DNS"
bash "$DIR/12_cutover_apex_dns.sh"

echo
echo "切流完成。验收: bash $DIR/60_acceptance.sh"
echo "回滚官网: CONFIRM_ROLLBACK=YES bash $DIR/13_rollback_apex_dns.sh"
migrate_result OK
