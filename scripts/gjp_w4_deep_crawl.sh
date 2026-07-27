#!/bin/bash
# GJP 1:1 复刻 · W4 批次深挖脚本
# 策略：20 个标签一批 → deep 抽取 → CDP 点「关闭所有页」→ 下一批
# 路径已确认 (从 _系统/crawl4ai/* 浅抓里反查)

set -e
BASE="https://web.graspishop.com/version/20260714_version9.7.54/index.html"
OUT="/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai"
PROXY="http://127.0.0.1:9674"
CDP_URL="http://127.0.0.1:9222"
mkdir -p "$OUT"

# === 第一批 6 个: 已浅抓 → deep 升级 ===
BATCH1=(
  "customer_analysis|#/customer/analysis"
  "purchase_analysis|#/purchase/analysis"
  "overdue_arap|#/overdue/inquiries"
)

# === 第二批: 老板额外指定 (需先浅抓,路由待定) ===
BATCH2_TODO=(
  "salesperson_performance|TBD"
  "repurchase_rate|TBD"
  "customer_reconciliation|TBD"
  "price_tracking|TBD"
  "customer_tiered|TBD"
)

echo "=== W4-A 第一批: 浅抓转 deep ==="
for item in "${BATCH1[@]}"; do
  name="${item%%|*}"
  route="${item##*|}"
  echo "--- deep: $name ($route) ---"
  crwl crawl "${BASE}${route}" \
    -b "browser_mode=cdp,cdp_url=${CDP_URL}" \
    -c "page_timeout=60000,delay_before_return_html=12" \
    -o md -O "$OUT/${name}_deep.md" 2>&1 | tail -3
  bytes=$(wc -c < "$OUT/${name}_deep.md" 2>/dev/null || echo 0)
  echo "  -> ${bytes} bytes"
  sleep 3
done

# === 关闭标签 (通过 CDP) ===
echo "=== 关闭所有当前 CDP 标签,准备下一批 ==="
python3 <<PY
import json, urllib.request
tabs = json.load(urllib.request.urlopen("${CDP_URL}/json"))
n = 0
for t in tabs:
    if t.get('type') == 'page' and t.get('webSocketDebuggerUrl'):
        try:
            urllib.request.urlopen(t['webSocketDebuggerUrl'].replace('ws://', 'http://').replace('/devtools/page/', '/json/close/'), b'', timeout=2)
            n += 1
        except: pass
print(f"已尝试关闭 {n} 个标签页 (浏览器会保留至少一个)")
PY

echo "=== W4 第一批 done ==="
echo ""
echo "=== TODO (待批二/三) ==="
echo "  ${BATCH2_TODO[@]}"
echo "  → 路由需先 Mano-P/手点菜单树反查,或 curl 路由 302 看响应"
