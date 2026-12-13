"""商品列表窄屏所需：stock_value 汇总、库存排序、按仓库过滤（均为只读查询参数，向后兼容）。"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong.erp_api import handle_erp_get
from zezong.erp_store import ErpStore
from zezong.goods_store import GoodsStore

USER = "陈犇"


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    c = {"data_hub": str(tmp_path)}
    ErpStore(c)
    GoodsStore(c)
    return c


def _seed(cfg: dict) -> None:
    store = ErpStore(cfg)
    for sku, cost in (("A1", 2.0), ("B1", 5.0), ("C1", 1.0)):
        store.upsert_product(sku, f"测{sku}", cost=cost, price=cost * 2)
    with store._conn() as con:  # noqa: SLF001
        ids = {r["sku"]: r["id"] for r in con.execute("SELECT id, sku FROM products").fetchall()}
        for sku, wh, qty, cost in (("A1", "一仓", 10, 2.0), ("A1", "二仓", 5, 2.0), ("B1", "一仓", 3, 5.0), ("C1", "二仓", 100, 1.0)):
            con.execute(
                "INSERT INTO inventory(product_id, warehouse, qty, avg_cost, updated_at) VALUES (?,?,?,?,datetime('now'))",
                (ids[sku], wh, qty, cost),
            )
        for sku, total in (("A1", 15), ("B1", 3), ("C1", 100)):
            con.execute("UPDATE products SET stock_qty=? WHERE sku=?", (total, sku))


def _get(cfg: dict, **q: str) -> dict:
    return handle_erp_get("/api/erp/products", {k: [v] for k, v in q.items()}, cfg, USER)


def test_stock_value_and_sum_all_warehouses(cfg: dict) -> None:
    _seed(cfg)
    j = _get(cfg)
    assert j["ok"] and j["total"] == 3
    assert j["stock_sum"] == 118
    assert j["stock_value"] == pytest.approx(15 * 2 + 3 * 5 + 100 * 1)


def test_order_by_stock(cfg: dict) -> None:
    _seed(cfg)
    desc = [r["sku"] for r in _get(cfg, order="stock_desc")["rows"]]
    asc = [r["sku"] for r in _get(cfg, order="stock_asc")["rows"]]
    assert desc == ["C1", "A1", "B1"]
    assert asc == ["B1", "A1", "C1"]
    assert [r["sku"] for r in _get(cfg)["rows"]] == ["A1", "B1", "C1"]


def test_warehouse_filter_uses_that_warehouse_qty(cfg: dict) -> None:
    _seed(cfg)
    j = _get(cfg, warehouse="一仓")
    assert j["total"] == 2
    got = {r["sku"]: r["stock_qty"] for r in j["rows"]}
    assert got == {"A1": 10, "B1": 3}
    assert j["stock_sum"] == 13
    assert j["stock_value"] == pytest.approx(10 * 2 + 3 * 5)
