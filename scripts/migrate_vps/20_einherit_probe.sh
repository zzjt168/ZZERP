#!/usr/bin/env bash
# dig/curl 报告 einherit.cn 当前指向与建议（保留/迁/废）
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

STATUS=OK
DOMAIN="${EINHERIT_DOMAIN:-einherit.cn}"

require_cmd dig curl || { migrate_result FAIL "缺 dig/curl"; exit 1; }

echo "==> ${DOMAIN} 探测（只读）"
echo

echo "-- NS"
dig +short NS "$DOMAIN" || true
echo "-- A"
A_RECS="$(dig +short A "$DOMAIN" || true)"
echo "${A_RECS:-"(无)"}"
echo "-- AAAA"
dig +short AAAA "$DOMAIN" || true
echo "-- CNAME"
dig +short CNAME "$DOMAIN" || true
echo "-- WWW A/CNAME"
dig +short A "www.$DOMAIN" || true
dig +short CNAME "www.$DOMAIN" || true

echo
echo "-- HTTP/HTTPS"
for url in "http://${DOMAIN}/" "https://${DOMAIN}/" "http://www.${DOMAIN}/" "https://www.${DOMAIN}/"; do
  code="$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 20 -k "$url" 2>/dev/null || echo 000)"
  echo "  ${url} → ${code}"
done

echo
echo "-- 与生产/冷备对照"
echo_kv "NEW_IP (生产)" "$NEW_IP"
echo_kv "OLD_IP (冷备)" "$OLD_IP"
points_new=0
points_old=0
points_other=0
while read -r ip; do
  [[ -z "$ip" ]] && continue
  if [[ "$ip" == "$NEW_IP" ]]; then
    points_new=1
    echo "  A 命中新 VPS: $ip"
  elif [[ "$ip" == "$OLD_IP" ]]; then
    points_old=1
    echo "  A 命中旧机冷备: $ip"
  else
    points_other=1
    echo "  A 其它: $ip"
  fi
done <<<"$A_RECS"

echo
echo "-- Cloudflare 账号可见性"
if load_cf_token 2>/dev/null; then
  z="$(cf_api GET "/zones?name=${DOMAIN}" || true)"
  found="$(echo "$z" | jq -r '.result | length' 2>/dev/null || echo 0)"
  if [[ "$found" -gt 0 ]]; then
    echo "  本 Token 账号下存在 Zone（意外）。"
    echo "$z" | jq '.result[] | {name,id,status}'
  else
    echo "  本 Token 账号下无 Zone（预期；NS 多为万网/阿里）。"
  fi
else
  echo "  无 Token，跳过 CF API 检查"
  STATUS=NEED_INPUT
fi

echo
echo "==> 建议"
if [[ "$points_new" -eq 1 && "$points_old" -eq 0 ]]; then
  echo "  【保留】已指向新生产 ${NEW_IP}；除非业务废弃，否则勿动。"
elif [[ "$points_old" -eq 1 && "$points_new" -eq 0 ]]; then
  echo "  【迁】仍指旧机 ${OLD_IP}。若官网/业务仍用该域：在万网/阿里面板改 A→${NEW_IP}；"
  echo "       本 CF Token 改不了。若业务已停：【废】可停解析或停站点，勿默认迁。"
  STATUS=NEED_INPUT
elif [[ "$points_other" -eq 1 ]]; then
  echo "  【保留或另议】指向第三方 IP；先确认业务归属再决定迁/废。"
  STATUS=NEED_INPUT
else
  echo "  【废或未启用】无 A 记录；若无业务可忽略。"
  STATUS=NEED_INPUT
fi

migrate_result "$STATUS"
