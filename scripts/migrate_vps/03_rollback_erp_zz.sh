#!/usr/bin/env bash
# 5 分钟回滚 erp/zz → 原 tunnel CNAME（保持 proxied=true）
# 需 CONFIRM_ROLLBACK=YES
set -euo pipefail
# shellcheck source=00_env.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/00_env.sh"

require_cmd curl jq || { migrate_result FAIL "依赖缺失"; exit 1; }
load_cf_token || { migrate_result FAIL "无法加载 Token"; exit 1; }

if [[ "${CONFIRM_ROLLBACK:-}" != "YES" ]]; then
  cat <<EOF
回滚将：
  1) 删除 erp.zzjt.net / zz.zzjt.net 当前 A（${NEW_IP}）
  2) 重建 CNAME → 原隧道主机名，proxied=true（橙云保持）

  erp → ${ERP_ROLLBACK_CONTENT}
  zz  → ${ZZ_ROLLBACK_CONTENT}

执行前请确认新 VPS 上 cloudflared / cloudflared-zz-seal 仍可用；
旧机隧道勿抢流量。

用法：
  CONFIRM_ROLLBACK=YES bash $0
EOF
  migrate_result NEED_INPUT "未设置 CONFIRM_ROLLBACK=YES"
  exit 2
fi

delete_a_for() {
  local name="$1"
  local fallback_id="${2:-}"
  local resp ids id
  resp="$(cf_api GET "/zones/${ZZJT_ZONE_ID}/dns_records?name=${name}&type=A")"
  if ! echo "$resp" | jq -e '.success == true' >/dev/null 2>&1; then
    echo "$resp" | jq .
    return 1
  fi
  ids="$(echo "$resp" | jq -r '.result[].id')"
  if [[ -z "$ids" && -n "$fallback_id" ]]; then
    ids="$fallback_id"
  fi
  if [[ -z "$ids" ]]; then
    echo "WARN: ${name} 无 A 记录可删"
    return 0
  fi
  while read -r id; do
    [[ -z "$id" ]] && continue
    echo "删除 A ${name} id=$id"
    del="$(cf_api DELETE "/zones/${ZZJT_ZONE_ID}/dns_records/${id}")"
    echo "$del" | jq '{success, id: .result.id}'
    echo "$del" | jq -e '.success == true' >/dev/null || return 1
  done <<<"$ids"
}

create_cname() {
  local name="$1"
  local content="$2"
  local body
  body="$(jq -n --arg name "$name" --arg content "$content" \
    '{type:"CNAME", name:$name, content:$content, proxied:true, ttl:1}')"
  echo "创建 CNAME ${name} → ${content} (proxied=true)"
  local resp
  resp="$(cf_api POST "/zones/${ZZJT_ZONE_ID}/dns_records" --data "$body")"
  echo "$resp" | jq '{success, type: .result.type, content: .result.content, proxied: .result.proxied, id: .result.id}'
  echo "$resp" | jq -e '.success == true' >/dev/null
}

echo "==> 回滚 erp/zz → 隧道 CNAME"
delete_a_for "erp.zzjt.net" "$ERP_A_RECORD_ID"
delete_a_for "zz.zzjt.net" "$ZZ_A_RECORD_ID"
create_cname "erp.zzjt.net" "$ERP_ROLLBACK_CONTENT"
create_cname "zz.zzjt.net" "$ZZ_ROLLBACK_CONTENT"

echo
echo "==> 复查面板"
for name in erp.zzjt.net zz.zzjt.net; do
  cf_api GET "/zones/${ZZJT_ZONE_ID}/dns_records?name=${name}" \
    | jq -r '.result[] | "\(.name) type=\(.type) content=\(.content) proxied=\(.proxied)"'
done

echo
echo "请手机打开 https://erp.zzjt.net 与 https://zz.zzjt.net 确认恢复。"
migrate_result OK
