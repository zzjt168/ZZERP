"""第十一批后端修复：账户调整单红冲符号 / 盘点单实盘 0 / addon kind 冲突 / 条码管理合并 / 价格跟踪恢复 / 商品分类增删 / 会计科目·进货走势。"""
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
    GoodsStore(cfg)  # 线上两个 store 共用一个库；商品档案侧的迁移（brand / barcode / 分类等列）在这里补齐
    return s


def _post(cfg: dict, path: str, body: dict) -> dict:
    return handle_erp_post(path, body, cfg, USER)


def _get(cfg: dict, path: str, **q: str) -> dict:
    return handle_erp_get(path, {k: [v] for k, v in q.items()}, cfg, USER)


def _stock(store: ErpStore, sku: str, wh: str = "默认仓") -> float:
    rows = [r for r in store.inventory_rows() if r.get("sku") == sku and r.get("warehouse") == wh]
    return float(rows[0]["stock_qty"]) if rows else 0.0


# ───────── 1. 账户调整单红冲符号 ─────────


@pytest.mark.parametrize("amount", [-12.5, 20.0])
def test_acct_adjust_red_storno_flips_sign(store: ErpStore, amount: float):
    doc = store.create_document("acct_adjust", partner_name="", total_amt_override=amount, created_by="t")
    store.confirm_document(int(doc["id"]), user="t")
    out = store.red_storno_document(int(doc["id"]), user="t")
    red = out["red"]
    assert float(red["total_amt"]) == pytest.approx(-amount)
    # 明细金额与表头一致（原 bug：负数调整红冲后表头 -12.5 而明细 +12.5）
    assert sum(float(ln["amount"]) for ln in red["lines"]) == pytest.approx(float(red["total_amt"]))
    assert str(red["remark"]).startswith("红冲原单：")
    assert "已红冲" in str(out["original"]["remark"])
    # 两张单合计为 0：红冲真的把调整冲平了
    assert float(out["original"]["total_amt"]) + float(red["total_amt"]) == pytest.approx(0)


def test_receipt_red_storno_still_negative(store: ErpStore):
    """不影响旧行为：收款单 / 付款单红冲仍是 -abs。"""
    doc = store.create_document("receipt", partner_name="某客户", total_amt_override=80, created_by="t")
    store.confirm_document(int(doc["id"]), user="t")
    red = store.red_storno_document(int(doc["id"]), user="t")["red"]
    assert float(red["total_amt"]) == pytest.approx(-80)


# ───────── 4. 盘点单实盘数量允许 0 ─────────


def _stocked(store: ErpStore, sku: str, qty: float) -> None:
    store.upsert_product(sku, f"测{sku}", cost=0.5, price=1)
    d = store.create_document(
        "other_in", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": sku, "product_name": f"测{sku}", "qty": qty, "price": 0.5}],
    )
    store.confirm_document(int(d["id"]), user="t")


def _check_doc(store: ErpStore, sku: str, qty: float) -> dict:
    return store.create_document(
        "stock_check", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": sku, "product_name": f"测{sku}", "qty": qty, "price": 0.5}],
    )


def test_stock_check_zero_actual_clears_stock(store: ErpStore):
    _stocked(store, "SC-0", 10)
    doc = _check_doc(store, "SC-0", 0)
    assert [float(ln["qty"]) for ln in doc["lines"]] == [0.0]
    out = store.confirm_document(int(doc["id"]), user="t", force_zero_amount=True)
    assert out["status"] == "confirmed"
    assert _stock(store, "SC-0") == pytest.approx(0)
    assert float(out["lines"][0]["book_qty"]) == pytest.approx(10)
    # 删除已过账盘点单 → 反冲回 10
    store.force_delete_document(int(doc["id"]), user="t")
    assert _stock(store, "SC-0") == pytest.approx(10)


def test_stock_check_negative_actual_rejected(store: ErpStore):
    _stocked(store, "SC-N", 5)
    with pytest.raises(ValueError, match="不能为负"):
        _check_doc(store, "SC-N", -1)


def test_stock_check_update_draft_keeps_zero_and_other_types_still_reject_zero(store: ErpStore):
    _stocked(store, "SC-U", 7)
    doc = _check_doc(store, "SC-U", 3)
    upd = store.update_draft_document(
        int(doc["id"]), lines=[{"sku": "SC-U", "product_name": "测SC-U", "qty": 0, "price": 0.5}], user="t",
    )
    assert [float(ln["qty"]) for ln in upd["lines"]] == [0.0]
    # 其它单据类型数量 0 仍被拒（旧行为不变）
    with pytest.raises(ValueError, match="必须大于 0"):
        store.create_document(
            "inbound", partner_name="供", warehouse="默认仓", created_by="t",
            lines=[{"sku": "SC-U", "product_name": "测SC-U", "qty": 0, "price": 1}],
        )


