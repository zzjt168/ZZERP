"""齐套缺料证据链 + 应收超期催款清单（ZZ-152）。"""

from __future__ import annotations

from zezong.config import load_config
from zezong.erp_store import ErpStore
from zezong.essence_loop import (
    get_issue_evidence,
    list_issues_with_disposition,
    reset_essence_store,
)


def setup_function() -> None:
    reset_essence_store()


def test_kitting_shortage_report_has_orders_and_gap() -> None:
    store = ErpStore(load_config())
    rep = store.kitting_shortage_report(limit=10)
    assert rep["ok"] is True
    assert rep["writes_source_erp"] is False
    assert int(rep.get("total_short_skus") or 0) >= 1
    assert len(rep["items"]) >= 1
    top = rep["items"][0]
    assert float(top["short_qty"]) > 0
    assert top.get("doc_nos") or top.get("orders")
    assert "缺" in str(top.get("plain") or "")


def test_ar_collection_list_sorted_with_script() -> None:
    store = ErpStore(load_config())
    rep = store.ar_collection_list(days=30, limit=20)
    assert rep["ok"] is True
    assert rep["writes_source_erp"] is False
    assert int(rep.get("overdue_partners") or 0) >= 1
    assert float(rep.get("overdue_amt_sum") or 0) > 0
    items = rep["items"]
    assert len(items) >= 1
    urg = [float(x["urgency"]) for x in items]
    assert urg == sorted(urg, reverse=True)
    assert "催款" in str(items[0].get("script") or "")
    assert "不写入原 ERP" in str(items[0].get("script") or "")


def test_find_dir_includes_kitting_and_ar_evidence() -> None:
    cfg = load_config()
    listing = list_issues_with_disposition(cfg=cfg)
    assert listing["ok"] is True
    cats = {str(it.get("category")) for it in listing["items"]}
    assert "kitting_short" in cats
    assert "ar_overdue" in cats
    kit = next(it for it in listing["items"] if it.get("category") == "kitting_short")
    ev = get_issue_evidence(issue_id=kit["issue_id"], cfg=cfg)
    assert ev["ok"] is True
    assert ev["writes_source_erp"] is False
    assert ev.get("detail_kind") == "kitting_shortage"
    assert (ev.get("detail") or {}).get("items")

    ar = next(it for it in listing["items"] if it.get("category") == "ar_overdue")
    ev2 = get_issue_evidence(issue_id=ar["issue_id"], cfg=cfg)
    assert ev2["ok"] is True
    assert ev2.get("detail_kind") == "ar_collection"
    assert (ev2.get("detail") or {}).get("items")
