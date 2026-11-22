#!/usr/bin/env bash
# 验收 erp/zz HTTPS/301/源站（第2步已切，供复查）
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
require_cmd curl jq openssl || { migrate_result FAIL "依赖缺失"; exit 1; }

check_api_record() {
  local name="$1"
  local expect_type="$2"
  local expect_content="$3"
  echo "-- API: $name"
  if ! load_cf_token; then
    echo "  SKIP API（无 Token）；继续公网/源站检查"
    STATUS=NEED_INPUT
    return 0
  fi
  local resp
  resp="$(cf_api GET "/zones/${ZZJT_ZONE_ID}/dns_records?name=${name}")"
  if ! echo "$resp" | jq -e '.success == true' >/dev/null 2>&1; then
    echo "$resp" | jq .
    STATUS=FAIL
    return 1
  fi
  echo "$resp" | jq -r '.result[] | "  type=\(.type) content=\(.content) proxied=\(.proxied) id=\(.id)"'
  local ok
  ok="$(echo "$resp" | jq -r --arg t "$expect_type" --arg c "$expect_content" \
    '[.result[] | select(.type==$t and .content==$c and .proxied==true)] | length')"
  if [[ "$ok" -lt 1 ]]; then
    echo "  FAIL: 期望 ${expect_type} ${expect_content} proxied=true"
    STATUS=FAIL
  else
    echo "  OK: 面板内容符合第2步目标"
  fi
}

http_code() {
  # GET；HEAD 对 erp 可能 501
  local url="$1"
  curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 15 --max-time 30 "$url" || echo "000"
}

redirect_url() {
  local url="$1"
  curl -sS -o /dev/null -w '%{redirect_url}' --connect-timeout 15 --max-time 30 "$url" || true
}

echo "==> 1) Cloudflare 面板内容（橙云时 dig 仍是任播，以 API 为准）"
check_api_record "erp.zzjt.net" "A" "$NEW_IP"
check_api_record "zz.zzjt.net" "A" "$NEW_IP"

echo
echo "==> 2) 公网行为"
for host in erp.zzjt.net zz.zzjt.net; do
  code="$(http_code "http://${host}/")"
  redir="$(redirect_url "http://${host}/")"
  echo "  http://${host}/ → ${code} redirect=${redir}"
  if [[ "$code" != "301" && "$code" != "302" ]]; then
    echo "  WARN/FAIL: 期望 HTTP 301/302 → HTTPS"
    STATUS=FAIL
  fi
  hcode="$(http_code "https://${host}/")"
  echo "  https://${host}/ → ${hcode}"
  if [[ "$host" == "erp.zzjt.net" && "$hcode" != "200" ]]; then
    STATUS=FAIL
  fi
  # zz 可能 302 → /seal
  if [[ "$host" == "zz.zzjt.net" && "$hcode" != "200" && "$hcode" != "302" && "$hcode" != "301" ]]; then
    STATUS=FAIL
  fi
done

origin_http_code() {
  # GET + --resolve；勿用 HEAD：erp 上游（Seal/Flask）对 HEAD 常回 501
  local host="$1"
  local code="000"
  local attempt
  for attempt in 1 2 3; do
    code="$(curl -sk -o /dev/null -w '%{http_code}' \
      --connect-timeout 15 --max-time 30 \
      --resolve "${host}:443:${NEW_IP}" \
      "https://${host}/" 2>/dev/null || true)"
    [[ -z "$code" ]] && code="000"
    if [[ "$code" != "000" ]]; then
      break
    fi
    sleep 1
  done
  printf '%s' "$code"
}

echo
echo "==> 3) 源站直连 GET（--resolve → ${NEW_IP}，证明非隧道）"
echo "  注: 应用不认 HEAD（erp 源站 HEAD→501 属正常）；本步只用 GET。"
for host in erp.zzjt.net zz.zzjt.net; do
  echo "  resolve ${host}:443:${NEW_IP}"
  ocode="$(origin_http_code "$host")"
  echo "  GET https://${host}/ → ${ocode}"
  if [[ "$host" == "erp.zzjt.net" ]]; then
    if [[ "$ocode" != "200" ]]; then
      echo "  FAIL: 源站 erp 期望 GET 200（当前 ${ocode}）"
      STATUS=FAIL
    else
      echo "  OK: 源站 erp GET 200"
    fi
  else
    # zz 根路径常 302 → /seal
    if [[ "$ocode" != "200" && "$ocode" != "301" && "$ocode" != "302" ]]; then
      echo "  FAIL: 源站 zz HTTPS 不可达或状态异常（当前 ${ocode}）"
      STATUS=FAIL
    else
      echo "  OK: 源站 zz GET ${ocode}"
    fi
  fi
done

echo
echo "==> 4) 源站证书 Issuer"
CERT_INFO="$(echo | openssl s_client -servername erp.zzjt.net -connect "${NEW_IP}:443" 2>/dev/null \
  | openssl x509 -noout -issuer -subject -dates 2>/dev/null || true)"
if [[ -z "$CERT_INFO" ]]; then
  echo "  FAIL: 无法读取源站证书"
  STATUS=FAIL
else
  while IFS= read -r line; do printf '  %s\n' "$line"; done <<<"$CERT_INFO"
  if ! echo "$CERT_INFO" | grep -qi "Let's Encrypt"; then
    echo "  FAIL: Issuer 非 Let's Encrypt"
    STATUS=FAIL
  else
    echo "  OK: Issuer=Let's Encrypt"
  fi
fi

echo
echo "说明: 经橙云边缘证书常见 CN=zzjt.net Universal；源站应为 LE erp.zzjt.net（SAN 含 zz）。"
echo "说明: 源站验收用 GET；erp 对 HEAD 回 501 不代表故障。"
echo "手机确认点: https://erp.zzjt.net 能进；https://zz.zzjt.net 正常（跳 /seal 可接受）。"

migrate_result "$STATUS"
[[ "$STATUS" == "OK" ]]
