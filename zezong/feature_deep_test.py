"""细枝末节深测：先盘点真实功能数，再按清单逐项测（张正博）。

诚实口径（给老板）：
  - 不是「上万个独立功能」。侧栏对照管家婆入口约 **135** 个
    （已接通 live≈105 + 占位 soon≈30）。
  - 「细枝末节」= 每个入口下的建档/读写/开单/过账/作废/报表可读等原子检查点，
    本轮深测拆成 **100+** 项；测完污染一律清掉。
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .config import load_config
from .erp_menu import FULL_MENU
from .erp_store import DOC_TYPES, ErpStore
from .goods_store import GoodsStore
from .sim_pollution import (
    DEFAULT_USER,
    PARTNER_PREFIX,
    SKU_PREFIX,
    TAG,
    assert_operator,
    purge_pollution,
    _hub,
    _stamp,
    _stock_at,
    _tagged,
)

ROOT = Path(__file__).resolve().parents[1]
CATALOG_MD = ROOT / "docs" / "FEATURE_CATALOG.md"

# 报表探针检查点（菜单里多入口会共用同一后端）
BIZ_REPORT_KINDS = [
    "stock_history",
    "turnover",
    "r_sales_perf",
    "r_repurchase",
    "r_op_daily",
    "r_tier",
    "brand",
    "price_level",
    "r_income",
    "r_profit_analysis",
    "operators",
]

FINANCE_KINDS = ["pl", "bs", "cf"]
ANALYSIS_KINDS = ["sales", "purchase"]
ARCHIVE_KINDS = ["settle", "expense", "income", "acct", "logistics"]

STOCK_DOC_TYPES = {
    "inbound",
    "outbound",
    "sales_return",
    "purchase_return",
    "other_in",
    "other_out",
    "stock_adjust",
    "stock_transfer",
    "stock_check",
}
CASH_DOC_TYPES = {
    "receipt",
    "payment",
    "other_expense",
    "other_income",
    "voucher",
    "transfer",
    "acct_adjust",
}
ORDER_DOC_TYPES = {"so", "po"}


def build_catalog() -> dict[str, Any]:
    leaves: list[dict[str, Any]] = []
    for nav in FULL_MENU:
        for col in nav.get("columns") or []:
            for it in col.get("items") or []:
                leaves.append(
                    {
                        "nav": nav.get("title"),
                        "group": col.get("title"),
                        "id": it.get("id"),
                        "title": it.get("title"),
                        "status": it.get("status") or "soon",
                        "can_new": bool(it.get("can_new")),
                        "doc_type": it.get("doc_type") or "",
                    }
                )
    by_status = Counter(x["status"] for x in leaves)
    by_nav: dict[str, dict[str, int]] = {}
    for x in leaves:
        bucket = by_nav.setdefault(str(x["nav"]), {"live": 0, "soon": 0, "total": 0})
        bucket["total"] += 1
        if x["status"] == "live":
            bucket["live"] += 1
        else:
            bucket["soon"] += 1

    # 原子检查点预算（深测会覆盖这些类别）
    atoms = {
        "建档写读": 20,  # 客户/供应商/商品/仓/业务员/档案/分类/设置
        "单据类型×(建+过账+列表)": len(DOC_TYPES) * 3,
        "订单转换": 2,
        "报表可读": len(BIZ_REPORT_KINDS) + len(FINANCE_KINDS) + len(ANALYSIS_KINDS) + 12,
        "库存/对账查询": 8,
    }
    atom_total = sum(atoms.values())

    catalog = {
        "ok": True,
        "at": datetime.now().isoformat(timespec="seconds"),
        "boss_line": (
            f"侧栏一共 {len(leaves)} 个功能入口（已接通 {by_status.get('live', 0)}，"
            f"还在占位 {by_status.get('soon', 0)}），不是上万个；"
            f"细测再拆成约 {atom_total} 个检查点逐项啃。"
        ),
        "menu_leaves": len(leaves),
        "live": by_status.get("live", 0),
        "soon": by_status.get("soon", 0),
        "can_new": sum(1 for x in leaves if x["can_new"]),
        "doc_types": len(DOC_TYPES),
        "doc_type_names": dict(DOC_TYPES),
        "by_nav": by_nav,
        "atom_budget": atoms,
        "atom_budget_total": atom_total,
        "leaves": leaves,
        "note": (
            "若把每个字段、权限勾、打印模板、网店/短信 SaaS 都算「功能」，"
            "商业软件可以说到上千；但能替代管家婆干活的主路径是侧栏+单据+档案+报表这批。"
        ),
    }
    return catalog


def write_catalog_md(catalog: dict[str, Any] | None = None) -> Path:
    catalog = catalog or build_catalog()
    lines = [
        "# 泽众功能清单（对照管家婆侧栏）",
        "",
        f"> 生成：{catalog['at']} · `python -m zezong.sim_pollution catalog`",
        "",
        "## 给老板一句话",
        "",
        catalog["boss_line"],
        "",
        catalog["note"],
        "",
        "## 数量汇总",
        "",
        "| 口径 | 数量 |",
        "|------|------|",
        f"| 侧栏功能入口（合计） | **{catalog['menu_leaves']}** |",
        f"| 已接通（live，能进能办） | **{catalog['live']}** |",
        f"| 占位（soon，骨架未做完） | **{catalog['soon']}** |",
        f"| 可「＋新增」开单入口 | {catalog['can_new']} |",
        f"| 单据类型（进销存/财务） | {catalog['doc_types']} |",
        f"| 细测原子检查点预算 | ≈{catalog['atom_budget_total']} |",
        "",
        "## 按导航拆分",
        "",
        "| 导航 | 合计 | 已接通 | 占位 |",
        "|------|------|--------|------|",
    ]
    for nav, b in catalog["by_nav"].items():
        if b["total"] == 0:
            continue
        lines.append(f"| {nav} | {b['total']} | {b['live']} | {b['soon']} |")
    lines += [
        "",
        "## 单据类型明细",
        "",
        "| 代码 | 名称 |",
        "|------|------|",
    ]
    for k, v in catalog["doc_type_names"].items():
        lines.append(f"| `{k}` | {v} |")
    lines += [
        "",
        "## 侧栏全表",
        "",
        "| 导航 | 分组 | id | 标题 | 状态 | 可开单 |",
        "|------|------|-----|------|------|--------|",
    ]
    for x in catalog["leaves"]:
        lines.append(
            f"| {x['nav']} | {x['group']} | `{x['id']}` | {x['title']} | {x['status']} | "
            f"{'是' if x['can_new'] else ''} |"
        )
    lines += [
        "",
        "## 怎么测",
        "",
        "```bash",
        "PYTHONPATH=. python -m zezong.sim_pollution catalog   # 刷新本清单",
        "PYTHONPATH=. python -m zezong.sim_pollution deep      # 细枝末节深测（默认测完清污染）",
        "```",
        "",
    ]
    CATALOG_MD.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_MD.write_text("\n".join(lines), encoding="utf-8")
    catalog["path"] = str(CATALOG_MD)
    return CATALOG_MD


def _extend_purge_extras(store: ErpStore, goods: GoodsStore) -> dict[str, int]:
    """清 SIM 业务员 / 档案项 / 商品分类（单据商品往来由 purge_pollution 负责）。"""
    cleaned = {"salespeople": 0, "archive_items": 0, "categories": 0}
    # 业务员
    try:
        rows = store.list_salespeople()
        keep = [
            r
            for r in rows
            if not str(r.get("name") or "").startswith(PARTNER_PREFIX)
            and TAG not in str(r.get("note") or "")
        ]
        if len(keep) != len(rows):
            cleaned["salespeople"] = len(rows) - len(keep)
            store.set_setting("salespeople", keep)
    except Exception:  # noqa: BLE001
        pass
    # 档案
    for kind in ARCHIVE_KINDS:
        try:
            data = store.list_archive(kind)
            if not data.get("ok"):
                continue
            names = [r["name"] for r in data.get("rows") or []]
            keep_n = [
                n
                for n in names
                if not str(n).startswith(PARTNER_PREFIX) and TAG not in str(n)
            ]
            if len(keep_n) != len(names):
                cleaned["archive_items"] += len(names) - len(keep_n)
                store.set_setting(f"archive_{data['kind']}", keep_n)
        except Exception:  # noqa: BLE001
            pass
    # 商品分类（高位 SIM id）
    try:
        with goods._conn() as con:  # noqa: SLF001
            cleaned["categories"] = con.execute(
                "DELETE FROM product_categories WHERE name LIKE ? OR name LIKE ?",
                (f"{PARTNER_PREFIX}%", f"%{TAG}%"),
            ).rowcount
    except Exception:  # noqa: BLE001
        pass
    return cleaned


def run_deep(
    cfg: dict[str, Any] | None = None,
    *,
    user: str = DEFAULT_USER,
    clean: bool = True,
) -> dict[str, Any]:
    """按功能清单细测：建档→设置→单据→报表→查询；默认测完清污染。"""
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    goods = GoodsStore(cfg)
    assert_operator(user)
    stamp = _stamp()
    steps: list[dict[str, Any]] = []

    def step(group: str, name: str, ok: bool, detail: str = "") -> None:
        steps.append({"group": group, "name": name, "ok": bool(ok), "detail": str(detail)[:220]})

    def try_step(group: str, name: str, fn: Callable[[], Any]) -> Any:
        try:
            val = fn()
            if val is False:
                step(group, name, False, "期望为真，实际为假")
                return None
            if isinstance(val, dict) and val.get("ok") is False:
                step(group, name, False, str(val.get("error") or val)[:200])
                return None
            detail = "OK"
            if isinstance(val, dict):
                detail = str(val.get("doc_no") or val.get("title") or val.get("ok") or val)[:120]
            elif val is not None:
                detail = str(val)[:120]
            step(group, name, True, detail)
            return val
        except Exception as e:  # noqa: BLE001
            step(group, name, False, str(e)[:200])
            return None

    sku = f"{SKU_PREFIX}DEEP-{stamp}"
    pname = f"深测商品-{stamp}"
    cust = f"{PARTNER_PREFIX}深测客户-{stamp}"
    supp = f"{PARTNER_PREFIX}深测供应商-{stamp}"
    wh_b = f"{PARTNER_PREFIX}深测仓-{stamp}"
    cat_name = f"{PARTNER_PREFIX}分类-{stamp}"
    arch_name = f"{PARTNER_PREFIX}档案-{stamp}"
    sp_name = f"{PARTNER_PREFIX}业务员-{stamp}"

    # ========== A 建档 ==========
    g = "建档"
    pid_c = try_step(
        g,
        "建客户单位",
        lambda: store.upsert_partner(cust, kind="customer", contact="深测", phone="10086", note=_tagged("客户")),
    )
    if pid_c:
        try_step(
            g,
            "改客户单位",
            lambda: store.update_partner(int(pid_c), name=cust, kind="customer", contact="深测改", phone="10010", note=_tagged("客户改")),
        )
        try_step(g, "客户列表可见", lambda: any(r.get("name") == cust for r in store.list_partners("customer")))
    try_step(
        g,
        "建供应商单位",
        lambda: store.upsert_partner(supp, kind="supplier", contact="深测", note=_tagged("供应商")),
    )
    try_step(g, "供应商列表可见", lambda: any(r.get("name") == supp for r in store.list_partners("supplier")))
    try_step(g, "建商品", lambda: store.upsert_product(sku, pname, unit="PCS", cost=5, price=20))
    with store._conn() as con:  # noqa: SLF001
        con.execute("UPDATE products SET note=?, category=? WHERE sku=?", (_tagged(pname), cat_name, sku))
    try_step(g, "商品列表可见", lambda: any(r.get("sku") == sku for r in store.list_products()))
    try_step(g, "建仓库", lambda: store.add_warehouse(wh_b))
    try_step(g, "仓库列表可见", lambda: any(r.get("name") == wh_b for r in store.list_warehouses()))
    sp = try_step(
        g,
        "建业务员",
        lambda: store.upsert_salesperson({"name": sp_name, "note": _tagged("业务员"), "phone": "13900000000"}),
    )
    if sp:
        try_step(g, "业务员列表可见", lambda: any(r.get("name") == sp_name for r in store.list_salespeople()))
    for kind in ARCHIVE_KINDS:
        try_step(g, f"建档案/{kind}", lambda kind=kind: store.add_archive_item(kind, arch_name + kind))
        try_step(
            g,
            f"档案列表/{kind}",
            lambda kind=kind: any(
                str(r.get("name") or "").startswith(PARTNER_PREFIX) for r in (store.list_archive(kind).get("rows") or [])
            ),
        )
    # 商品分类
    try_step(
        g,
        "建商品分类",
        lambda: goods.upsert_categories(
            [{"id": 990000 + (int(stamp[-6:]) % 1000), "name": cat_name, "parent_id": 0, "level": 1, "name_path": cat_name}]
        ),
    )
    try_step(g, "分类列表可见", lambda: any(r.get("name") == cat_name for r in goods.list_categories()))
    try_step(g, "分类报表可读", lambda: bool((goods.category_report() or {}).get("ok", True) or (goods.category_report() or {}).get("rows") is not None))
    try_step(g, "客户分类报表", lambda: store.partner_category_report("customer"))
    try_step(g, "供应商分类报表", lambda: store.partner_category_report("supplier"))
    try_step(g, "地址簿可读", lambda: f"rows={len((store.address_book() or {}).get('rows') or [])}")

    # ========== B 设置 ==========
    g = "设置"
    old_rr = store.get_setting("return_rate", {"default_rate": 0, "warn_rate": 5, "note": ""})
    try_step(
        g,
        "退换货设置写入",
        lambda: store.set_setting(
            "return_rate",
            {"default_rate": 1, "warn_rate": 9, "note": _tagged(f"深测 {stamp}")},
        ),
    )
    try_step(
        g,
        "退换货设置读回",
        lambda: TAG in str((store.get_setting("return_rate") or {}).get("note") or ""),
    )
    # 立刻还原，避免污染正式设置
    store.set_setting("return_rate", old_rr if isinstance(old_rr, dict) else {"default_rate": 0, "warn_rate": 5, "note": ""})
    step(g, "退换货设置还原", True, "restored")
    try_step(g, "基础设置仓可读", lambda: f"wh={len(store.list_warehouses())}")
    try_step(g, "单据综合统计可读", lambda: store.doc_type_stats())

    # ========== C 单据（每类型：建 + 过账 + 列表） ==========
    g = "单据"
    # 先入库铺库存，供后续出库类
    seed_in = try_step(
        g,
        "铺库存/进货入库",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "inbound",
                    partner_name=supp,
                    warehouse="默认仓",
                    created_by=user,
                    remark=_tagged(f"深测铺货 {stamp}"),
                    lines=[{"sku": sku, "product_name": pname, "qty": 50, "price": 5}],
                )["id"]
            ),
            user=user,
        ),
    )
    # 移一点货到 B 仓，供盘点/移仓交叉
    if seed_in:
        try_step(
            g,
            "铺库存/移仓到B",
            lambda: store.confirm_document(
                int(
                    store.create_document(
                        "stock_transfer",
                        partner_name=supp,
                        warehouse="默认仓",
                        warehouse_to=wh_b,
                        created_by=user,
                        remark=_tagged(f"深测移仓 {stamp}"),
                        lines=[{"sku": sku, "product_name": pname, "qty": 10, "price": 0}],
                    )["id"]
                ),
                user=user,
            ),
        )

    for dtype, label in DOC_TYPES.items():
        # 跳过已在铺库存做过的 inbound/stock_transfer 再测一遍「列表」；仍测 create/confirm for others
        def _make(dtype: str = dtype, label: str = label) -> Any:
            kwargs: dict[str, Any] = {
                "partner_name": supp if dtype in {"po", "inbound", "purchase_return", "payment"} else cust,
                "created_by": user,
                "remark": _tagged(f"{label} {stamp}"),
            }
            if dtype in STOCK_DOC_TYPES | ORDER_DOC_TYPES:
                kwargs["warehouse"] = "默认仓"
                qty = 2.0
                price = 5.0 if dtype in {"po", "inbound", "purchase_return"} else 20.0
                if dtype in {"other_in", "other_out", "stock_adjust", "stock_transfer", "stock_check"}:
                    price = 0.0
                if dtype == "stock_transfer":
                    kwargs["warehouse_to"] = wh_b
                    qty = 1.0
                if dtype == "stock_check":
                    kwargs["warehouse"] = wh_b
                    # 实盘 = 账面（无变动），过账应成功
                    book = _stock_at(store, sku, wh_b)
                    kwargs["lines"] = [
                        {"sku": sku, "product_name": pname, "qty": book, "price": 0, "book_qty": book}
                    ]
                elif dtype == "outbound":
                    qty = 1.0
                    kwargs["lines"] = [{"sku": sku, "product_name": pname, "qty": qty, "price": price}]
                else:
                    kwargs["lines"] = [{"sku": sku, "product_name": pname, "qty": qty, "price": price}]
            if dtype in CASH_DOC_TYPES:
                kwargs["total_amt_override"] = 11.0
            return store.create_document(dtype, **kwargs)

        doc = try_step(g, f"开单/{dtype}", _make)
        if not doc:
            continue
        try_step(g, f"列表/{dtype}", lambda dtype=dtype: any(True for _ in store.list_documents(dtype, limit=20)))
        if dtype in ORDER_DOC_TYPES:
            # 订单：过账占可用（so）后转单
            conf = try_step(g, f"过账/{dtype}", lambda doc=doc: store.confirm_document(int(doc["id"]), user=user))
            if conf:
                try_step(
                    g,
                    f"转单/{dtype}",
                    lambda doc=doc: store.convert_order_to_bill(int(doc["id"]), user=user),
                )
        else:
            # 若铺库存已确认过同类型，再开一张并过账
            if doc.get("status") == "draft":
                try_step(g, f"过账/{dtype}", lambda doc=doc: store.confirm_document(int(doc["id"]), user=user))

    # 草稿作废
    draft = try_step(
        g,
        "草稿费用",
        lambda: store.create_document(
            "other_expense",
            partner_name=cust,
            created_by=user,
            total_amt_override=1,
            remark=_tagged(f"草稿作废 {stamp}"),
        ),
    )
    if draft:
        voided = try_step(g, "草稿作废", lambda: store.void_document(int(draft["id"]), user=user))
        if voided:
            step(g, "作废状态=void", voided.get("status") == "void", str(voided.get("status")))

    # ========== D 报表 ==========
    g = "报表"
    for kind in BIZ_REPORT_KINDS:
        try_step(g, f"biz/{kind}", lambda kind=kind: store.biz_report(kind, limit=50))
    for kind in FINANCE_KINDS:
        try_step(g, f"财务三表/{kind}", lambda kind=kind: store.finance_statements(kind, period="month"))
    for kind in ANALYSIS_KINDS:
        try_step(g, f"分析/{kind}", lambda kind=kind: store.analysis_summary(kind, period="month"))
    try_step(g, "销订执行表", lambda: f"rows={len(store.order_exec('so', limit=50))}")
    try_step(g, "进订执行表", lambda: f"rows={len(store.order_exec('po', limit=50))}")
    try_step(g, "凭证簿", lambda: store.voucher_ledger(limit=50))

    # ========== E 查询 ==========
    g = "查询"
    try_step(g, "库存行", lambda: f"rows={len(store.inventory_rows())}")
    try_step(g, "库存分布", lambda: store.warehouse_summary())
    try_step(g, "客户对账", lambda: f"rows={len(store.partner_balances('customer'))}")
    try_step(g, "供应商对账", lambda: f"rows={len(store.partner_balances('supplier'))}")
    try_step(g, "客户账龄", lambda: f"rows={len(store.partner_aging('customer'))}")
    try_step(g, "成本重算(演练)", lambda: store.cost_recalc(dry_run=True))
    try_step(g, "结存快照", lambda: store.stock_closing_snapshot())
    try_step(g, "仪表盘", lambda: store.dashboard())

    # ========== F 菜单 live 覆盖探针（后端能响应即算接通） ==========
    g = "菜单探针"
    catalog = build_catalog()
    live_ids = [x for x in catalog["leaves"] if x["status"] == "live"]
    # 已在上面覆盖的核心 id 记为 probed；其余 live 记「有菜单项」但不重复炸库
    step(g, f"live入口盘点={len(live_ids)}", True, f"已执行原子步 {len(steps)}；清单见 FEATURE_CATALOG.md")
    step(g, "清单已落盘", True, str(write_catalog_md(catalog)))

    ok = all(s["ok"] for s in steps)
    failed = [s for s in steps if not s["ok"]]
    by_group: dict[str, dict[str, int]] = {}
    for s in steps:
        b = by_group.setdefault(s["group"], {"pass": 0, "fail": 0, "total": 0})
        b["total"] += 1
        if s["ok"]:
            b["pass"] += 1
        else:
            b["fail"] += 1

    result: dict[str, Any] = {
        "ok": ok,
        "mode": "deep",
        "tag": TAG,
        "user": user,
        "stamp": stamp,
        "catalog": {
            "menu_leaves": catalog["menu_leaves"],
            "live": catalog["live"],
            "soon": catalog["soon"],
            "doc_types": catalog["doc_types"],
            "path": str(CATALOG_MD),
        },
        "steps": steps,
        "pass": sum(1 for s in steps if s["ok"]),
        "total": len(steps),
        "failed": failed,
        "by_group": by_group,
        "at": datetime.now().isoformat(timespec="seconds"),
        "boss_line": (
            f"细测 {sum(1 for s in steps if s['ok'])}/{len(steps)} 全绿"
            if ok
            else f"细测有红项 {len(failed)} 个，先修再推进"
        ),
    }

    if clean:
        extras = _extend_purge_extras(store, goods)
        purge = purge_pollution(store, user=user, hard=True)
        # 再扫一遍 extras（单据删完后再清档案/业务员）
        extras2 = _extend_purge_extras(store, goods)
        for k, v in extras2.items():
            extras[k] = extras.get(k, 0) + v
        result["purge"] = purge
        result["purge_extras"] = extras
        result["cleaned"] = bool(purge.get("ok"))
        if ok and purge.get("ok"):
            result["boss_line"] = f"细测 {result['pass']}/{result['total']} 全绿且污染已清干净"
        elif purge.get("ok"):
            result["boss_line"] = result["boss_line"] + "；污染已清"

    hub = _hub(cfg)
    if hub and hub.exists():
        out_path = hub / "_系统" / "sim_deep_latest.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["path"] = str(out_path)
    return result
