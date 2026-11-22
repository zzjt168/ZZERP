#!/usr/bin/env bash
# 仅在 hosts 自检通过后：zzjt.net / rbjtglobal.com A → NEW_IP，保持 proxied
# 先 dump 旧值到 rollback_state.json
# 需 CONFIRM_CUTOVER=YES + hosts_preview.ok 标记
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

require_cmd curl jq || { migrate_result FAIL "依赖缺失"; exit 1; }
load_cf_token || { migrate_result FAIL "无法加载 Token"; exit 1; }

if [[ ! -f "$HOSTS_PREVIEW_OK_MARKER" ]]; then
  cat <<EOF
缺少 hosts 自检标记: $HOSTS_PREVIEW_OK_MARKER
请先：
  bash $(dirname "$0")/11_hosts_preview.sh
  CONFIRM_HOSTS_OK=YES bash $(dirname "$0")/11_hosts_preview.sh --mark-ok
EOF
  migrate_result NEED_INPUT "未通过 hosts 预览"
  exit 2
fi

if [[ "${CONFIRM_CUTOVER:-}" != "YES" ]]; then
  cat <<EOF
将改 DNS（橙云保持 proxied=true，不改灰）：
  zzjt.net apex A → ${NEW_IP}（删除/替换现有 A）
  www.zzjt.net    → 若不存在则补 A ${NEW_IP}
  rbjtglobal.com  A → ${NEW_IP}

旧值将写入: $ROLLBACK_STATE_JSON

用法：
  CONFIRM_CUTOVER=YES bash $0
EOF
  migrate_result NEED_INPUT "未设置 CONFIRM_CUTOVER=YES"
  exit 2
fi

dump_zone_records() {
  local zid="$1"
  local names_json="$2"
  local resp
  resp="$(cf_api GET "/zones/${zid}/dns_records?per_page=100")"
  echo "$resp" | jq -c --argjson names "$names_json" \
    '[.result[] | select(.name as $n | $names | index($n) != null) | {id,type,name,content,proxied,ttl}]'
}

echo "==> dump 旧 DNS → $ROLLBACK_STATE_JSON"
ZZ_NAMES_JSON='["zzjt.net","www.zzjt.net"]'
RB_NAMES_JSON='["rbjtglobal.com","www.rbjtglobal.com"]'
ZZ_DUMP="$(dump_zone_records "$ZZJT_ZONE_ID" "$ZZ_NAMES_JSON")"
RB_DUMP="$(dump_zone_records "$RBJT_ZONE_ID" "$RB_NAMES_JSON")"

jq -n \
  --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --arg new_ip "$NEW_IP" \
  --arg old_ip "$OLD_IP" \
  --arg zz_zid "$ZZJT_ZONE_ID" \
  --arg rb_zid "$RBJT_ZONE_ID" \
  --argjson zzjt "$ZZ_DUMP" \
  --argjson rbjt "$RB_DUMP" \
  '{
     dumped_at:$ts, new_ip:$new_ip, old_ip:$old_ip,
     zones: {
       "zzjt.net": {zone_id:$zz_zid, records:$zzjt},
       "rbjtglobal.com": {zone_id:$rb_zid, records:$rbjt}
     }
   }' >"$ROLLBACK_STATE_JSON"
echo "已写入 $ROLLBACK_STATE_JSON"
jq '{dumped_at, new_ip, counts: {zzjt: (.zones["zzjt.net"].records|length), rbjt: (.zones["rbjtglobal.com"].records|length)}}' \
  "$ROLLBACK_STATE_JSON"

delete_records() {
  local zid="$1"
  local name="$2"
  local type_filter="${3:-}"
  local resp ids
  local q="/zones/${zid}/dns_records?name=${name}&per_page=100"
  resp="$(cf_api GET "$q")"
  if [[ -n "$type_filter" ]]; then
    ids="$(echo "$resp" | jq -r --arg t "$type_filter" '.result[] | select(.type==$t) | .id')"
  else
    ids="$(echo "$resp" | jq -r '.result[] | select(.type=="A" or .type=="AAAA" or .type=="CNAME") | .id')"
  fi
  while read -r id; do
    [[ -z "$id" ]] && continue
    echo "DELETE ${name} id=$id"
    cf_api DELETE "/zones/${zid}/dns_records/${id}" | jq '{success, id: .result.id}'
  done <<<"$ids"
}

ensure_a() {
  local zid="$1"
  local name="$2"
  local content="$3"
  # 删同名 A/AAAA/CNAME 后建一条 A proxied
  delete_records "$zid" "$name"
  local body
  body="$(jq -n --arg name "$name" --arg content "$content" \
    '{type:"A", name:$name, content:$content, proxied:true, ttl:1}')"
  echo "CREATE A ${name} → ${content} proxied=true"
  local resp
  resp="$(cf_api POST "/zones/${zid}/dns_records" --data "$body")"
  echo "$resp" | jq '{success, type: .result.type, name: .result.name, content: .result.content, proxied: .result.proxied, id: .result.id}'
  echo "$resp" | jq -e '.success == true' >/dev/null
}

echo
echo "==> 切流 zzjt.net / www"
# apex 可能有多条 A（旧机 + 另一 IP）— 全部替换为单一 NEW_IP
ensure_a "$ZZJT_ZONE_ID" "zzjt.net" "$NEW_IP"
# www 原先无记录 — 补 A
ensure_a "$ZZJT_ZONE_ID" "www.zzjt.net" "$NEW_IP"

echo
echo "==> 切流 rbjtglobal.com"
ensure_a "$RBJT_ZONE_ID" "rbjtglobal.com" "$NEW_IP"
# www 若存在则一并切；不存在也补上便于统一
ensure_a "$RBJT_ZONE_ID" "www.rbjtglobal.com" "$NEW_IP"

echo
echo "==> 复查"
for pair in "${ZZJT_ZONE_ID}:zzjt.net" "${ZZJT_ZONE_ID}:www.zzjt.net" "${RBJT_ZONE_ID}:rbjtglobal.com" "${RBJT_ZONE_ID}:www.rbjtglobal.com"; do
  zid="${pair%%:*}"
  name="${pair##*:}"
  cf_api GET "/zones/${zid}/dns_records?name=${name}" \
    | jq -r '.result[] | "\(.name)\ttype=\(.type)\tcontent=\(.content)\tproxied=\(.proxied)"'
done

echo
echo "橙云保持。公网 dig 仍可能是 CF 任播；以 API/面板为准。"
echo "回滚: bash $(dirname "$0")/13_rollback_apex_dns.sh"
migrate_result OK
