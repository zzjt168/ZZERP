"""第十二批后端：调价单 / 成本调整单（草稿 + 确认两步，确认前不动商品价格与库存成本）。"""
from __future__ import annotations

from pathlib import Path

import pytest

from zezong.erp_api import handle_erp_get, handle_erp_post
from zezong.erp_store import ErpStore
from zezong.goods_store import GoodsStore

USER = "陈犇"


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    return {"data_hub": str(tmp_path)}


@pytest.fixture()
def store(cfg: dict) -> ErpStore:
    s = ErpStore(cfg)
    GoodsStore(cfg)
    return s


def _post(cfg: dict, path: str, body: dict, user: str = USER) -> dict:
    return handle_erp_post(path, body, cfg, user)


def _get(cfg: dict, path: str, user: str = USER, **q: str) -> dict:
    return handle_erp_get(path, {k: [v] for k, v in q.items()}, cfg, user)


def _prod(store: ErpStore, sku: str) -> dict:
    with store._conn() as con:  # noqa: SLF001
        return dict(con.execute("SELECT price, cost, COALESCE(trade_price,0) AS trade_price FROM products WHERE sku=?", (sku,)).fetchone())


def _inv(store: ErpStore, sku: str, wh: str = "默认仓") -> dict:
    with store._conn() as con:  # noqa: SLF001
        r = con.execute(
            "SELECT i.qty, i.avg_cost FROM inventory i JOIN products p ON p.id=i.product_id WHERE p.sku=? AND i.warehouse=?",
            (sku, wh),
        ).fetchone()
        return dict(r)


def _stocked(store: ErpStore, sku: str, qty: float, price: float = 2.0) -> None:
    store.upsert_product(sku, f"测{sku}", cost=price, price=price * 2)
    d = store.create_document(
        "other_in", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": sku, "product_name": f"测{sku}", "qty": qty, "price": price}],
    )
    store.confirm_document(int(d["id"]), user="t")


# ───────── 调价单 ─────────


def test_price_adjust_draft_does_not_touch_products(cfg: dict, store: ErpStore):
    store.upsert_product("PA-1", "调价商品", cost=1, price=2)
    r = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-1", "new_price": 3.5}]})
    assert r["ok"], r
    doc = r["doc"]
    assert doc["status"] == "draft" and doc["doc_no"].startswith("TJD")
    assert _prod(store, "PA-1")["price"] == 2  # 草稿不动档案价
    assert doc["lines"][0]["new_price"] == 3.5 and doc["lines"][0]["new_trade"] is None


def test_price_adjust_confirm_updates_only_filled_prices_and_not_stock(cfg: dict, store: ErpStore):
    _stocked(store, "PA-2", 5, price=2)
    r = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-2", "new_price": 9, "new_trade": 7}]})
    out = _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": r["doc"]["id"]})
    assert out["ok"], out
    assert out["doc"]["status"] == "confirmed"
    p = _prod(store, "PA-2")
    assert (p["price"], p["trade_price"], p["cost"]) == (9, 7, 2)  # 进价没填 = 不改
    assert _inv(store, "PA-2") == {"qty": 5.0, "avg_cost": 2.0}  # 调价不动库存与成本
    line = out["doc"]["lines"][0]
    assert (line["old_price"], line["old_trade"], line["old_cost"]) == (4, 0, 2)


def test_price_adjust_validation(cfg: dict, store: ErpStore):
    store.upsert_product("PA-3", "商品", cost=1, price=2)
    assert not _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": []})["ok"]
    assert "至少要填一个新价格" in _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-3"}]})["error"]
    assert "不能为负" in _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-3", "new_price": -1}]})["error"]
    assert "商品不存在" in _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "NOPE", "new_price": 1}]})["error"]
    assert "重复" in _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-3", "new_price": 1}, {"sku": "PA-3", "new_price": 2}]})["error"]


def test_price_adjust_edit_draft_and_lock_after_confirm(cfg: dict, store: ErpStore):
    store.upsert_product("PA-4", "商品", cost=1, price=2)
    doc = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-4", "new_price": 3}]})["doc"]
    again = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "id": doc["id"], "remark": "改", "lines": [{"sku": "PA-4", "new_price": 4}]})
    assert again["ok"] and again["doc"]["doc_no"] == doc["doc_no"] and again["doc"]["lines"][0]["new_price"] == 4
    assert _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": doc["id"]})["ok"]
    assert "只有草稿" in _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "id": doc["id"], "lines": [{"sku": "PA-4", "new_price": 5}]})["error"]
    assert "只有草稿" in _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": doc["id"]})["error"]
    assert "不能删除" in _post(cfg, "/api/erp/adjust-docs/delete", {"kind": "price", "id": doc["id"]})["error"]


