"""移动加权成本：出库过账自动带成本（验收 C1–C8）。"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from zezong.erp_store import ErpStore


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    db = tmp_path / "cost_test.db"
    return ErpStore({"database_path": str(db), "data_hub": str(tmp_path)})


def _inv(store: ErpStore, sku: str, wh: str = "默认仓") -> dict:
    rows = [r for r in store.inventory_rows() if r.get("sku") == sku and r.get("warehouse") == wh]
    assert rows, f"no inventory for {sku}@{wh}"
    return rows[0]


def test_c1_c3_moving_avg_and_outbound_cost(store: ErpStore):
    """C1 进货10@10；C2 再进10@20 → 均价15；C3 出库5 → cost_total=75。"""
    pid = store.upsert_product("AVG-SKU-1", "加权测商品", cost=0, price=100)
    assert pid

    in1 = store.create_document(
        "inbound",
        partner_name="供应商A",
        warehouse="仓A",
        created_by="t",
        lines=[{"sku": "AVG-SKU-1", "product_name": "加权测商品", "qty": 10, "price": 10}],
    )
    store.confirm_document(int(in1["id"]), user="t")
    r = _inv(store, "AVG-SKU-1", "仓A")
    assert abs(float(r["stock_qty"]) - 10) < 1e-6
    assert abs(float(r["cost"]) - 10) < 1e-4

    in2 = store.create_document(
        "inbound",
        partner_name="供应商A",
        warehouse="仓A",
        created_by="t",
        lines=[{"sku": "AVG-SKU-1", "product_name": "加权测商品", "qty": 10, "price": 20}],
    )
    store.confirm_document(int(in2["id"]), user="t")
    r = _inv(store, "AVG-SKU-1", "仓A")
    assert abs(float(r["stock_qty"]) - 20) < 1e-6
    assert abs(float(r["cost"]) - 15) < 1e-4

    out = store.create_document(
        "outbound",
        partner_name="客户B",
        warehouse="仓A",
        created_by="t",
        lines=[{"sku": "AVG-SKU-1", "product_name": "加权测商品", "qty": 5, "price": 30}],
    )
    out = store.confirm_document(int(out["id"]), user="t")
    assert abs(float(out["cost_total"]) - 75) < 1e-3
    assert abs(float(out["profit_amt"]) - (150 - 75)) < 1e-3
    assert out["lines"] and abs(float(out["lines"][0]["cost_price"]) - 15) < 1e-4
    r = _inv(store, "AVG-SKU-1", "仓A")
    assert abs(float(r["stock_qty"]) - 15) < 1e-6
    assert abs(float(r["cost"]) - 15) < 1e-4


def test_c4_sales_return_uses_current_avg(store: ErpStore):
    store.upsert_product("AVG-SKU-2", "销退测", cost=0, price=50)
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                warehouse="默认仓",
                lines=[{"sku": "AVG-SKU-2", "product_name": "销退测", "qty": 10, "price": 8}],
            )["id"]
        ),
        user="t",
    )
    store.confirm_document(
        int(
            store.create_document(
                "outbound",
                partner_name="客",
                lines=[{"sku": "AVG-SKU-2", "product_name": "销退测", "qty": 4, "price": 20}],
            )["id"]
        ),
        user="t",
    )
    ret = store.confirm_document(
        int(
            store.create_document(
                "sales_return",
                partner_name="客",
                lines=[{"sku": "AVG-SKU-2", "product_name": "销退测", "qty": 2, "price": 20}],
            )["id"]
        ),
        user="t",
    )
    assert float(ret["cost_total"]) > 0
    assert abs(float(ret["lines"][0]["cost_price"]) - 8) < 1e-4
    r = _inv(store, "AVG-SKU-2")
    assert abs(float(r["stock_qty"]) - 8) < 1e-6


def test_c5_warehouse_costs_independent(store: ErpStore):
    store.upsert_product("AVG-SKU-3", "分仓", cost=0, price=1)
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                warehouse="仓A",
                lines=[{"sku": "AVG-SKU-3", "product_name": "分仓", "qty": 10, "price": 10}],
            )["id"]
        ),
        user="t",
    )
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                warehouse="仓B",
                lines=[{"sku": "AVG-SKU-3", "product_name": "分仓", "qty": 5, "price": 8}],
            )["id"]
        ),
        user="t",
    )
    assert abs(float(_inv(store, "AVG-SKU-3", "仓A")["cost"]) - 10) < 1e-4
    assert abs(float(_inv(store, "AVG-SKU-3", "仓B")["cost"]) - 8) < 1e-4


def test_c6_negative_stock_blocked(store: ErpStore):
    store.upsert_product("AVG-SKU-4", "不足", cost=5, price=10)
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                lines=[{"sku": "AVG-SKU-4", "product_name": "不足", "qty": 2, "price": 5}],
            )["id"]
        ),
        user="t",
    )
    out = store.create_document(
        "outbound",
        partner_name="客",
        lines=[{"sku": "AVG-SKU-4", "product_name": "不足", "qty": 9, "price": 10}],
    )
    with pytest.raises(ValueError, match="库存不足"):
        store.confirm_document(int(out["id"]), user="t")
    assert store.get_document(int(out["id"]))["status"] == "draft"
    assert abs(float(_inv(store, "AVG-SKU-4")["stock_qty"]) - 2) < 1e-6


def test_c7_void_outbound_restores(store: ErpStore):
    store.upsert_product("AVG-SKU-5", "作废", cost=0, price=10)
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                lines=[{"sku": "AVG-SKU-5", "product_name": "作废", "qty": 10, "price": 12}],
            )["id"]
        ),
        user="t",
    )
    out = store.confirm_document(
        int(
            store.create_document(
                "outbound",
                partner_name="客",
                lines=[{"sku": "AVG-SKU-5", "product_name": "作废", "qty": 3, "price": 20}],
            )["id"]
        ),
        user="t",
    )
    store.void_document(int(out["id"]), user="t")
    r = _inv(store, "AVG-SKU-5")
    assert abs(float(r["stock_qty"]) - 10) < 1e-6
    assert abs(float(r["cost"]) - 12) < 1e-3


def test_c8_self_billing_cost_missing_false(store: ErpStore):
    store.upsert_product("AVG-SKU-6", "自建毛利", cost=0, price=40)
    store.confirm_document(
        int(
            store.create_document(
                "inbound",
                partner_name="供",
                lines=[{"sku": "AVG-SKU-6", "product_name": "自建毛利", "qty": 20, "price": 7}],
            )["id"]
        ),
        user="t",
    )
    store.confirm_document(
        int(
            store.create_document(
                "outbound",
                partner_name="客",
                doc_date="2026-07-26",
                lines=[{"sku": "AVG-SKU-6", "product_name": "自建毛利", "qty": 4, "price": 40}],
            )["id"]
        ),
        user="t",
    )
    dash = store.dashboard(period="month")
    # 本月有销售成本
    assert float(dash.get("sales_cost") or 0) >= 28 - 0.01
    assert dash.get("cost_basis") != "missing" or float(dash.get("sales_cost") or 0) > 0
