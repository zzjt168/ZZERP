"""模拟进销存污染数据：打标 → 全链路测 → 一键清干净。

标记 SSOT：
  - 备注含 ``[ZEZONG_SIM]``
  - 往来名以 ``SIM-`` 开头
  - 货号以 ``SIM-`` 开头
  - 商品 note / 往来 note 含同一标记

用法：
  PYTHONPATH=. python -m zezong.sim_pollution catalog       # 列出真实功能数（不是上万）
  PYTHONPATH=. python -m zezong.sim_pollution deep          # 细枝末节深测（默认测完硬删）
  PYTHONPATH=. python -m zezong.sim_pollution sandbox       # 主路径沙箱（默认测完硬删）
  PYTHONPATH=. python -m zezong.sim_pollution sandbox --keep # 保留污染供人工抽查
  PYTHONPATH=. python -m zezong.sim_pollution purge         # 只清污染
  PYTHONPATH=. python -m zezong.sim_pollution list          # 列出污染
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_rbac import can_write_doc, has_perm
from .erp_store import ErpStore

TAG = "[ZEZONG_SIM]"
PARTNER_PREFIX = "SIM-"
SKU_PREFIX = "SIM-"
DEFAULT_USER = "张正博"


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("hub") or cfg.get("data_hub") or "")).expanduser()


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _tagged(text: str) -> str:
    t = (text or "").strip()
    return f"{TAG} {t}".strip() if TAG not in t else t


def assert_operator(user: str) -> None:
    """模拟账号必须能开主路径单据（老板岗）。"""
    need = [
        "erp.sales.write",
        "erp.sales.ship",
        "erp.sales.return",
        "erp.purchase.write",
        "erp.purchase.receive",
        "erp.finance.write",
        "erp.inventory.write",
        "erp.products.write",
    ]
    missing = [p for p in need if not has_perm(user, p)]
    if missing:
        raise RuntimeError(f"{user} 缺权限: {', '.join(missing)}")
    for dtype in ("so", "outbound", "inbound", "receipt", "sales_return", "payment"):
        if not can_write_doc(user, dtype):
            raise RuntimeError(f"{user} 不能开 {dtype}")


def _pollution_name_prefixes() -> tuple[str, ...]:
    """当前前缀 + 历史 SIM/TRIAL，避免试用周残留分类扫不干净。"""
    prefs = {PARTNER_PREFIX, SKU_PREFIX, "SIM-", "TRIAL-"}
    return tuple(p for p in prefs if p)


def _pollution_tags() -> tuple[str, ...]:
    tags = {TAG, "[ZEZONG_SIM]", "[ZEZONG_TRIAL]"}
    return tuple(t for t in tags if t)


def list_pollution_categories(store: ErpStore) -> list[dict[str, Any]]:
    """商品分类里的 SIM-/TRIAL- 污染行。"""
    from .goods_store import GoodsStore

    goods = GoodsStore(store.cfg if getattr(store, "cfg", None) else None)
    prefs = _pollution_name_prefixes()
    tags = _pollution_tags()
    out: list[dict[str, Any]] = []
    for c in goods.list_categories():
        name = str(c.get("name") or "")
        if any(name.startswith(p) for p in prefs) or any(t in name for t in tags):
            out.append({"id": c.get("id"), "name": name, "parent_id": c.get("parent_id")})
    return out


def purge_pollution_categories(store: ErpStore) -> dict[str, int]:
    """硬删污染商品分类，并清空商品上指向这些分类的字段。"""
    from .goods_store import GoodsStore

    goods = GoodsStore(store.cfg if getattr(store, "cfg", None) else None)
    prefs = _pollution_name_prefixes()
    tags = _pollution_tags()
    deleted = 0
    cleared_products = 0
    with goods._conn() as con:  # noqa: SLF001
        for p in prefs:
            deleted += con.execute(
                "DELETE FROM product_categories WHERE name LIKE ?", (f"{p}%",)
            ).rowcount
            cleared_products += con.execute(
                "UPDATE products SET category='', category_id=NULL WHERE category LIKE ?",
                (f"{p}%",),
            ).rowcount
        for t in tags:
            deleted += con.execute(
                "DELETE FROM product_categories WHERE name LIKE ?", (f"%{t}%",)
            ).rowcount
            cleared_products += con.execute(
                "UPDATE products SET category='', category_id=NULL WHERE IFNULL(category,'') LIKE ?",
                (f"%{t}%",),
            ).rowcount
    return {"categories": int(deleted), "product_category_cleared": int(cleared_products)}


def list_pollution(store: ErpStore) -> dict[str, Any]:
    prefs = _pollution_name_prefixes()
    tags = _pollution_tags()
    # 单据/商品/往来：当前标 + 历史标都扫，避免试用周残留
    doc_like_remark = " OR ".join(["remark LIKE ?"] * len(tags))
    doc_like_partner = " OR ".join(["partner_name LIKE ?"] * len(prefs))
    doc_like_by = " OR ".join(["IFNULL(created_by,'') LIKE ?"] * len(tags))
    prod_like_sku = " OR ".join(["sku LIKE ?"] * len(prefs))
    prod_like_note = " OR ".join(["IFNULL(note,'') LIKE ?"] * len(tags))
    part_like_name = " OR ".join(["name LIKE ?"] * len(prefs))
    part_like_note = " OR ".join(["IFNULL(note,'') LIKE ?"] * len(tags))

    with store._conn() as con:  # noqa: SLF001
        docs = [
            dict(r)
            for r in con.execute(
                f"""
                SELECT id, doc_no, doc_type, status, partner_name, total_amt, remark, created_by, created_at
                FROM documents
                WHERE ({doc_like_remark})
                   OR ({doc_like_partner})
                   OR ({doc_like_by})
                ORDER BY id DESC
                """,
                tuple(f"%{t}%" for t in tags)
                + tuple(f"{p}%" for p in prefs)
                + tuple(f"%{t}%" for t in tags),
            ).fetchall()
        ]
        products = [
            dict(r)
            for r in con.execute(
                f"""
                SELECT id, sku, name, note FROM products
                WHERE ({prod_like_sku}) OR ({prod_like_note})
                ORDER BY id DESC
                """,
                tuple(f"{p}%" for p in prefs) + tuple(f"%{t}%" for t in tags),
            ).fetchall()
        ]
        partners = [
            dict(r)
            for r in con.execute(
                f"""
                SELECT id, kind, name, note FROM partners
                WHERE ({part_like_name}) OR ({part_like_note})
                ORDER BY id DESC
                """,
                tuple(f"{p}%" for p in prefs) + tuple(f"%{t}%" for t in tags),
            ).fetchall()
        ]
    categories = list_pollution_categories(store)
    return {
        "ok": True,
        "tag": TAG,
        "docs": docs,
        "products": products,
        "partners": partners,
        "categories": categories,
        "counts": {
            "docs": len(docs),
            "products": len(products),
            "partners": len(partners),
            "categories": len(categories),
        },
    }


def purge_pollution(store: ErpStore, *, user: str = DEFAULT_USER, hard: bool = True) -> dict[str, Any]:
    """先作废反冲库存，再硬删单据/商品/往来（仅污染标记范围）。"""
    snap = list_pollution(store)
    doc_ids = [int(d["id"]) for d in snap["docs"]]
    voided: list[str] = []
    void_err: list[str] = []
    # 先作废已过账（反冲库存/资金），顺序：退货/收款类 → 出库 → 入库 → 订单
    order_rank = {
        "sales_return": 0,
        "purchase_return": 0,
        "receipt": 1,
        "payment": 1,
        "other_income": 1,
        "other_expense": 1,
        "voucher": 1,
        "transfer": 1,
        "acct_adjust": 1,
        "outbound": 2,
        "other_out": 2,
        "inbound": 3,
        "other_in": 3,
        "stock_adjust": 3,
        "stock_transfer": 3,
        "stock_check": 3,
        "so": 4,
        "po": 4,
    }
    docs_sorted = sorted(
        snap["docs"],
        key=lambda d: (order_rank.get(str(d.get("doc_type") or ""), 9), -int(d["id"])),
    )
    for d in docs_sorted:
        if d.get("status") == "void":
            continue
        try:
            store.void_document(int(d["id"]), user=user)
            voided.append(str(d.get("doc_no") or d["id"]))
        except Exception as e:  # noqa: BLE001
            void_err.append(f"{d.get('doc_no')}: {e}"[:160])

    deleted = {
        "documents": 0,
        "lines": 0,
        "moves": 0,
        "products": 0,
        "partners": 0,
        "inventory": 0,
        "categories": 0,
        "product_category_cleared": 0,
    }
    prefs = _pollution_name_prefixes()
    if hard and (doc_ids or snap["products"] or snap["partners"] or snap.get("categories")):
        with store._conn() as con:  # noqa: SLF001
            if doc_ids:
                ph = ",".join("?" for _ in doc_ids)
                deleted["lines"] = con.execute(
                    f"DELETE FROM document_lines WHERE document_id IN ({ph})", doc_ids
                ).rowcount
                deleted["moves"] = con.execute(
                    f"DELETE FROM stock_moves WHERE document_id IN ({ph})", doc_ids
                ).rowcount
                deleted["documents"] = con.execute(
                    f"DELETE FROM documents WHERE id IN ({ph})", doc_ids
                ).rowcount
            pids = [int(p["id"]) for p in snap["products"]]
            if pids:
                ph = ",".join("?" for _ in pids)
                deleted["inventory"] = con.execute(
                    f"DELETE FROM inventory WHERE product_id IN ({ph})", pids
                ).rowcount
                deleted["products"] = con.execute(
                    f"DELETE FROM products WHERE id IN ({ph})", pids
                ).rowcount
            for p in snap["partners"]:
                pid = int(p["id"])
                still = con.execute(
                    "SELECT COUNT(*) c FROM documents WHERE partner_id=?", (pid,)
                ).fetchone()["c"]
                if int(still or 0) == 0:
                    con.execute("DELETE FROM partners WHERE id=?", (pid,))
                    deleted["partners"] += 1

        # 仓库档案里的 SIM-/TRIAL- 名（settings JSON）一并摘掉
        try:
            configured = store.get_setting("warehouses", []) or []
            kept: list[Any] = []
            removed_wh = 0
            for w in configured:
                name = w.get("name") if isinstance(w, dict) else str(w)
                if any(str(name or "").startswith(p) for p in prefs):
                    removed_wh += 1
                    continue
                kept.append(w)
            if removed_wh:
                store.set_setting("warehouses", kept)
                deleted["warehouses"] = removed_wh
        except Exception:  # noqa: BLE001
            pass

    # 商品分类：试用周 deep(clean=False) 会留下 TRIAL-分类-*，必须在任何 purge 路径清掉
    if hard:
        cat_del = purge_pollution_categories(store)
        deleted["categories"] = cat_del.get("categories", 0)
        deleted["product_category_cleared"] = cat_del.get("product_category_cleared", 0)

    left = list_pollution(store)
    clean_ok = (
        left["counts"]["docs"] == 0
        and left["counts"]["products"] == 0
        and left["counts"].get("categories", 0) == 0
    )
    return {
        "ok": clean_ok,
        "tag": TAG,
        "voided": voided,
        "void_errors": void_err,
        "hard": hard,
        "deleted": deleted,
        "remaining": left["counts"],
        "at": datetime.now().isoformat(timespec="seconds"),
        "boss_line": (
            "模拟污染已清干净，账套可放心当正式 ERP 用"
            if clean_ok
            else "还有残留污染，请再跑 purge 或人工核对 remaining"
        ),
    }


def _stock_at(store: ErpStore, sku: str, warehouse: str) -> float:
    with store._conn() as con:  # noqa: SLF001
        row = con.execute(
            """
            SELECT COALESCE(i.qty,0) q FROM products p
            LEFT JOIN inventory i ON i.product_id=p.id AND i.warehouse=?
            WHERE p.sku=?
            """,
            (warehouse, sku),
        ).fetchone()
        return float(row["q"] if row else 0)


def _retouch_remark(store: ErpStore, doc_id: int, text: str) -> None:
    with store._conn() as con:  # noqa: SLF001
        con.execute("UPDATE documents SET remark=? WHERE id=?", (_tagged(text), int(doc_id)))


def _mk_line(sku: str, name: str, qty: float, price: float, **extra: Any) -> dict[str, Any]:
    ln = {"sku": sku, "product_name": name, "qty": qty, "price": price}
    ln.update(extra)
    return ln


def run_sandbox(
    cfg: dict[str, Any] | None = None,
    *,
    user: str = DEFAULT_USER,
    clean: bool = True,
) -> dict[str, Any]:
    """张正博沙箱：进销存/仓存/财务各环节逐项测，默认测完硬删污染。"""
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    assert_operator(user)
    stamp = _stamp()
    sku = f"{SKU_PREFIX}{stamp}"
    name = f"沙箱商品-{stamp}"
    cust = f"{PARTNER_PREFIX}客户-{stamp}"
    supp = f"{PARTNER_PREFIX}供应商-{stamp}"
    wh_a = "默认仓"
    wh_b = f"{PARTNER_PREFIX}仓B-{stamp}"
    steps: list[dict[str, Any]] = []
    docs: dict[str, str] = {}

    def step(name_s: str, ok: bool, detail: str = "") -> None:
        steps.append({"name": name_s, "ok": bool(ok), "detail": detail})

    def try_step(name_s: str, fn) -> Any:  # noqa: ANN001
        try:
            val = fn()
            step(name_s, True, str(val)[:120] if val is not None else "OK")
            return val
        except Exception as e:  # noqa: BLE001
            step(name_s, False, str(e)[:200])
            return None

    # —— 准备 ——
    store.upsert_product(sku, name, unit="PCS", cost=5, price=20)
    with store._conn() as con:  # noqa: SLF001
        con.execute("UPDATE products SET note=? WHERE sku=?", (_tagged(name), sku))
    store.upsert_partner(cust, kind="customer", contact="沙箱", note=_tagged("客户"))
    store.upsert_partner(supp, kind="supplier", contact="沙箱", note=_tagged("供应商"))
    store.add_warehouse(wh_b)
    step("准备商品往来仓库", True, f"{sku} / {cust} / {supp} / {wh_b}")

    # —— 采购：进货订单 → 转进货单 ——
    po = try_step(
        "进货订单草稿",
        lambda: store.create_document(
            "po",
            partner_name=supp,
            warehouse=wh_a,
            created_by=user,
            remark=_tagged(f"进货订单 {stamp}"),
            lines=[_mk_line(sku, name, 20, 5)],
        ),
    )
    if po:
        docs["po"] = str(po.get("doc_no") or "")
        try_step("进货订单过账", lambda: store.confirm_document(int(po["id"]), user=user))
        inbound = try_step("进货订单转进货入库", lambda: store.convert_order_to_bill(int(po["id"]), user=user))
        if inbound:
            docs["inbound"] = str(inbound.get("doc_no") or "")
            _retouch_remark(store, int(inbound["id"]), f"进货入库 {stamp}")
            step("入库后库存≥20", _stock_at(store, sku, wh_a) >= 19.99, f"qty={_stock_at(store, sku, wh_a)}")

    # —— 进货退货 ——
    pret = try_step(
        "进货退货过账",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "purchase_return",
                    partner_name=supp,
                    warehouse=wh_a,
                    created_by=user,
                    remark=_tagged(f"进货退货 {stamp}"),
                    lines=[_mk_line(sku, name, 2, 5)],
                )["id"]
            ),
            user=user,
        ),
    )
    if pret:
        docs["purchase_return"] = str(pret.get("doc_no") or "")

    # —— 其它入/出 ——
    oin = try_step(
        "其他入库过账",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "other_in",
                    partner_name=supp,
                    warehouse=wh_a,
                    created_by=user,
                    remark=_tagged(f"其他入库 {stamp}"),
                    lines=[_mk_line(sku, name, 3, 0)],
                )["id"]
            ),
            user=user,
        ),
    )
    if oin:
        docs["other_in"] = str(oin.get("doc_no") or "")
    oout = try_step(
        "其他出库过账",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "other_out",
                    partner_name=cust,
                    warehouse=wh_a,
                    created_by=user,
                    remark=_tagged(f"其他出库 {stamp}"),
                    lines=[_mk_line(sku, name, 1, 0)],
                )["id"]
            ),
            user=user,
        ),
    )
    if oout:
        docs["other_out"] = str(oout.get("doc_no") or "")

    # —— 库存调整 / 移仓 / 盘点 ——
    adj = try_step(
        "库存调整过账(+5)",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "stock_adjust",
                    partner_name=supp,
                    warehouse=wh_a,
                    created_by=user,
                    remark=_tagged(f"库存调整 {stamp}"),
                    lines=[_mk_line(sku, name, 5, 0)],
                )["id"]
            ),
            user=user,
        ),
    )
    if adj:
        docs["stock_adjust"] = str(adj.get("doc_no") or "")
    qa_before_tr = _stock_at(store, sku, wh_a)
    tr = try_step(
        "移仓过账(A→B 4件)",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "stock_transfer",
                    partner_name=supp,
                    warehouse=wh_a,
                    warehouse_to=wh_b,
                    created_by=user,
                    remark=_tagged(f"移仓 {stamp}"),
                    lines=[_mk_line(sku, name, 4, 0)],
                )["id"]
            ),
            user=user,
        ),
    )
    if tr:
        docs["stock_transfer"] = str(tr.get("doc_no") or "")
        qa = _stock_at(store, sku, wh_a)
        qb = _stock_at(store, sku, wh_b)
        step("移仓后库存", abs(qa - (qa_before_tr - 4)) < 0.01 and abs(qb - 4) < 0.01, f"A={qa} B={qb}")

    qb_book = _stock_at(store, sku, wh_b)
    ck = try_step(
        "盘点过账(B仓实盘+1)",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "stock_check",
                    partner_name=supp,
                    warehouse=wh_b,
                    created_by=user,
                    remark=_tagged(f"盘点 {stamp}"),
                    lines=[_mk_line(sku, name, qb_book + 1, 0, book_qty=qb_book)],
                )["id"]
            ),
            user=user,
        ),
    )
    if ck:
        docs["stock_check"] = str(ck.get("doc_no") or "")
        step("盘点后B仓", abs(_stock_at(store, sku, wh_b) - (qb_book + 1)) < 0.01, f"B={_stock_at(store, sku, wh_b)}")

    # —— 销售：销订过账占可用 → 转出库 ——
    so = try_step(
        "销售订单草稿",
        lambda: store.create_document(
            "so",
            partner_name=cust,
            warehouse=wh_a,
            created_by=user,
            remark=_tagged(f"销订 {stamp}"),
            lines=[_mk_line(sku, name, 5, 20)],
        ),
    )
    if so:
        docs["so"] = str(so.get("doc_no") or "")
        so_c = try_step("销售订单过账(占可用)", lambda: store.confirm_document(int(so["id"]), user=user))
        if so_c:
            # 占用应为 5（尚未出库）
            inv = [
                r
                for r in store.inventory_rows()
                if r.get("sku") == sku and (r.get("warehouse") or wh_a) == wh_a
            ]
            res = float(inv[0].get("reserved_qty") or 0) if inv else -1
            step("订单占用=5", abs(res - 5) < 0.01, f"reserved={res}")
        outbound = try_step("销订转销售出库", lambda: store.convert_order_to_bill(int(so["id"]), user=user))
        if outbound:
            docs["outbound"] = str(outbound.get("doc_no") or "")
            _retouch_remark(store, int(outbound["id"]), f"出库 {stamp}")
            inv2 = [
                r
                for r in store.inventory_rows()
                if r.get("sku") == sku and (r.get("warehouse") or wh_a) == wh_a
            ]
            res2 = float(inv2[0].get("reserved_qty") or 0) if inv2 else -1
            step("出库后占用≈0", res2 < 0.01, f"reserved={res2}")

    # —— 收付款 / 退货退款 ——
    receipt = try_step(
        "收款过账",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "receipt",
                    partner_name=cust,
                    created_by=user,
                    total_amt_override=100,
                    remark=_tagged(f"收款 {stamp}"),
                )["id"]
            ),
            user=user,
        ),
    )
    if receipt:
        docs["receipt"] = str(receipt.get("doc_no") or "")
    pay = try_step(
        "付款过账(供应商)",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "payment",
                    partner_name=supp,
                    created_by=user,
                    total_amt_override=40,
                    remark=_tagged(f"付款 {stamp}"),
                )["id"]
            ),
            user=user,
        ),
    )
    if pay:
        docs["payment"] = str(pay.get("doc_no") or "")
    sret = try_step(
        "销售退货过账",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "sales_return",
                    partner_name=cust,
                    warehouse=wh_a,
                    created_by=user,
                    remark=_tagged(f"销退 {stamp}"),
                    lines=[_mk_line(sku, name, 1, 20)],
                )["id"]
            ),
            user=user,
        ),
    )
    if sret:
        docs["sales_return"] = str(sret.get("doc_no") or "")
    refund = try_step(
        "退款过账(付款单)",
        lambda: store.confirm_document(
            int(
                store.create_document(
                    "payment",
                    partner_name=cust,
                    created_by=user,
                    total_amt_override=20,
                    remark=_tagged(f"退款 {stamp}"),
                )["id"]
            ),
            user=user,
        ),
    )
    if refund:
        docs["refund"] = str(refund.get("doc_no") or "")

    # —— 费用 / 收入 / 凭证 / 转账 / 账户调整 ——
    for dtype, title, amt in (
        ("other_expense", "其他费用", 12),
        ("other_income", "其他收入", 8),
        ("voucher", "会计凭证", 1),
        ("transfer", "账户转账", 5),
        ("acct_adjust", "账户调整", 3),
    ):
        d = try_step(
            f"{title}过账",
            lambda dtype=dtype, title=title, amt=amt: store.confirm_document(
                int(
                    store.create_document(
                        dtype,
                        partner_name=cust if dtype != "payment" else supp,
                        created_by=user,
                        total_amt_override=amt,
                        remark=_tagged(f"{title} {stamp}"),
                    )["id"]
                ),
                user=user,
            ),
        )
        if d:
            docs[dtype] = str(d.get("doc_no") or "")

    # —— 报表/对账不炸 ——
    try_step("客户对账可读", lambda: f"rows={len(store.partner_balances('customer'))}")
    try_step("供应商对账可读", lambda: f"rows={len(store.partner_balances('supplier'))}")
    try_step("利润表可读", lambda: (store.finance_statements("pl") or {}).get("ok", True))
    try_step("库存分布可读", lambda: f"rows={len((store.warehouse_summary() or {}).get('rows') or [])}")

    # —— 草稿作废 ——
    draft = try_step(
        "草稿费用可作废",
        lambda: store.void_document(
            int(
                store.create_document(
                    "other_expense",
                    partner_name=cust,
                    created_by=user,
                    total_amt_override=1,
                    remark=_tagged(f"草稿作废 {stamp}"),
                )["id"]
            ),
            user=user,
        ),
    )
    if draft:
        docs["void_draft"] = str(draft.get("doc_no") or "")
        step("作废状态", draft.get("status") == "void", str(draft.get("status")))

    ok = all(s["ok"] for s in steps)
    result: dict[str, Any] = {
        "ok": ok,
        "mode": "sandbox",
        "tag": TAG,
        "user": user,
        "stamp": stamp,
        "sku": sku,
        "customer": cust,
        "supplier": supp,
        "warehouse_b": wh_b,
        "stock_a": _stock_at(store, sku, wh_a),
        "stock_b": _stock_at(store, sku, wh_b),
        "docs": docs,
        "steps": steps,
        "pass": sum(1 for s in steps if s["ok"]),
        "total": len(steps),
        "failed": [s for s in steps if not s["ok"]],
        "at": datetime.now().isoformat(timespec="seconds"),
        "boss_line": (
            f"沙箱 {sum(1 for s in steps if s['ok'])}/{len(steps)} 全绿，各环节可干活"
            if ok
            else f"沙箱有红项 {sum(1 for s in steps if not s['ok'])} 个，先修再推进停租"
        ),
    }

    if clean:
        purge = purge_pollution(store, user=user, hard=True)
        result["purge"] = purge
        result["cleaned"] = bool(purge.get("ok"))
        if ok and purge.get("ok"):
            result["boss_line"] = f"沙箱 {result['pass']}/{result['total']} 全绿且污染已清干净"
        elif purge.get("ok"):
            result["boss_line"] = result["boss_line"] + "；污染已清"

    hub = _hub(cfg)
    if hub and hub.exists():
        out_path = hub / "_系统" / "sim_sandbox_latest.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["path"] = str(out_path)
    return result


def run_sim(
    cfg: dict[str, Any] | None = None,
    *,
    user: str = DEFAULT_USER,
    clean: bool = False,
) -> dict[str, Any]:
    """兼容旧入口：默认跑完整沙箱（与 sandbox 相同）。"""
    return run_sandbox(cfg, user=user, clean=clean)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="泽众模拟污染：清单 / 深测 / 沙箱 / 清除")
    ap.add_argument(
        "cmd",
        choices=("catalog", "deep", "run", "sandbox", "purge", "list"),
        help="catalog|deep|run|sandbox|purge|list",
    )
    ap.add_argument("--user", default=DEFAULT_USER, help="默认张正博")
    ap.add_argument("--clean", action="store_true", help="跑完立刻硬删污染（sandbox/deep 默认清）")
    ap.add_argument("--keep", action="store_true", help="sandbox/deep 保留污染不删（人工抽查用）")
    ap.add_argument("--keep-void", action="store_true", help="purge 只作废不作硬删")
    args = ap.parse_args(argv)
    cfg = load_config()
    store = ErpStore(cfg)
    if args.cmd == "catalog":
        from .feature_deep_test import build_catalog, write_catalog_md

        r = build_catalog()
        write_catalog_md(r)
    elif args.cmd == "deep":
        from .feature_deep_test import run_deep

        r = run_deep(cfg, user=args.user, clean=not args.keep)
    elif args.cmd == "list":
        r = list_pollution(store)
    elif args.cmd == "purge":
        r = purge_pollution(store, user=args.user, hard=not args.keep_void)
    elif args.cmd == "sandbox":
        r = run_sandbox(cfg, user=args.user, clean=not args.keep)
    else:
        # run：短链路兼容；加 --clean 才清
        r = run_sandbox(cfg, user=args.user, clean=bool(args.clean))
    print(json.dumps(r, ensure_ascii=False, indent=2))
    raise SystemExit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