def test_price_adjust_revert_restores_only_when_unchanged(cfg: dict, store: ErpStore):
    store.upsert_product("PA-5", "商品", cost=1, price=2)
    d1 = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-5", "new_price": 5}]})["doc"]
    _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": d1["id"]})
    d2 = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-5", "new_price": 8}]})["doc"]
    _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": d2["id"]})
    # d1 之后价格又被 d2 改过：拒绝撤销
    bad = _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "price", "id": d1["id"]})
    assert not bad["ok"] and "之后又被改过" in bad["error"]
    assert _prod(store, "PA-5")["price"] == 8
    # 先撤销最新的，再撤销旧的，逐级还原
    assert _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "price", "id": d2["id"]})["doc"]["status"] == "void"
    assert _prod(store, "PA-5")["price"] == 5
    assert _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "price", "id": d1["id"]})["ok"]
    assert _prod(store, "PA-5")["price"] == 2


def test_price_adjust_delete_draft_and_list(cfg: dict, store: ErpStore):
    store.upsert_product("PA-6", "商品六", cost=1, price=2)
    d = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "remark": "春季调价", "lines": [{"sku": "PA-6", "new_price": 3}]})["doc"]
    rows = _get(cfg, "/api/erp/adjust-docs", kind="price")["rows"]
    assert [r["doc_no"] for r in rows] == [d["doc_no"]] and rows[0]["line_count"] == 1
    assert _get(cfg, "/api/erp/adjust-docs", kind="price", q="商品六")["count"] == 1
    assert _get(cfg, "/api/erp/adjust-docs", kind="price", q="春季")["count"] == 1
    assert _get(cfg, "/api/erp/adjust-docs", kind="price", status="confirmed")["count"] == 0
    assert _get(cfg, "/api/erp/adjust-docs", kind="cost")["count"] == 0
    assert _post(cfg, "/api/erp/adjust-docs/delete", {"kind": "price", "id": d["id"]})["ok"]
    assert _get(cfg, "/api/erp/adjust-docs", kind="price")["count"] == 0


# ───────── 成本调整单 ─────────


def test_cost_adjust_confirm_changes_avg_cost_not_qty(cfg: dict, store: ErpStore):
    _stocked(store, "CA-1", 10, price=2)
    r = _post(cfg, "/api/erp/adjust-docs", {"kind": "cost", "lines": [{"sku": "CA-1", "warehouse": "默认仓", "new_cost": 3}]})
    assert r["ok"], r
    doc = r["doc"]
    assert doc["doc_no"].startswith("CBTZ") and doc["lines"][0]["delta_amt"] == 10  # 10 × (3 − 2)
    assert _inv(store, "CA-1") == {"qty": 10.0, "avg_cost": 2.0}  # 草稿不动库存成本
    out = _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "cost", "id": doc["id"]})
    assert out["ok"], out
    assert _inv(store, "CA-1") == {"qty": 10.0, "avg_cost": 3.0}
    assert _prod(store, "CA-1")["cost"] == 2  # 档案进价不动，只调库存成本


def test_cost_adjust_snapshot_refreshed_on_confirm(cfg: dict, store: ErpStore):
    """草稿期间又入库了：确认时按此刻的数量 / 旧成本重算调整金额。"""
    _stocked(store, "CA-2", 10, price=2)
    doc = _post(cfg, "/api/erp/adjust-docs", {"kind": "cost", "lines": [{"sku": "CA-2", "warehouse": "默认仓", "new_cost": 4}]})["doc"]
    _stocked_more = store.create_document(
        "other_in", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": "CA-2", "product_name": "测CA-2", "qty": 10, "price": 4}],
    )
    store.confirm_document(int(_stocked_more["id"]), user="t")
    assert _inv(store, "CA-2") == {"qty": 20.0, "avg_cost": 3.0}
    out = _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "cost", "id": doc["id"]})["doc"]
    line = out["lines"][0]
    assert (line["old_cost"], line["qty"], line["delta_amt"]) == (3.0, 20.0, 20.0)
    assert _inv(store, "CA-2")["avg_cost"] == 4.0


def test_cost_adjust_validation(cfg: dict, store: ErpStore):
    _stocked(store, "CA-3", 5)
    base = {"kind": "cost"}
    assert "请选择仓库" in _post(cfg, "/api/erp/adjust-docs", {**base, "lines": [{"sku": "CA-3", "new_cost": 1}]})["error"]
    assert "新成本" in _post(cfg, "/api/erp/adjust-docs", {**base, "lines": [{"sku": "CA-3", "warehouse": "默认仓"}]})["error"]
    assert "新成本" in _post(cfg, "/api/erp/adjust-docs", {**base, "lines": [{"sku": "CA-3", "warehouse": "默认仓", "new_cost": -1}]})["error"]
    assert "没有库存记录" in _post(cfg, "/api/erp/adjust-docs", {**base, "lines": [{"sku": "CA-3", "warehouse": "不存在仓", "new_cost": 1}]})["error"]


