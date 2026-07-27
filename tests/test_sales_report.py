"""销售日报/排行/明细 + 财务三表（进销存口径）沙箱自洽。"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from zezong.erp_store import ErpStore
from zezong.opening_import import import_opening


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    return ErpStore({"data_hub": str(tmp_path)})


def _seed_sale(store: ErpStore, *, sku: str = "R1", qty: float = 10, price: float = 30) -> None:
    import_opening(
        store,
        opening_date="2026-07-01",
        batch="rpt",
        stock=[{"sku": sku, "name": "报表货", "warehouse": "默认仓", "qty": 100, "cost": 10}],
        ar=[],
        ap=[],
    )
    out = store.create_document(
        "outbound",
        partner_name="报表客户",
        warehouse="默认仓",
        lines=[{"sku": sku, "product_name": "报表货", "qty": qty, "price": price}],
        created_by="t",
    )
    store.confirm_document(int(out["id"]), user="t")


def test_sales_report_daily_rank_detail(store: ErpStore):
    _seed_sale(store)
    daily = store.sales_report("daily", period="year", limit=50)
    assert daily["ok"] and daily["kind"] == "daily"
    assert daily["rows"], daily
    tot = daily["totals"]
    assert abs(float(tot["sales_amt"]) - 300) < 0.05  # 10 * 30
    assert abs(float(tot["cost"]) - 100) < 0.05  # 10 * 10

    rank = store.sales_report("rank", period="year", limit=20)
    assert rank["ok"] and rank["rows"]
    top = rank["rows"][0]
    assert top.get("rank") == 1
    assert abs(float(top.get("sales_amt") or 0) - 300) < 0.05
    assert float(top.get("share_pct") or 0) >= 99

    detail = store.sales_report("detail", period="year", limit=50)
    assert detail["ok"] and detail["rows"]
    line = detail["rows"][0]
    assert line["sku"] == "R1"
    assert abs(float(line["amount"]) - 300) < 0.05
    assert abs(float(line["gross_profit"]) - 200) < 0.05


def test_sales_report_draft_excluded(store: ErpStore):
    store.upsert_product("R2", "草稿货", cost=5, price=20)
    seed = store.create_document(
        "stock_adjust",
        warehouse="默认仓",
        lines=[{"sku": "R2", "product_name": "草稿货", "qty": 50, "price": 0}],
        created_by="t",
    )
    store.confirm_document(int(seed["id"]), user="t")
    draft = store.create_document(
        "outbound",
        partner_name="草稿客",
        warehouse="默认仓",
        lines=[{"sku": "R2", "product_name": "草稿货", "qty": 3, "price": 20}],
        created_by="t",
    )
    assert draft["status"] == "draft"
    daily = store.sales_report("daily", period="year")
    assert not daily["rows"] or abs(float(daily["totals"].get("sales_amt") or 0)) < 0.01


def test_finance_pl_has_prev_and_structure(store: ErpStore):
    _seed_sale(store)
    pl = store.finance_statements("pl", period="year")
    assert pl["ok"]
    items = [r["item"] for r in pl["rows"]]
    assert any("营业收入" in x for x in items)
    assert any("销售毛利" in x for x in items)
    assert any("营业利润" in x for x in items)
    assert abs(float(pl["kpis"]["sales"]) - 300) < 0.05
    assert abs(float(pl["kpis"]["gross"]) - 200) < 0.05

    cf = store.finance_statements("cf", period="year")
    assert cf["ok"] and any("现金净增加" in r["item"] for r in cf["rows"])

    bs = store.finance_statements("balance", period="year")
    assert bs["ok"]
    assert "assets" in bs["kpis"]
    assert any(r.get("item") == "资产合计" for r in bs["rows"])


def test_period_last_month_range():
    d0, d1 = ErpStore.period_date_range("last_month", today=date(2026, 7, 27))
    assert d0 == "2026-06-01" and d1 == "2026-06-30"
    d0, d1 = ErpStore.period_date_range("last_week", today=date(2026, 7, 27))  # Mon
    assert d0 == "2026-07-20" and d1 == "2026-07-26"


def test_overdue_receivable_uses_fifo_settlement(store: ErpStore):
    import_opening(
        store,
        opening_date="2026-01-01",
        batch="overdue",
        stock=[{"sku": "OD1", "name": "账龄货", "warehouse": "默认仓", "qty": 10, "cost": 5}],
        ar=[],
        ap=[],
    )
    sale = store.create_document(
        "outbound",
        partner_name="账龄客户",
        doc_date="2026-01-02",
        warehouse="默认仓",
        lines=[{"sku": "OD1", "product_name": "账龄货", "qty": 2, "price": 150}],
        created_by="销售",
    )
    store.confirm_document(int(sale["id"]), user="仓库")
    receipt = store.create_document(
        "receipt",
        partner_name="账龄客户",
        doc_date="2026-01-10",
        total_amt_override=120,
        created_by="财务",
    )
    store.confirm_document(int(receipt["id"]), user="财务")

    overdue = store.overdue_bills("customer", days=30)
    row = next(r for r in overdue["rows"] if r["doc_no"] == sale["doc_no"])
    assert row["total_amt"] == 300
    assert row["unsettled_amt"] == 180

    final_receipt = store.create_document(
        "receipt",
        partner_name="账龄客户",
        doc_date="2026-01-11",
        total_amt_override=180,
        created_by="财务",
    )
    store.confirm_document(int(final_receipt["id"]), user="财务")
    settled = store.overdue_bills("customer", days=30)
    assert all(r["doc_no"] != sale["doc_no"] for r in settled["rows"])
