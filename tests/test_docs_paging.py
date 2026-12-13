"""单据列表服务端分页：/api/erp/docs 带 offset 走 list_documents_page；不带 offset 的老调用行为不变。"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong import erp_api
from zezong.erp_store import ErpStore


@pytest.fixture()
def store(tmp_path: Path) -> ErpStore:
    s = ErpStore({"data_hub": str(tmp_path)})
    rows = [
        ("A客户", "仓一", "2026-07-01", 3, 10.0, "春季订单"),
        ("B客户", "仓二", "2026-07-02", 5, 20.0, "加急_特价"),
        ("C客户", "仓一", "2026-07-03", 7, 30.0, "100%预付"),
        ("A客户", "仓二", "2026-07-04", 9, 40.0, ""),
        ("D客户", "仓一", "2026-07-05", 11, 50.0, "常规"),
    ]
    for i, (partner, wh, d, qty, price, remark) in enumerate(rows):
        s.create_document(
            "so",
            partner_name=partner,
            warehouse=wh,
            doc_date=d,
            remark=remark,
            created_by="t",
            lines=[{"sku": f"SKU{i}", "product_name": f"螺丝{i}", "qty": qty, "price": price}],
        )
    return s


def _page(store, **kw):
    return store.list_documents_page("so", **kw)


def test_total_and_sums_match_all_rows(store: ErpStore):
    legacy = store.list_documents("so", limit=100)
    p = _page(store, offset=0, limit=2)
    assert p["total"] == len(legacy) == 5
    assert len(p["rows"]) == 2
    assert abs(p["sums"]["total_amt"] - sum(float(r["total_amt"]) for r in legacy)) < 0.01
    assert abs(p["sums"]["total_qty"] - sum(float(r["total_qty"]) for r in legacy)) < 0.01


def test_pages_cover_all_rows_without_overlap_in_legacy_order(store: ErpStore):
    legacy = [r["id"] for r in store.list_documents("so", limit=100)]
    got = []
    for off in (0, 2, 4):
        got += [r["id"] for r in _page(store, offset=off, limit=2)["rows"]]
    assert got == legacy
    assert _page(store, offset=10, limit=2)["rows"] == []


def test_sort_whitelist_and_direction(store: ErpStore):
    asc = [float(r["total_amt"]) for r in _page(store, limit=10, sort="totalAmt", order="asc")["rows"]]
    desc = [float(r["total_amt"]) for r in _page(store, limit=10, sort="totalAmt", order="desc")["rows"]]
    assert asc == sorted(asc) and desc == sorted(desc, reverse=True) and asc == desc[::-1]
    # 不在白名单的列 / 注入串：回落默认序，不报错
    base = [r["id"] for r in _page(store, limit=10)["rows"]]
    assert [r["id"] for r in _page(store, limit=10, sort="id; DROP TABLE documents", order="asc")["rows"]] == base
    assert store.list_documents("so", limit=1)


def test_q_searches_doc_no_partner_remark_product_and_escapes_wildcards(store: ErpStore):
    assert _page(store, q="B客户")["total"] == 1
    assert _page(store, q="a客户")["total"] == 2  # 不区分大小写（ASCII）
    assert _page(store, q="螺丝3")["total"] == 1  # 命中明细商品名
    assert _page(store, q="SKU4")["total"] == 1
    assert _page(store, q="100%")["total"] == 1  # % 按字面量
    assert _page(store, q="加急_")["total"] == 1  # _ 按字面量，不当单字符通配
    assert _page(store, q="加急X")["total"] == 0
    doc_no = store.list_documents("so", limit=1)[0]["doc_no"]
    assert _page(store, q=doc_no)["total"] == 1


def test_q_not_limited_to_first_page_unlike_legacy(store: ErpStore):
    # 老接口 q 在 limit 之后才过滤（最早一张在 limit=2 时搜不到）；分页接口下推 SQL，翻页前就能搜全库
    oldest = "春季订单"
    assert _page(store, q=oldest, limit=1)["total"] == 1


def test_warehouses_in_and_combined_filters(store: ErpStore):
    assert _page(store, warehouses=["仓一"])["total"] == 3
    assert _page(store, warehouses=["仓一", "仓二"])["total"] == 5
    p = _page(store, warehouses=["仓一"], q="客户", d0="2026-07-02", d1="2026-07-05")
    assert p["total"] == 2 and all(r["warehouse"] == "仓一" for r in p["rows"])


def test_limit_is_clamped(store: ErpStore):
    assert _page(store, limit=100000)["limit"] == 500
    assert _page(store, limit=0)["limit"] >= 1


def test_http_handler_paged_and_legacy_unchanged(store: ErpStore, tmp_path: Path):
    cfg = {"data_hub": str(tmp_path)}
    legacy = erp_api.handle_erp_get("/api/erp/docs", {"type": ["so"], "limit": ["3"]}, cfg, "t")
    assert legacy["ok"] and len(legacy["rows"]) == 3 and "total" not in legacy
    paged = erp_api.handle_erp_get("/api/erp/docs", {"type": ["so"], "offset": ["0"], "limit": ["2"], "sort": ["docDate"], "order": ["asc"]}, cfg, "t")
    assert paged["ok"] and paged["total"] == 5 and len(paged["rows"]) == 2 and paged["rows"][0]["doc_date"] == "2026-07-01"
    assert paged["label"] == "销售订单（销售合同）" and "sums" in paged
    bad = erp_api.handle_erp_get("/api/erp/docs", {"type": ["so"], "offset": ["x"]}, cfg, "t")
    assert bad["ok"] is False
    assert erp_api.handle_erp_get("/api/erp/docs", {"type": ["nope"], "offset": ["0"]}, cfg, "t")["ok"] is False