# ───────── 2. addon：设备「类型」字段改名 device_kind，兼容旧数据 ─────────


def test_addon_device_kind_saved_without_clobbering_route_key(cfg: dict):
    # 以前：请求体里的 kind 既是路由键又是「类型」字段，保存会报「请指定 kind」
    out = _post(cfg, "/api/erp/addon", {"kind": "s_device", "name": "平板A", "device_kind": "安卓", "sn": "SN-1"})
    assert out["ok"], out
    row = next(r for r in out["rows"] if r["name"] == "平板A")
    assert row["device_kind"] == "安卓"
    cols = _get(cfg, "/api/erp/addon", kind="s_device")["columns"]
    assert "device_kind" in cols and "kind" not in cols


def test_addon_device_legacy_rows_still_show_kind(cfg: dict):
    from zezong.addon_store import ADDON_KINDS, AddonStore

    store = ErpStore(cfg)
    # 旧数据：类型存在 kind 字段里
    store.set_setting(ADDON_KINDS["s_device"]["key"], [{"id": "old1", "name": "旧设备", "kind": "网页端", "sn": "x", "status": "在线", "note": ""}])
    rows = AddonStore(store).list_kind("s_device")["rows"]
    assert rows[0]["device_kind"] == "网页端"
    assert rows[0]["kind"] == "网页端"  # 旧调用方仍能读到


def test_addon_other_kinds_unchanged(cfg: dict):
    out = _post(cfg, "/api/erp/addon", {"kind": "goods_combo", "name": "套餐1", "price": "9.9"})
    assert out["ok"] and out["rows"][0]["name"] == "套餐1"
    assert _post(cfg, "/api/erp/addon", {"kind": "", "name": "x"})["ok"] is False


# ───────── 3. 条码管理：商品条码（只读）+ 手工条码（可增删改）合并 ─────────


def test_barcode_mgr_merges_product_and_manual_rows(cfg: dict, store: ErpStore):
    store.upsert_product("BC-1", "带条码商品", cost=1, price=2)
    from zezong.addon_store import AddonStore

    add = AddonStore(store)
    # 没有商品条码时手工新增能看到
    out = _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "barcode": "MANUAL-001", "sku": "BC-1", "name": "手工条码"})
    assert out["ok"], out
    assert [r["barcode"] for r in out["rows"]] == ["MANUAL-001"]
    # 重复条码被拒
    dup = _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "barcode": "MANUAL-001"})
    assert dup["ok"] is False and "已存在" in dup["error"]
    # 条码必填
    assert _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "name": "无条码"})["ok"] is False
    # 编辑 / 删除手工行
    rid = out["rows"][0]["id"]
    ed = _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "id": rid, "barcode": "MANUAL-001", "note": "改过"})
    assert ed["rows"][0]["note"] == "改过" and ed["rows"][0]["id"] == rid
    assert _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "action": "delete", "id": rid})["ok"] is True
    assert add.list_kind("barcode_mgr")["rows"] == []


def test_barcode_mgr_product_rows_readonly_and_manual_first(cfg: dict, store: ErpStore):
    store.upsert_product("BC-2", "商品二", cost=1, price=2)
    with store._conn() as con:  # noqa: SLF001
        cols = {r["name"] for r in con.execute("PRAGMA table_info(products)").fetchall()}
        if "barcode" not in cols:  # 商品档案的条码列由商品管理那一侧迁移出来；这里补上以便造数据
            con.execute("ALTER TABLE products ADD COLUMN barcode TEXT")
        con.execute("UPDATE products SET barcode='6900000000002' WHERE sku='BC-2'")
    _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "barcode": "MANUAL-2", "name": "手工二"})
    rows = _get(cfg, "/api/erp/addon", kind="barcode_mgr")["rows"]
    assert [r["barcode"] for r in rows] == ["MANUAL-2", "6900000000002"]  # 手工行在前
    derived = rows[1]
    assert derived["from_product"] is True and derived["id"].startswith("p")
    # 商品行不能改 / 不能删（去商品信息改）
    assert "商品档案" in _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "id": derived["id"], "barcode": "X"})["error"]
    assert "商品档案" in _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "action": "delete", "id": derived["id"]})["error"]
    # 手工条码与商品条码重复也被拒
    assert "已存在" in _post(cfg, "/api/erp/addon", {"kind": "barcode_mgr", "barcode": "6900000000002"})["error"]


# ───────── 5. 价格跟踪：已隐藏列表 + 恢复 ─────────


