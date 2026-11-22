#!/usr/bin/env bash
# 迁移验收：域名表 curl 结果汇总
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
require_cmd curl || { migrate_result FAIL "缺 curl"; exit 1; }

# name|expect_http|expect_https|note
ROWS=(
  "erp.zzjt.net|301|200|第2步已切；GET"
  "zz.zzjt.net|301|302|第2步；https 可 302→/seal 或 200"
  "zzerp.zzjt.net|-|-|未切；仍可能隧道"
  "zzjt.net|-|-|第3步官网"
  "www.zzjt.net|-|-|第3步"
  "rbjtglobal.com|-|-|第3步"
  "www.rbjtglobal.com|-|-|第3步"
  "einherit.cn|-|-|非本 CF；旧机或另议"
)

printf '%-22s %-8s %-10s %-10s %s\n' "HOST" "HTTP" "HTTPS" "EXPECT" "NOTE"
printf '%-22s %-8s %-10s %-10s %s\n' "----" "----" "-----" "------" "----"

check_one() {
  local host="$1"
  local expect_http="$2"
  local expect_https="$3"
  local note="$4"
  local http_c https_c
  http_c="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 12 --max-time 25 \
    "http://${host}/" 2>/dev/null || echo 000)"
  https_c="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 12 --max-time 25 \
    -k "https://${host}/" 2>/dev/null || echo 000)"
  local expect="${expect_http}/${expect_https}"
  printf '%-22s %-8s %-10s %-10s %s\n' "$host" "$http_c" "$https_c" "$expect" "$note"

  if [[ "$expect_http" != "-" && "$http_c" != "$expect_http" ]]; then
    # zz/erp 允许 302
    if [[ "$expect_http" == "301" && "$http_c" == "302" ]]; then
      :
    else
      STATUS=FAIL
    fi
  fi
  if [[ "$expect_https" != "-" ]]; then
    if [[ "$host" == "zz.zzjt.net" ]]; then
      if [[ "$https_c" != "200" && "$https_c" != "301" && "$https_c" != "302" ]]; then
        STATUS=FAIL
      fi
    elif [[ "$https_c" != "$expect_https" ]]; then
      STATUS=FAIL
    fi
  fi
}

for row in "${ROWS[@]}"; do
  IFS='|' read -r host eh es note <<<"$row"
  check_one "$host" "$eh" "$es" "$note"
done

echo
echo "==> 源站直连 erp（证明非隧道）"
curl -sIk --resolve "erp.zzjt.net:443:${NEW_IP}" "https://erp.zzjt.net/" 2>/dev/null | head -n 6 || {
  echo "源站不可达"
  STATUS=FAIL
}

if load_cf_token 2>/dev/null; then
  echo
  echo "==> API 面板（erp/zz）"
  for name in erp.zzjt.net zz.zzjt.net; do
    cf_api GET "/zones/${ZZJT_ZONE_ID}/dns_records?name=${name}" \
      | jq -r '.result[] | "\(.name) \(.type) \(.content) proxied=\(.proxied)"' 2>/dev/null \
      || echo "$name API 查询失败"
  done
else
  echo
  echo "无 CF Token：跳过面板复查"
fi

echo
echo "贴回本表 stdout 即可。FAIL 项先修再切官网。"
migrate_result "$STATUS"
[[ "$STATUS" == "OK" ]]