def test_cost_adjust_revert_blocked_after_later_movement(cfg: dict, store: ErpStore):
    _stocked(store, "CA-4", 10, price=2)
    doc = _post(cfg, "/api/erp/adjust-docs", {"kind": "cost", "lines": [{"sku": "CA-4", "warehouse": "默认仓", "new_cost": 5}]})["doc"]
    _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "cost", "id": doc["id"]})
    more = store.create_document(
        "other_in", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": "CA-4", "product_name": "测CA-4", "qty": 10, "price": 7}],
    )
    store.confirm_document(int(more["id"]), user="t")  # 加权平均成本变成 6
    bad = _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "cost", "id": doc["id"]})
    assert not bad["ok"] and "之后又变动过" in bad["error"]
    assert _inv(store, "CA-4")["avg_cost"] == 6.0


def test_cost_adjust_revert_restores_old_cost(cfg: dict, store: ErpStore):
    _stocked(store, "CA-5", 4, price=2)
    doc = _post(cfg, "/api/erp/adjust-docs", {"kind": "cost", "lines": [{"sku": "CA-5", "warehouse": "默认仓", "new_cost": 9}]})["doc"]
    _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "cost", "id": doc["id"]})
    out = _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "cost", "id": doc["id"]})
    assert out["ok"] and out["doc"]["status"] == "void"
    assert _inv(store, "CA-5") == {"qty": 4.0, "avg_cost": 2.0}


def test_revert_draft_just_voids(cfg: dict, store: ErpStore):
    store.upsert_product("PA-7", "商品", cost=1, price=2)
    d = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-7", "new_price": 3}]})["doc"]
    out = _post(cfg, "/api/erp/adjust-docs/revert", {"kind": "price", "id": d["id"]})
    assert out["ok"] and out["doc"]["status"] == "void"
    assert _prod(store, "PA-7")["price"] == 2
    assert _post(cfg, "/api/erp/adjust-docs/delete", {"kind": "price", "id": d["id"]})["ok"]


def test_adjust_does_not_pollute_documents_table(cfg: dict, store: ErpStore):
    """调整单与 documents 完全分开：不影响收发货 / 对账 / 报表口径。"""
    store.upsert_product("PA-8", "商品", cost=1, price=2)
    before = len(store.list_documents()) if hasattr(store, "list_documents") else 0
    d = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-8", "new_price": 3}]})["doc"]
    _post(cfg, "/api/erp/adjust-docs/confirm", {"kind": "price", "id": d["id"]})
    after = len(store.list_documents()) if hasattr(store, "list_documents") else 0
    assert before == after


def test_adjust_permissions(cfg: dict, store: ErpStore):
    store.upsert_product("PA-9", "商品", cost=1, price=2)
    r = _post(cfg, "/api/erp/adjust-docs", {"kind": "price", "lines": [{"sku": "PA-9", "new_price": 3}]}, user="不存在的人")
    assert not r["ok"] and "need" in r
    assert not _get(cfg, "/api/erp/adjust-docs", user="不存在的人", kind="price")["ok"]


def test_confirm_checks_perm_of_real_doc_kind_not_body_kind(cfg: dict, store: ErpStore, monkeypatch):
    """只有商品写权限的人，不能靠请求体里写 kind=price 去确认 / 撤销 / 删除成本调整单。"""
    _stocked(store, "PA-10", 10, 2.0)
    d = _post(cfg, "/api/erp/adjust-docs", {"kind": "cost", "lines": [{"sku": "PA-10", "warehouse": "默认仓", "new_cost": 5}]})["doc"]

    import zezong.erp_rbac as rbac

    monkeypatch.setattr(rbac, "has_perm", lambda user, perm: perm == "erp.products.write")
    for action in ("confirm", "revert", "delete"):
        r = _post(cfg, f"/api/erp/adjust-docs/{action}", {"kind": "price", "id": d["id"]}, user="包装员")
        assert not r["ok"] and r.get("need") == "erp.inventory.write", (action, r)
    assert _inv(store, "PA-10")["avg_cost"] == 2.0
    assert _get(cfg, f"/api/erp/adjust-docs/{d['id']}")["doc"]["status"] == "draft"


def test_stock_adjust_draft_edit_keeps_negative_lines(cfg: dict, store: ErpStore):
    """拆装单 = 库存调整单：改草稿再过账时，拆出（负数）行不能被静默丢掉。"""
    _stocked(store, "PA-11", 20, 2.0)
    store.upsert_product("PB-11", "成品", cost=1, price=2)
    lines = [
        {"sku": "PA-11", "product_name": "测PA-11", "qty": -2, "price": 2},
        {"sku": "PB-11", "product_name": "成品", "qty": 4, "price": 1},
    ]
    d = store.create_document("stock_adjust", partner_name="", warehouse="默认仓", created_by="t", remark="[拆装]x", lines=lines)
    store.update_draft_document(int(d["id"]), remark="[拆装]y", lines=lines)
    got = {l["sku"]: float(l["qty"]) for l in store.get_document(int(d["id"]))["lines"]}
    assert got == {"PA-11": -2.0, "PB-11": 4.0}
    store.confirm_document(int(d["id"]), user="t")
    assert _inv(store, "PA-11")["qty"] == 18
    assert _inv(store, "PB-11")["qty"] == 4