def test_price_track_hidden_list_and_restore(cfg: dict, store: ErpStore):
    store.upsert_product("PT-1", "跟踪商品", cost=1, price=2)
    d = store.create_document(
        "inbound", partner_name="跟踪供应商", warehouse="默认仓", created_by="t",
        lines=[{"sku": "PT-1", "product_name": "跟踪商品", "qty": 5, "price": 1.25}],
    )
    store.confirm_document(int(d["id"]), user="t")

    rows = _get(cfg, "/api/erp/price-track", side="buy")["rows"]
    assert [r["sku"] for r in rows] == ["PT-1"] and rows[0]["hidden"] is False
    hk = rows[0]["hide_key"]

    # 隐藏：默认列表看不到，hidden=1 列表里有（带 hidden 标记）
    assert _post(cfg, "/api/erp/price-track/hide", {"side": "buy", "keys": [{"hide_key": hk}], "hide": True})["changed"] == 1
    assert _get(cfg, "/api/erp/price-track", side="buy")["rows"] == []
    h = _get(cfg, "/api/erp/price-track", side="buy", hidden="1")
    assert [r["sku"] for r in h["rows"]] == ["PT-1"] and h["rows"][0]["hidden"] is True and h["hidden_only"] is True
    # 另一侧（销售价）不受影响
    assert _get(cfg, "/api/erp/price-track", side="sell", hidden="1")["rows"] == []

    # 恢复
    assert _post(cfg, "/api/erp/price-track/hide", {"side": "buy", "keys": [{"hide_key": hk}], "hide": False})["changed"] == 1
    assert _get(cfg, "/api/erp/price-track", side="buy", hidden="1")["rows"] == []
    assert [r["sku"] for r in _get(cfg, "/api/erp/price-track", side="buy")["rows"]] == ["PT-1"]
    # 单据没动
    assert store.get_document(int(d["id"]))["status"] == "confirmed"


# ───────── 6. 商品分类增删改 ─────────


def _cats(cfg: dict) -> list[dict]:
    return _get(cfg, "/api/erp/product-categories")["rows"]


def test_product_category_add_rename_move_delete(cfg: dict, store: ErpStore):
    a = _post(cfg, "/api/erp/product-categories", {"name": "电子类"})
    assert a["ok"], a
    aid = a["row"]["id"]
    assert aid > 900000 and a["row"]["parent_id"] == 0 and a["row"]["level"] == 1 and a["row"]["source"] == "local"
    b = _post(cfg, "/api/erp/product-categories", {"name": "连接器类", "parent_id": aid})
    bid = b["row"]["id"]
    assert b["row"]["level"] == 2 and b["row"]["name_path"] == "电子类/连接器类"
    # 同级重名被拒；不同父级可以同名
    assert "已有分类" in _post(cfg, "/api/erp/product-categories", {"name": "连接器类", "parent_id": aid})["error"]
    assert _post(cfg, "/api/erp/product-categories", {"name": "连接器类"})["ok"] is True
    assert "不能含" in _post(cfg, "/api/erp/product-categories", {"name": "a/b"})["error"]
    assert "名称" in _post(cfg, "/api/erp/product-categories", {"name": "  "})["error"]

    # 改名：子孙路径跟着变，商品档案里按名称文本记的分类同步改名
    store.upsert_product("CAT-1", "分类商品", cost=1, price=2)
    with store._conn() as con:  # noqa: SLF001
        con.execute("UPDATE products SET category='连接器类' WHERE sku='CAT-1'")
    ren = _post(cfg, "/api/erp/product-categories", {"id": aid, "name": "电子元件"})
    assert ren["ok"] and ren["row"]["name"] == "电子元件"
    rows = {r["id"]: r for r in _cats(cfg)}
    assert rows[bid]["name_path"] == "电子元件/连接器类"
    assert rows[aid]["source"] == "local"

    # 不能移到自己的子孙下
    assert "子分类" in _post(cfg, "/api/erp/product-categories", {"id": aid, "name": "电子元件", "parent_id": bid})["error"]
    # 换父级：连接器类 → 根
    mv = _post(cfg, "/api/erp/product-categories", {"id": bid, "name": "连接器类", "parent_id": 0})
    assert "已有分类" in mv.get("error", "")  # 根下已有一个同名的，被拒
    # 删除：有子分类 / 有商品都不让删
    assert "子分类" in _post(cfg, "/api/erp/product-categories/delete", {"id": aid})["error"]
    assert "1 个商品" in _post(cfg, "/api/erp/product-categories/delete", {"id": bid})["error"]
    with store._conn() as con:  # noqa: SLF001
        con.execute("UPDATE products SET category='' WHERE sku='CAT-1'")
    assert _post(cfg, "/api/erp/product-categories/delete", {"id": bid})["ok"] is True
    assert _post(cfg, "/api/erp/product-categories/delete", {"id": aid})["ok"] is True
    assert aid not in {r["id"] for r in _cats(cfg)}
    assert "未分类" in _post(cfg, "/api/erp/product-categories/delete", {"id": 0})["error"]
    assert _post(cfg, "/api/erp/product-categories/delete", {"id": 123456789})["ok"] is False


