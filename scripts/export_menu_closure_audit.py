#!/usr/bin/env python3
"""Export docs/MENU_CLOSURE_AUDIT.md from menu SSOT + openItem heuristics."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from zezong.capability_audit import menu_stats
from zezong.erp_menu import FULL_MENU

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "zezong/static/gjp_web.html").read_text(encoding="utf-8")
m = re.search(r"function openItem\(it\) \{(.*?)\n  \}", html, re.S)
body = m.group(1) if m else ""

OK_EXPLICIT = {
    "goods_list": "goods",
    "drafts": "docs:draft",
    "history": "docs:all",
    "stock_query": "stock",
    "r_stock": "stock",
    "stock_dist": "report:warehouse_summary",
    "r_dist": "report:warehouse_summary",
    "turnover": "report:turnover",
    "r_turn": "report:turnover",
    "r_transfer": "docs:stock_transfer",
    "r_other_io": "docs:other_io",
    "goods_category": "goods:category",
    "customer_list": "partners:customer",
    "supplier_list": "partners:supplier",
    "customer_category": "report:partner_cat_customer",
    "supplier_category": "report:partner_cat_supplier",
    "doc_stats": "report:doc_stats",
    "r_expense": "docs:other_expense",
    "operator": "operators",
    "salesperson": "salespeople",
    "brand": "biz-report:brand",
    "price_level": "biz-report:price_level",
    "stock_history": "biz-report",
    "r_stock_hist": "biz-report",
    "r_sales_perf": "biz-report",
    "r_repurchase": "biz-report",
    "r_op_daily": "biz-report",
    "r_tier": "biz-report",
    "r_income": "biz-report",
    "return_rate": "return_rate",
    "s_basic": "return_rate",
    "s_doc": "return_rate",
    "a_settle": "archives:settle",
    "a_expense": "archives:expense",
    "a_income": "archives:income",
    "a_acct": "archives:acct",
    "a_wh": "archives:warehouse",
    "a_logistics": "archives:logistics",
    "a_addr": "archives:address",
    "s_backup": "status:backup",
    "svc_guide": "guide",
    "s_init": "status:init",
    "customer_recon": "report:recon",
    "supplier_recon": "report:recon",
    "sales_analysis": "report:analysis",
    "purchase_analysis": "report:analysis",
    "so_exec": "report:exec",
    "po_exec": "report:exec",
    "r_so_exec": "report:exec",
    "r_po_exec": "report:exec",
    "r_po_track": "report:exec",
    "r_overdue": "report:aging",
    "r_purchase_trend": "report:analysis",
    "r_purchase_detail": "report:analysis",
    "r_sales_daily": "report:analysis",
    "r_sales_rank": "report:analysis",
    "r_sales_detail": "report:analysis",
    "r_balance": "report:finance",
    "r_pl": "report:finance",
    "r_cf": "report:finance",
    "favorites": "nav:home",
    "overview": "nav:home",
}

PARTIAL = {
    "goods_category": "分类走商品页侧栏，非独立分类档案 CRUD",
    "price_adjust": "复用库存调整单类型",
    "cost_adjust": "复用库存调整单类型",
    "batch_check": "复用盘点单类型",
    "asm_doc": "复用库存调整单类型",
    "asm_stats": "列表筛 stock_adjust，非拆装专用统计",
    "r_purchase_trend": "别名进货分析",
    "r_purchase_detail": "别名进货分析",
    "r_po_track": "别名进货订单执行",
    "r_sales_daily": "别名销售分析",
    "r_sales_rank": "别名销售分析",
    "r_sales_detail": "别名销售分析",
    "s_basic": "复用退换货率设置页",
    "s_doc": "复用退换货率设置页",
    "s_backup": "状态卡，非一键还原",
    "brand": "品牌汇总表，非品牌档案 CRUD",
    "price_level": "价格一览，非等级价策",
}

DOC_IDS = {
    "po",
    "inbound",
    "purchase_return",
    "so",
    "outbound",
    "sales_return",
    "stock_transfer",
    "stock_check",
    "stock_adjust",
    "cost_adjust",
    "other_in",
    "other_out",
    "batch_check",
    "receipt",
    "payment",
    "other_expense",
    "other_income",
    "voucher",
    "transfer",
    "acct_adjust",
    "price_adjust",
    "asm_doc",
}


def main() -> None:
    rows: list[dict] = []
    for nav in FULL_MENU:
        cols = nav.get("columns") or []
        if not cols:
            iid = nav["id"]
            st = nav.get("status", "soon")
            score = nav.get("score", True)
            if st != "live":
                cl, route, notes = "soon", "soonBody", "菜单 soon"
            elif iid in {"favorites", "overview"}:
                cl, route, notes = "ok", "home", "工作台"
            elif iid.startswith("smart") or iid == "menu_settings":
                cl, route, notes = "partial", f"smart:{nav.get('module') or iid}", "智管模块壳/页"
            else:
                cl, route, notes = "partial", iid, "无飞出子项的顶栏"
            rows.append(
                {
                    "nav": nav["id"],
                    "col": "",
                    "id": iid,
                    "title": nav["title"],
                    "status": st,
                    "route": route,
                    "closed_loop": cl,
                    "notes": notes,
                    "score": score,
                }
            )
            continue
        for col in cols:
            for it in col.get("items") or []:
                iid = it["id"]
                st = it.get("status", "soon")
                score = it.get("score", True)
                dtype = it.get("doc_type")
                if st != "live":
                    cl, route, notes = "soon", "soonBody", "菜单 soon"
                    if score is False:
                        notes += " · score=False 不刷分"
                elif iid in OK_EXPLICIT:
                    route = OK_EXPLICIT[iid]
                    if iid in PARTIAL:
                        cl, notes = "partial", PARTIAL[iid]
                    else:
                        cl, notes = "ok", "openItem 真路由 + API/列表"
                elif dtype or iid in DOC_IDS:
                    route = f"docs:{dtype or iid}"
                    if iid in PARTIAL:
                        cl, notes = "partial", PARTIAL[iid]
                    else:
                        cl, notes = "ok", "单据列表；can_new 可开草稿"
                elif f"id === '{iid}'" in body or (dtype and "it.doc_type" in body):
                    cl, route, notes = "ok", iid, "有分支"
                else:
                    cl, route, notes = "fake", "soonBody", "live 但落 soonBody"
                rows.append(
                    {
                        "nav": nav["id"],
                        "col": col["title"],
                        "id": iid,
                        "title": it["title"],
                        "status": st,
                        "route": route,
                        "closed_loop": cl,
                        "notes": notes,
                        "score": score,
                    }
                )

    c = Counter(r["closed_loop"] for r in rows)
    ms = menu_stats()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    open_items = [r for r in rows if r["closed_loop"] in {"fake", "partial"} and r["status"] == "live"]
    erp_open = [
        r
        for r in open_items
        if not str(r["nav"]).startswith("smart") and r["nav"] != "menu_settings"
    ]
    smart_open = [
        r
        for r in open_items
        if str(r["nav"]).startswith("smart") or r["nav"] == "menu_settings"
    ]

    lines = [
        "# 菜单闭环审计 MENU_CLOSURE_AUDIT",
        "",
        f"> 更新：{now} · SSOT `zezong/erp_menu.py` + `gjp_web.html#openItem`",
        "> 闭环口径：`ok`=点开有真页/真数据；`partial`=能干活但别名/复用/不完整；`fake`=标 live 却只有占位；`soon`=菜单后续。",
        "> **禁止宣称 replace_ready=100**（见 `docs/REPLACE_READY_GATE.md`）。",
        "",
        "## 摘要",
        "",
        "| 指标 | 值 |",
        "|------|-----|",
        f"| 菜单项合计 | {len(rows)} |",
        f"| closed_loop ok | {c.get('ok', 0)} |",
        f"| closed_loop partial | {c.get('partial', 0)} |",
        f"| closed_loop fake | {c.get('fake', 0)} |",
        f"| closed_loop soon | {c.get('soon', 0)} |",
        f"| menu_stats live_pct（计入分） | **{ms['live_pct']}**（live={ms['live']} soon={ms['soon']} skipped={ms['skipped']}） |",
        "",
        "## 本批已修",
        "",
        "- 档案七件套走 `panelArchives` + `/api/erp/archives/*`（含旧字符串列表自动迁移）",
        "- `openArchivePage` 固定打开 `archives` 页并加载（修了错 tab key 不显示）",
        "- `customer_category/supplier_category` → 分类汇总；`doc_stats` 真统计；`r_other_io` 入+出",
        "- SaaS 假 live 降级：`s_device/s_migrate/s_fields` → soon + score=False",
        "- `s_init/s_backup/svc_guide`：真实状态/指南页",
        "",
        "## 全表",
        "",
        "| nav | col | id | title | status | route | closed_loop | notes |",
        "|-----|-----|----|-------|--------|-------|-------------|-------|",
    ]
    for r in rows:
        notes = (r["notes"] or "").replace("|", "\\|")
        lines.append(
            f"| {r['nav']} | {r['col']} | `{r['id']}` | {r['title']} | {r['status']} | `{r['route']}` | **{r['closed_loop']}** | {notes} |"
        )

    lines += [
        "",
        "## 仍 open（优先下一轮）",
        "",
    ]
    for r in erp_open[:40]:
        lines.append(f"- `{r['id']}` {r['title']} · {r['closed_loop']} · {r['notes']}")
    if len(erp_open) > 40:
        lines.append(f"- …另有 {len(erp_open) - 40} 条 ERP partial")
    lines.append(
        f"- 智管壳 partial：{len(smart_open)} 条（销售作战/盖章/汇报等模块页，非进销存主路径）"
    )
    lines += [
        "",
        "## 闸门提醒",
        "",
        "- `replace_ready` 以 capability_audit 为准；自动化达标多为 **50**（可试用一周），员工实战一周后才谈 100。",
        "- 手机服务 `:8765` 改代码后需重启才能吃到新 API。",
        "",
    ]

    out = ROOT / "docs/MENU_CLOSURE_AUDIT.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", out)
    print("counts", dict(c))
    print("menu_stats", ms)
    print("erp_open", len(erp_open), "smart_open", len(smart_open), "fake", c.get("fake", 0))


if __name__ == "__main__":
    main()
