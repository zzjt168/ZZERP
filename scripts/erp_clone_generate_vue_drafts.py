#!/usr/bin/env python3
"""从 page_assets 生成 Vue3+Element Plus 草稿 → erp-clone/generated/

不替代人工 Review；目标是把 status 推进到 generated，抬 Clone Accuracy。
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "erp-clone" / "page_assets"
OUT = ROOT / "erp-clone" / "generated"
INDEX = ROOT / "erp-clone" / "PAGE_INDEX.json"

# 已知 1:1 列（来自作战计划/实机收口）— 补空 headers
KNOWN_COLS = {
    "sell_bill_list": ["单据编号", "备注", "业务日期", "状态", "客户", "业务员", "实际销售数量", "实际销售金额", "操作"],
    "sell_order_list": ["单据编号", "备注", "业务日期", "状态", "客户", "业务员", "数量", "金额", "操作"],
    "purchase_bill_list": ["单据编号", "备注", "业务日期", "状态", "供应商", "业务员", "数量", "金额", "操作"],
    "purchase_order_list": ["单据编号", "备注", "业务日期", "状态", "供应商", "业务员", "数量", "金额", "操作"],
    "received_list": ["单据编号", "备注", "业务日期", "状态", "客户", "金额", "操作"],
    "payment_list": ["单据编号", "备注", "业务日期", "状态", "供应商", "金额", "操作"],
    "goods_list": ["货号", "品名", "规格", "单位", "库存", "成本", "售价", "操作"],
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def gen_vue(page_id: str, title: str, cols: list[str], buttons: list[str]) -> str:
    col_objs = ",\n    ".join(
        f"{{ prop: 'c{i}', label: {json.dumps(c, ensure_ascii=False)}, minWidth: 110 }}" for i, c in enumerate(cols)
    ) or "{ prop: 'id', label: '编号', minWidth: 120 }"
    btns = "\n      ".join(
        f'<el-button size="small">{b}</el-button>' for b in (buttons or ["查询", "新增", "导出"])[:8]
    )
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", page_id)
    return f'''<!-- AUTO-GENERATED draft · {_now()} · page_id={page_id} · Review required -->
<template>
  <div class="erp-clone-page" data-page-id="{page_id}">
    <div class="toolbar">
      {btns}
    </div>
    <el-table :data="rows" border stripe height="100%" style="width: 100%">
    {chr(10).join('  <el-table-column v-for="c in columns" :key="c.prop" :prop="c.prop" :label="c.label" :min-width="c.minWidth" show-overflow-tooltip />')}
    </el-table>
    <div class="pager">
      <el-pagination layout="total, sizes, prev, pager, next" :total="total" />
    </div>
  </div>
</template>

<script setup>
import {{ ref }} from 'vue'
const columns = ref([
    {col_objs}
])
const rows = ref([])
const total = ref(0)
</script>

<style scoped>
.erp-clone-page {{ display: flex; flex-direction: column; height: 100%; gap: 8px; padding: 8px; }}
.toolbar {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.pager {{ display: flex; justify-content: flex-end; padding: 6px 0; }}
</style>
'''


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    idx = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.is_file() else {"pages": {}}
    pages = idx.get("pages") or {}
    # priority: packaged with real skeleton or known cols
    priority = list(KNOWN_COLS.keys()) + [
        "sell_analysis_deep",
        "businessOverview",
        "workSpace",
        "salesperson_performance_deep",
    ]
    done = []
    for pid in priority:
        d = ASSETS / pid
        if not d.is_dir():
            continue
        comp = {}
        if (d / "components.json").is_file():
            comp = json.loads((d / "components.json").read_text(encoding="utf-8"))
        meta = {}
        if (d / "metadata.json").is_file():
            meta = json.loads((d / "metadata.json").read_text(encoding="utf-8"))
        cols = list(comp.get("table_headers") or []) or list(KNOWN_COLS.get(pid) or [])
        buttons = list(comp.get("buttons") or [])
        title = meta.get("title") or (pages.get(pid) or {}).get("title") or pid
        # enrich components.json if empty headers
        if not comp.get("table_headers") and cols:
            comp["table_headers"] = cols
            (d / "components.json").write_text(json.dumps(comp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        vue = gen_vue(pid, title, cols, buttons)
        outp = OUT / f"{pid}.vue"
        outp.write_text(vue, encoding="utf-8")
        if pid in pages:
            cur = pages[pid].get("status") or "pending"
            # 不降级 verified/merged
            if cur not in {"verified", "merged"}:
                pages[pid]["status"] = "generated"
            pages[pid]["generated_at"] = _now()
            pages[pid]["generated_vue"] = f"generated/{pid}.vue"
        done.append(pid)

    # also generate for first 40 packaged sell/purchase/inventory if not done
    extra = 0
    for pid, p in pages.items():
        if pid in done:
            continue
        if p.get("status") != "packaged":
            continue
        if p.get("menu") not in {"销售", "进货", "库存", "商品", "财务", "客户"}:
            continue
        d = ASSETS / pid
        if not (d / "metadata.json").is_file():
            continue
        comp = json.loads((d / "components.json").read_text(encoding="utf-8")) if (d / "components.json").is_file() else {}
        meta = json.loads((d / "metadata.json").read_text(encoding="utf-8"))
        cols = list(comp.get("table_headers") or []) or ["编号", "名称", "操作"]
        buttons = list(comp.get("buttons") or ["查询", "导出"])
        (OUT / f"{pid}.vue").write_text(gen_vue(pid, meta.get("title") or pid, cols, buttons), encoding="utf-8")
        cur = pages[pid].get("status") or "pending"
        if cur not in {"verified", "merged"}:
            pages[pid]["status"] = "generated"
        pages[pid]["generated_at"] = _now()
        pages[pid]["generated_vue"] = f"generated/{pid}.vue"
        done.append(pid)
        extra += 1
        if extra >= 40:
            break

    st = {}
    for v in pages.values():
        s = v.get("status") or "pending"
        st[s] = st.get(s, 0) + 1
    idx["pages"] = pages
    idx["stats"] = {"total": len(pages), **{k: st.get(k, 0) for k in ["pending", "captured", "packaged", "generated", "verified", "merged"]}}
    idx["updated_at"] = _now()
    INDEX.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "generated": len(done), "stats": idx["stats"], "sample": done[:12]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