def test_product_category_move_siblings_and_gjp_rows_untouched(cfg: dict, store: ErpStore):
    from zezong.goods_store import GoodsStore

    g = GoodsStore(cfg)
    g.upsert_categories([{"CID": 10, "CName": "管家婆分类", "ParID": 0, "CLevel": 1, "NameLine": "管家婆分类", "COrder": 0}])
    a = _post(cfg, "/api/erp/product-categories", {"name": "本地一"})["row"]["id"]
    b = _post(cfg, "/api/erp/product-categories", {"name": "本地二"})["row"]["id"]
    order = [r["id"] for r in _cats(cfg) if r["parent_id"] == 0]
    assert order.index(a) < order.index(b)
    rows = _post(cfg, "/api/erp/product-categories/move", {"id": b, "direction": "up"})["rows"]
    order2 = [r["id"] for r in rows if r["parent_id"] == 0]
    assert order2.index(b) < order2.index(a)
    # 管家婆同步下来的分类 source 为空；新增本地分类不会覆盖它
    synced = next(r for r in _cats(cfg) if r["id"] == 10)
    assert synced["name"] == "管家婆分类" and synced["source"] == ""
    # 旧调用方：GET 列表仍可用，旧字段都在
    assert {"id", "parent_id", "name", "level", "name_path", "sort_order"} <= set(synced)


# ───────── 7. 会计科目 / 进货走势：接口本来就有（评估时 biz-report 里查不到是看错了入口），这里用测试锁住口径 ─────────


def test_archive_acct_crud_and_tree(cfg: dict, store: ErpStore):
    rows = _get(cfg, "/api/erp/archives/acct")["rows"]
    assert rows and {"id", "code", "name", "direction", "category", "parent_code", "status", "depth"} <= set(rows[0])
    out = _post(cfg, "/api/erp/archives/acct", {"code": "9901", "name": "测试科目", "direction": "借方", "category": "asset", "parent_code": ""})
    assert out["ok"], out
    rid = out["row"]["id"]
    ch = _post(cfg, "/api/erp/archives/acct/child", {"parent_id": rid, "code": "990101", "name": "测试子科目", "direction": "借方"})
    assert ch["ok"] and ch["row"]["parent_code"] == "9901"
    assert any(r["name"] == "测试子科目" and r["depth"] >= 1 for r in _get(cfg, "/api/erp/archives/acct")["rows"])
    assert _post(cfg, "/api/erp/archives/acct/delete", {"id": ch["row"]["id"]})["ok"] is True
    assert _post(cfg, "/api/erp/archives/acct/delete", {"id": rid})["ok"] is True


def test_purchase_report_daily_trend_by_granularity(cfg: dict, store: ErpStore):
    store.upsert_product("TR-1", "走势商品", cost=1, price=2)
    d = store.create_document(
        "inbound", partner_name="走势供应商", warehouse="默认仓", created_by="t",
        lines=[{"sku": "TR-1", "product_name": "走势商品", "qty": 10, "price": 3}],
    )
    store.confirm_document(int(d["id"]), user="t")
    r = store.create_document(
        "purchase_return", partner_name="走势供应商", warehouse="默认仓", created_by="t",
        lines=[{"sku": "TR-1", "product_name": "走势商品", "qty": 2, "price": 3}],
    )
    store.confirm_document(int(r["id"]), user="t", force_zero_amount=True)
    out = _get(cfg, "/api/erp/purchase-report", kind="daily", period="all", granularity="day")
    assert out["ok"] and out["rows"][0]["in_amt"] == pytest.approx(30)
    row = out["rows"][0]
    assert row["ret_amt"] == pytest.approx(6) and row["purchase_amt"] == pytest.approx(24) and row["purchase_qty"] == pytest.approx(8)
    assert out["totals"]["purchase_amt"] == pytest.approx(24)
    month = _get(cfg, "/api/erp/purchase-report", kind="daily", period="all", granularity="month")["rows"][0]
    assert len(month["day"]) == 7  # YYYY-MM
    # 草稿不计
    store.create_document("inbound", partner_name="走势供应商", warehouse="默认仓", created_by="t",
                          lines=[{"sku": "TR-1", "product_name": "走势商品", "qty": 99, "price": 3}])
    assert _get(cfg, "/api/erp/purchase-report", kind="daily", period="all", granularity="day")["totals"]["purchase_amt"] == pytest.approx(24)
