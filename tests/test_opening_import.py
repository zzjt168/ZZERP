"""期初开账验收 O1–O4（docs/OPENING_AND_COST_ACCEPTANCE.md）。"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong.erp_store import ErpStore
from zezong.opening_import import import_opening


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    return ErpStore({"data_hub": str(tmp_path)})


def _inv(store: ErpStore, sku: str, wh: str) -> dict:
    rows = [r for r in store.inventory_rows() if r.get("sku") == sku and r.get("warehouse") == wh]
    assert rows, f"no inventory {sku}@{wh}"
    return rows[0]


def test_o1_o2_opening_stock_and_arap(store: ErpStore):
    """O1 两仓期初库存；O2 应收应付余额。"""
    r = import_opening(
        store,
        opening_date="2026-07-01",
        batch="t1",
        stock=[
            {"sku": "O-SKU-1", "name": "货1", "warehouse": "仓A", "qty": 10, "cost": 5},
            {"sku": "O-SKU-1", "name": "货1", "warehouse": "仓B", "qty": 2, "cost": 5},
            {"sku": "O-SKU-2", "name": "货2", "warehouse": "仓A", "qty": 4, "cost": 8},
        ],
        ar=[{"partner": "客户甲", "amount": 10000}],
        ap=[{"partner": "供应商乙", "amount": 3000}],
        cash=[{"account": "现金柜", "opening": 5000}],
    )
    assert r["ok"] and not r.get("skipped")
    a = _inv(store, "O-SKU-1", "仓A")
    assert abs(float(a["stock_qty"]) - 10) < 1e-6
    assert abs(float(a["cost"]) - 5) < 1e-4
    b = _inv(store, "O-SKU-1", "仓B")
    assert abs(float(b["stock_qty"]) - 2) < 1e-6
    a2 = _inv(store, "O-SKU-2", "仓A")
    assert abs(float(a2["stock_qty"]) - 4) < 1e-6
    assert abs(float(a2["cost"]) - 8) < 1e-4

    ar = {x["name"]: x for x in store.partner_balances("customer")}
    assert abs(float(ar["客户甲"]["balance"]) - 10000) < 0.02
    ap = {x["name"]: x for x in store.partner_balances("supplier")}
    assert abs(float(ap["供应商乙"]["balance"]) - 3000) < 0.02

    settle = store.get_setting("archive_settle") or {}
    rows = settle.get("rows") if isinstance(settle, dict) else settle
    cash = next(x for x in (rows or []) if x.get("name") == "现金柜")
    assert abs(float(cash.get("opening") or 0) - 5000) < 0.01


def test_o3_opening_then_sale_and_receipt(store: ErpStore):
    """O3 开账后再销售收款，应收轧差正确。"""
    import_opening(
        store,
        opening_date="2026-07-01",
        batch="t3",
        stock=[{"sku": "O-SKU-3", "name": "货3", "warehouse": "默认仓", "qty": 20, "cost": 10}],
        ar=[{"partner": "客户丙", "amount": 1000}],
    )
    out = store.create_document(
        "outbound",
        partner_name="客户丙",
        warehouse="默认仓",
        lines=[{"sku": "O-SKU-3", "product_name": "货3", "qty": 2, "price": 50}],
        created_by="t",
    )
    store.confirm_document(int(out["id"]), user="t")
    # 应收 = 1000 期初 + 100 出库 = 1100
    bal1 = {x["name"]: x for x in store.partner_balances("customer")}["客户丙"]
    assert abs(float(bal1["balance"]) - 1100) < 0.05

    rc = store.create_document(
        "receipt",
        partner_name="客户丙",
        total_amt_override=300,
        created_by="t",
    )
    store.confirm_document(int(rc["id"]), user="t")
    bal2 = {x["name"]: x for x in store.partner_balances("customer")}["客户丙"]
    assert abs(float(bal2["balance"]) - 800) < 0.05


def test_o4_idempotent_no_double(store: ErpStore):
    """O4 同一批重复导入不翻倍。"""
    payload = dict(
        opening_date="2026-07-01",
        batch="idem",
        stock=[{"sku": "O-SKU-4", "name": "货4", "warehouse": "默认仓", "qty": 7, "cost": 3}],
        ar=[{"partner": "客户丁", "amount": 500}],
    )
    r1 = import_opening(store, **payload)
    assert r1["ok"] and not r1.get("skipped")
    r2 = import_opening(store, **payload)
    assert r2["ok"] and r2.get("skipped")
    inv = _inv(store, "O-SKU-4", "默认仓")
    assert abs(float(inv["stock_qty"]) - 7) < 1e-6
    ar = {x["name"]: x for x in store.partner_balances("customer")}["客户丁"]
    assert abs(float(ar["balance"]) - 500) < 0.02


def test_o6_opening_not_in_sales_kpi(store: ErpStore):
    """O6 期初库存不进销售收入。"""
    import_opening(
        store,
        opening_date="2026-07-01",
        batch="kpi",
        stock=[{"sku": "O-SKU-5", "name": "货5", "warehouse": "默认仓", "qty": 9, "cost": 2}],
    )
    dash = store.dashboard(period="month")
    # 无出库时销售额应为 0（期初不算销）
    assert float(dash.get("sales_amt") or 0) < 0.01
