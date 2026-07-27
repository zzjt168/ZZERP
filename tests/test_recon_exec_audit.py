"""D3 对账/执行表抽查：沙箱自洽。"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong.erp_store import ErpStore
from zezong.opening_import import import_opening
from zezong.recon_exec_audit import audit_order_exec, audit_partner_balances, run_audit


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    return ErpStore({"data_hub": str(tmp_path)})


def test_partner_balance_matches_recompute(store: ErpStore):
    import_opening(
        store,
        opening_date="2026-07-01",
        batch="d3",
        stock=[{"sku": "D3-1", "name": "D3货", "warehouse": "默认仓", "qty": 50, "cost": 2}],
        ar=[{"partner": "D3客户", "amount": 1000}],
        ap=[{"partner": "D3供应商", "amount": 400}],
    )
    out = store.create_document(
        "outbound",
        partner_name="D3客户",
        warehouse="默认仓",
        lines=[{"sku": "D3-1", "product_name": "D3货", "qty": 5, "price": 20}],
        created_by="t",
    )
    store.confirm_document(int(out["id"]), user="t")
    rc = store.create_document("receipt", partner_name="D3客户", total_amt_override=200, created_by="t")
    store.confirm_document(int(rc["id"]), user="t")

    bal = audit_partner_balances(store, sample=20)
    assert bal["ok"], bal["issues"]
    row = next(x for x in store.partner_balances("customer") if x["name"] == "D3客户")
    # 1000 期初 + 100 出库 − 200 收款 = 900
    assert abs(float(row["balance"]) - 900) < 0.05


def test_order_exec_excludes_draft_bills(store: ErpStore):
    store.upsert_product("D3-2", "D3货2", cost=1, price=10)
    # 备货
    seed = store.create_document(
        "stock_adjust",
        warehouse="默认仓",
        lines=[{"sku": "D3-2", "product_name": "D3货2", "qty": 20, "price": 0}],
        created_by="t",
    )
    store.confirm_document(int(seed["id"]), user="t")
    so = store.create_document(
        "so",
        partner_name="D3客乙",
        lines=[{"sku": "D3-2", "product_name": "D3货2", "qty": 10, "price": 10}],
        created_by="t",
    )
    store.confirm_document(int(so["id"]), user="t")
    # 草稿出库（未过账）不应计入执行量
    draft_bill = store.create_document(
        "outbound",
        partner_name="D3客乙",
        warehouse="默认仓",
        ref_doc_no=so["doc_no"],
        lines=[{"sku": "D3-2", "product_name": "D3货2", "qty": 4, "price": 10}],
        created_by="t",
    )
    assert draft_bill["status"] == "draft"
    rows = store.order_exec("so", limit=20)
    row = next(x for x in rows if x["doc_no"] == so["doc_no"])
    assert float(row["fulfilled_qty"]) < 0.01
    assert int(row["bill_count"]) == 0

    # 过账后应计入
    store.confirm_document(int(draft_bill["id"]), user="t")
    rows2 = store.order_exec("so", limit=20)
    row2 = next(x for x in rows2 if x["doc_no"] == so["doc_no"])
    assert abs(float(row2["fulfilled_qty"]) - 4) < 0.01
    assert row2["exec_state"] in {"部分调用", "已完成", "已过账"}

    aud = audit_order_exec(store, limit=50)
    assert aud["ok"], aud["issues"]


def test_run_audit_sandbox_green(store: ErpStore):
    r = run_audit(store, partners=10, orders=50, save=False, repair=True)
    assert r["ok"]
    assert r["partner_balances"]["ok"]
    assert r["order_exec"]["ok"]


def test_order_exec_normalizes_extreme_historical_unit_ratio(store: ErpStore):
    order = store.create_document(
        "po",
        partner_name="多单位供应商",
        lines=[{"sku": "MULTI-1", "product_name": "端子", "qty": 20, "price": 500}],
        created_by="test",
    )
    store.confirm_document(int(order["id"]), user="test")
    bill = store.create_document(
        "inbound",
        partner_name="多单位供应商",
        ref_doc_no=order["doc_no"],
        lines=[{"sku": "MULTI-1", "product_name": "端子", "qty": 200000, "price": 0.05}],
        created_by="test",
    )
    store.confirm_document(int(bill["id"]), user="test")

    converted = store.order_converted_qty(order["doc_no"], target_type="inbound")
    assert converted["MULTI-1"] == 20
    row = next(r for r in store.order_exec("po", limit=20) if r["doc_no"] == order["doc_no"])
    assert row["fulfilled_qty"] == 20
    assert row["exec_pct"] == 100.0


def test_repair_draft_order_with_confirmed_bill(store: ErpStore):
    from zezong.recon_exec_audit import repair_draft_orders_with_bills

    store.upsert_product("D3-R", "修测", cost=1, price=10)
    seed = store.create_document(
        "stock_adjust",
        warehouse="默认仓",
        lines=[{"sku": "D3-R", "product_name": "修测", "qty": 5, "price": 0}],
        created_by="t",
    )
    store.confirm_document(int(seed["id"]), user="t")
    so = store.create_document(
        "so",
        partner_name="修测客",
        lines=[{"sku": "D3-R", "product_name": "修测", "qty": 2, "price": 10}],
        created_by="t",
    )
    store.confirm_document(int(so["id"]), user="t")
    store.convert_order_to_bill(int(so["id"]), user="t")
    # 模拟脏数据：强行改回草稿（绕过弃审）
    with store._conn() as con:
        con.execute("UPDATE documents SET status='draft', gjp_state='草稿' WHERE id=?", (int(so["id"]),))
    bad = next(x for x in store.order_exec("so", limit=20) if x["doc_no"] == so["doc_no"])
    assert bad["status"] == "draft" and float(bad["fulfilled_qty"]) > 0
    fix = repair_draft_orders_with_bills(store)
    assert fix["fixed"] >= 1
    good = next(x for x in store.order_exec("so", limit=20) if x["doc_no"] == so["doc_no"])
    assert good["status"] == "confirmed"
    aud = audit_order_exec(store, limit=50)
    assert aud["ok"], aud["issues"]
