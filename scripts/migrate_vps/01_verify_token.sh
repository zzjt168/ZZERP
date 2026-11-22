#!/usr/bin/env bash
# CF token verify + 列三区 DNS（einherit 可能不在）
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK

require_cmd curl jq || { migrate_result FAIL "依赖缺失"; exit 1; }
load_cf_token || { migrate_result FAIL "无法加载 Token"; exit 1; }

echo "==> Cloudflare token verify"
VERIFY="$(cf_api GET /user/tokens/verify || true)"
if ! echo "$VERIFY" | jq -e '.success == true' >/dev/null 2>&1; then
  echo "$VERIFY" | jq . 2>/dev/null || echo "$VERIFY"
  migrate_result FAIL "Token 校验失败"
  exit 1
fi
echo "$VERIFY" | jq '{success, status: .result.status, id: .result.id}'

echo
echo "==> 列出账号 Zones"
ZONES="$(cf_api GET '/zones?per_page=50')"
if ! echo "$ZONES" | jq -e '.success == true' >/dev/null 2>&1; then
  echo "$ZONES" | jq .
  migrate_result FAIL "列 Zone 失败"
  exit 1
fi
echo "$ZONES" | jq -r '.result[] | "\(.name)\t\(.id)\t\(.status)"'

have_zzjt=0
have_rbjt=0
have_einherit=0
while IFS=$'\t' read -r name _zid _st; do
  case "$name" in
    zzjt.net) have_zzjt=1 ;;
    rbjtglobal.com) have_rbjt=1 ;;
    einherit.cn) have_einherit=1 ;;
  esac
done < <(echo "$ZONES" | jq -r '.result[] | [.name,.id,.status] | @tsv')

list_zone_dns() {
  local label="$1"
  local zid="$2"
  echo
  echo "==> DNS 记录: $label ($zid)"
  local resp
  resp="$(cf_api GET "/zones/${zid}/dns_records?per_page=100")"
  if ! echo "$resp" | jq -e '.success == true' >/dev/null 2>&1; then
    echo "$resp" | jq .
    STATUS=FAIL
    return 1
  fi
  echo "$resp" | jq -r '.result[] | [.type,.name,.content, (if .proxied then "orange" else "grey" end), .id] | @tsv' \
    | column -t 2>/dev/null || echo "$resp" | jq -r '.result[] | "\(.type)\t\(.name)\t\(.content)\tproxied=\(.proxied)\t\(.id)"'
}

if [[ "$have_zzjt" -eq 1 ]]; then
  list_zone_dns "zzjt.net" "$ZZJT_ZONE_ID" || true
else
  echo
  echo "WARN: 账号下未见 zzjt.net（期望 Zone ID=$ZZJT_ZONE_ID）"
  STATUS=NEED_INPUT
fi

if [[ "$have_rbjt" -eq 1 ]]; then
  list_zone_dns "rbjtglobal.com" "$RBJT_ZONE_ID" || true
else
  echo
  echo "WARN: 账号下未见 rbjtglobal.com（期望 Zone ID=$RBJT_ZONE_ID）"
  STATUS=NEED_INPUT
fi

echo
echo "==> einherit.cn"
if [[ "$have_einherit" -eq 1 ]]; then
  # 意外存在时列出
  eid="$(echo "$ZONES" | jq -r '.result[] | select(.name=="einherit.cn") | .id')"
  list_zone_dns "einherit.cn" "$eid" || true
else
  echo "本 Token 账号下无此 Zone（预期）。公网 NS 多为 dns21/22.hichina.com（万网/阿里）。"
  dig +short NS einherit.cn 2>/dev/null || true
  dig +short A einherit.cn 2>/dev/null || true
fi

migrate_result "$STATUS"
[[ "$STATUS" == "OK" ]]
