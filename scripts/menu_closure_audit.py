#!/usr/bin/env python3
"""左侧栏全量菜单闭环审计 → docs/MENU_CLOSURE_AUDIT.md"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from zezong.erp_menu import FULL_MENU

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "zezong/static/gjp_web.html").read_text(encoding="utf-8")
OUT = ROOT / "docs/MENU_CLOSURE_AUDIT.md"

# 已知闭环强度（人工维护 + 脚本校验路由）
STRONG = {
    "po", "inbound", "purchase_return", "so", "outbound", "sales_return",
    "receipt", "payment", "other_expense", "other_income", "voucher", "transfer", "acct_adjust",
    "stock_transfer", "stock_check", "stock_adjust", "other_in", "other_out",
    "goods_list", "stock_query", "stock_dist", "a_wh", "turnover", "r_turn",
    "r_balance", "r_pl", "r_cf",
    "customer_recon", "supplier_recon", "sales_analysis", "purchase_analysis",
    "so_exec", "po_exec", "r_so_exec", "r_po_exec", "r_po_track", "r_overdue",
    "r_purchase_trend", "r_purchase_detail", "r_sales_daily", "r_sales_rank", "r_sales_detail",
    "drafts", "history", "operator", "salesperson", "return_rate", "svc_guide",
    "brand", "price_level", "stock_history", "r_stock_hist", "r_sales_perf",
    "r_repurchase", "r_op_daily", "r_tier", "r_income", "r_expense",
    "r_transfer", "r_other_io", "r_dist", "r_stock", "quick_sale",
    "doc_stats", "customer_category", "supplier_category",
    "a_settle", "a_expense", "a_income", "a_acct", "a_logistics", "a_addr",
    "r_inbound_stats", "r_other_in_stats", "r_other_out_stats", "r_so_track",
    "r_dist_analysis", "r_partner_stats", "r_profit_analysis", "r_acct_io_old",
    "r_psi", "r_price_track", "r_customer_analysis", "asm_stats",
    "purchase_analysis", "sales_analysis", "doc_stats", "drafts", "history",
    "cost_recalc", "closing", "customer_list", "supplier_list",
    # 业务标签闭环：调价/拆装/成本/分量盘点 + 商品分类报表 + 设置枢纽
    "price_adjust", "cost_adjust", "batch_check", "asm_doc",
    "goods_category", "s_basic", "s_doc", "s_backup", "s_init",
    # 原 soon 已嫁接：财务预收预付核销 + 扩展模块
    "pre_receipt", "pre_payment", "writeoff",
    "goods_combo", "barcode_mgr", "rfid", "r_paytong", "r_share_hist", "r_gift",
    "s_device", "s_migrate", "s_fields", "svc_buy", "svc_mall", "member_levels",
    "ws_list", "ws_map", "ws_order", "ws_after", "ws_out", "ws_in",
    "sms_mass", "sms_push", "sms_sign", "sms_tpl", "sms_pkg", "sms_set", "sms_vol", "sms_detail",
}
PARTIAL = {
    # 暂无：上一轮 partial 已升 ok
}


def handled_ids() -> set[str]:
    m = re.search(r"function openItem\(it\) \{([\s\S]*?)\n  \}\n\n  async function openArchiveOrGuide", HTML)
    body = m.group(1) if m else ""
    # openItem 前可能插入了 ADDON_MENU_IDS / openAddonPage，扩大扫描窗
    m = re.search(r"const ADDON_MENU_IDS([\s\S]*?)\n  async function openSettingsHub", HTML)
    body = (body or "") + ((m.group(1) if m else "") or "")
    ids = set(re.findall(r"id === '([a-z0-9_]+)'", body))
    ids |= set(re.findall(r"'([a-z0-9_]+)'", body))
    m2 = re.search(r"it\.doc_type \|\| \[([^\]]+)\]", body)
    if m2:
        ids |= set(re.findall(r"'([a-z_]+)'", m2.group(1)))
    # ARCH_MENU = { a_settle: 'settle', ... }
    m3 = re.search(r"const ARCH_MENU = \{([\s\S]*?)\};", HTML)
    if m3:
        ids |= set(re.findall(r"(a_[a-z]+)\s*:", m3.group(1)))
    # 扩展模块显式集合
    m4 = re.search(r"const ADDON_MENU_IDS = new Set\(\[([\s\S]*?)\]\)", HTML)
    if m4:
        ids |= set(re.findall(r"'([a-z0-9_]+)'", m4.group(1)))
    return ids


def main() -> None:
    handled = handled_ids()
    rows: list[dict] = []
    for nav in FULL_MENU:
        for col in nav.get("columns") or []:
            for it in col.get("items") or []:
                iid = it["id"]
                st = it.get("status") or "soon"
                if st == "soon":
                    grade = "soon"
                elif iid in STRONG:
                    grade = "ok"
                elif iid in PARTIAL:
                    grade = "partial"
                elif iid in handled or it.get("doc_type"):
                    grade = "routed"
                else:
                    grade = "fake"
                rows.append(
                    {
                        "nav": nav["title"],
                        "col": col["title"],
                        "id": iid,
                        "title": it["title"],
                        "status": st,
                        "score": it.get("score", True),
                        "can_new": bool(it.get("can_new")),
                        "doc_type": it.get("doc_type") or "",
                        "grade": grade,
                    }
                )

    c = Counter(r["grade"] for r in rows)
    live = [r for r in rows if r["status"] == "live"]
    lines = [
        "# 左侧栏菜单闭环审计",
        "",
        f"> 生成：{datetime.now().strftime('%Y-%m-%d %H:%M')} · `python scripts/menu_closure_audit.py`",
        "",
        "## 汇总",
        "",
        f"| 等级 | 数量 | 含义 |",
        f"|------|------|------|",
        f"| ok | {c.get('ok',0)} | 真页面/真单据/真报表 |",
        f"| partial | {c.get('partial',0)} | 能进但借用别的屏或文案页 |",
        f"| routed | {c.get('routed',0)} | 有路由待人工确认强度 |",
        f"| fake | {c.get('fake',0)} | live 但点开落空 |",
        f"| soon | {c.get('soon',0)} | 骨架占位（含不计分 SaaS） |",
        "",
        f"计入分 live 项：{sum(1 for r in live if r['score'])} · 其中 ok≈{sum(1 for r in live if r['score'] and r['grade']=='ok')}",
        "",
        "## 明细",
        "",
        "| 导航 | 分组 | id | 标题 | 菜单状态 | 闭环 | 可开单 | doc_type |",
        "|------|------|-----|------|----------|------|--------|----------|",
    ]
    for r in rows:
        lines.append(
            f"| {r['nav']} | {r['col']} | `{r['id']}` | {r['title']} | {r['status']} | **{r['grade']}** | "
            f"{'是' if r['can_new'] else ''} | {r['doc_type'] or ''} |"
        )
    fake = [r for r in rows if r["grade"] == "fake"]
    lines += ["", "## 假 live（优先修）", ""]
    if not fake:
        lines.append("（无）")
    else:
        for r in fake:
            lines.append(f"- `{r['id']}` {r['nav']}/{r['title']}")
    lines += [
        "",
        "## 半接通（下一轮啃）",
        "",
    ]
    for r in rows:
        if r["grade"] == "partial":
            lines.append(f"- `{r['id']}` {r['title']}")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} grades={dict(c)}")


if __name__ == "__main__":
    main()
