#!/usr/bin/env bash
# 官网回滚：按 rollback_state.json 恢复 dump 的记录
# 需 CONFIRM_ROLLBACK=YES
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

require_cmd curl jq || { migrate_result FAIL "依赖缺失"; exit 1; }
load_cf_token || { migrate_result FAIL "无法加载 Token"; exit 1; }

if [[ ! -f "$ROLLBACK_STATE_JSON" ]]; then
  migrate_result FAIL "缺少 $ROLLBACK_STATE_JSON（先跑过 12 才会有 dump）"
  exit 1
fi

if [[ "${CONFIRM_ROLLBACK:-}" != "YES" ]]; then
  echo "将按 dump 恢复 zzjt.net / rbjtglobal.com apex（及 www）记录："
  jq '{dumped_at, new_ip, old_ip, zzjt: .zones["zzjt.net"].records, rbjt: .zones["rbjtglobal.com"].records}' \
    "$ROLLBACK_STATE_JSON"
  echo
  echo "用法: CONFIRM_ROLLBACK=YES bash $0"
  migrate_result NEED_INPUT "未设置 CONFIRM_ROLLBACK=YES"
  exit 2
fi

delete_name_all() {
  local zid="$1"
  local name="$2"
  local resp
  resp="$(cf_api GET "/zones/${zid}/dns_records?name=${name}&per_page=100")"
  echo "$resp" | jq -r '.result[].id' | while read -r id; do
    [[ -z "$id" ]] && continue
    echo "DELETE current ${name} id=$id"
    cf_api DELETE "/zones/${zid}/dns_records/${id}" | jq '{success, id: .result.id}'
  done
}

restore_zone() {
  local zone_key="$1"
  local zid
  zid="$(jq -r --arg k "$zone_key" '.zones[$k].zone_id' "$ROLLBACK_STATE_JSON")"
  local names
  names="$(jq -r --arg k "$zone_key" '[.zones[$k].records[].name] | unique | .[]' "$ROLLBACK_STATE_JSON")"
  # 若 dump 为空，至少清掉我们切过的名字
  if [[ -z "$names" ]]; then
    case "$zone_key" in
      zzjt.net) names=$'zzjt.net\nwww.zzjt.net' ;;
      rbjtglobal.com) names=$'rbjtglobal.com\nwww.rbjtglobal.com' ;;
    esac
  fi

  echo "==> 回滚 zone $zone_key ($zid)"
  while read -r name; do
    [[ -z "$name" ]] && continue
    delete_name_all "$zid" "$name"
  done <<<"$names"

  local count
  count="$(jq --arg k "$zone_key" '.zones[$k].records | length' "$ROLLBACK_STATE_JSON")"
  local i
  for ((i = 0; i < count; i++)); do
    local rec body
    rec="$(jq -c --arg k "$zone_key" --argjson i "$i" '.zones[$k].records[$i]' "$ROLLBACK_STATE_JSON")"
    body="$(echo "$rec" | jq '{type, name, content, proxied, ttl: (if .ttl then .ttl else 1 end)}')"
    echo "RESTORE $body"
    cf_api POST "/zones/${zid}/dns_records" --data "$body" \
      | jq '{success, type: .result.type, name: .result.name, content: .result.content, proxied: .result.proxied, id: .result.id}'
  done
}

restore_zone "zzjt.net"
restore_zone "rbjtglobal.com"

echo
echo "==> 复查"
jq -r '.zones | to_entries[] | .key as $z | .value.zone_id as $id | .value.records[].name' \
  "$ROLLBACK_STATE_JSON" | sort -u | while read -r name; do
  [[ -z "$name" ]] && continue
  if [[ "$name" == *rbjtglobal* ]]; then
    zid="$RBJT_ZONE_ID"
  else
    zid="$ZZJT_ZONE_ID"
  fi
  cf_api GET "/zones/${zid}/dns_records?name=${name}" \
    | jq -r '.result[] | "\(.name)\ttype=\(.type)\tcontent=\(.content)\tproxied=\(.proxied)"'
done

migrate_result OK
