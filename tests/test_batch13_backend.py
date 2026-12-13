"""第十三批后端：账套备份 / 还原 / 系统初始化 + 成本重算前备份点 + 结存只读视图。全部在 tmp 一次性库里跑。"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from zezong import backup_store as bk
from zezong.erp_api import handle_erp_get, handle_erp_post
from zezong.erp_store import ErpStore, erp_db_path
from zezong.goods_store import GoodsStore

OWNER = "张正博"
CEO = "陈犇"
RESTORE = {"confirm": "确认还原", "ack": True}
INIT = {"confirm": "确认初始化", "db_name": "zezong_erp.db"}


@pytest.fixture()
def cfg(tmp_path: Path) -> dict:
    return {"data_hub": str(tmp_path)}


@pytest.fixture()
def store(cfg: dict) -> ErpStore:
    s = ErpStore(cfg)
    GoodsStore(cfg)
    return s


def _get(cfg: dict, path: str, user: str = OWNER, **q: str) -> dict:
    return handle_erp_get(path, {k: [v] for k, v in q.items()}, cfg, user)


def _post(cfg: dict, path: str, body: dict, user: str = OWNER) -> dict:
    return handle_erp_post(path, body, cfg, user)


def _restore(cfg: dict, backup_id: str) -> dict:
    return _post(cfg, "/api/erp/system/backups/restore", {"id": backup_id, **RESTORE})


def _stocked(store: ErpStore, sku: str, qty: float, price: float = 2.0) -> None:
    store.upsert_product(sku, f"测{sku}", cost=price, price=price * 2)
    d = store.create_document(
        "other_in", partner_name="", warehouse="默认仓", created_by="t",
        lines=[{"sku": sku, "product_name": f"测{sku}", "qty": qty, "price": price}],
    )
    store.confirm_document(int(d["id"]), user="t")


def _count(cfg: dict, table: str) -> int:
    con = sqlite3.connect(str(erp_db_path(cfg)))
    try:
        return int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    finally:
        con.close()


def _cost(cfg: dict, sku: str) -> float:
    con = sqlite3.connect(str(erp_db_path(cfg)))
    try:
        return float(con.execute("SELECT cost FROM products WHERE sku=?", (sku,)).fetchone()[0])
    finally:
        con.close()


def _set_cost(cfg: dict, sku: str, cost: float) -> None:
    con = sqlite3.connect(str(erp_db_path(cfg)))
    con.execute("UPDATE products SET cost=? WHERE sku=?", (cost, sku))
    con.commit()
    con.close()


def _inbound(store: ErpStore, sku: str, qty: float, price: float) -> None:
    d = store.create_document(
        "inbound", partner_name="供", warehouse="默认仓", created_by="t",
        lines=[{"sku": sku, "product_name": f"测{sku}", "qty": qty, "price": price}],
    )
    store.confirm_document(int(d["id"]), user="t")


# ───────── 备份 ─────────


def test_backup_create_and_list(cfg, store):
    _stocked(store, "B1", 5)
    r = _post(cfg, "/api/erp/system/backups", {"label": "月结前"})
    assert r["ok"], r
    b = r["backup"]
    assert b["kind"] == "manual" and b["label"] == "月结前"
    assert b["counts"]["products"] == 1 and b["counts"]["documents"] == 1
    assert b["sha256"] and b["size"] > 0
    lst = _get(cfg, "/api/erp/system/backups")
    assert lst["ok"] and [x["id"] for x in lst["rows"]] == [b["id"]]
    assert lst["current"]["db_name"] == "zezong_erp.db"
    assert lst["events"][0]["action"] == "backup"
    assert not list(bk.backup_dir(cfg).glob("*.part"))


def test_backup_endpoints_owner_only(cfg, store):
    for r in (
        _get(cfg, "/api/erp/system/backups", user=CEO),
        _get(cfg, "/api/erp/system/init-status", user=CEO),
        _post(cfg, "/api/erp/system/backups", {}, user=CEO),
        _post(cfg, "/api/erp/system/backups/restore", {"id": "x", **RESTORE}, user=CEO),
        _post(cfg, "/api/erp/system/init", {"mode": "business", **INIT}, user=CEO),
    ):
        assert r["ok"] is False and r["need"] == "erp.operators"
    assert not list(bk.backup_dir(cfg).glob("zezong_erp-*.db"))


# ───────── 还原 ─────────


def test_restore_roundtrip_and_pre_restore_point(cfg, store):
    _stocked(store, "R1", 3)
    b = _post(cfg, "/api/erp/system/backups", {"label": "基线"})["backup"]
    _stocked(store, "R2", 7)
    assert _count(cfg, "products") == 2

    pv = _get(cfg, "/api/erp/system/backups/restore-preview", id=b["id"])
    assert pv["ok"] and pv["will_backup_first"]
    by = {r["key"]: r for r in pv["rows"]}
    assert by["products"]["current"] == 2 and by["products"]["backup"] == 1
    assert any("新增了约 1 张单据" in w for w in pv["warnings"])

    r = _restore(cfg, b["id"])
    assert r["ok"], r
    assert _count(cfg, "products") == 1 and _count(cfg, "documents") == 1
    pre = r["pre_backup"]
    assert pre["kind"] == "pre_restore" and pre["counts"]["products"] == 2

    back = _restore(cfg, pre["id"])
    assert back["ok"], back
    assert _count(cfg, "products") == 2
    _stocked(ErpStore(cfg), "R3", 1)
    assert _count(cfg, "products") == 3


def test_restore_requires_confirm_word_and_ack(cfg, store):
    _stocked(store, "C1", 1)
    b = _post(cfg, "/api/erp/system/backups", {})["backup"]
    _stocked(store, "C2", 1)
    for body in (
        {"id": b["id"]},
        {"id": b["id"], "confirm": "确认", "ack": True},
        {"id": b["id"], "confirm": "确认还原", "ack": False},
    ):
        r = _post(cfg, "/api/erp/system/backups/restore", body)
        assert r["ok"] is False
    assert _count(cfg, "products") == 2
    assert [x["kind"] for x in bk.list_backups(cfg)] == ["manual"]


@pytest.mark.parametrize("bad", ["../zezong_erp", "zezong_erp-20260101-000000-manual.db", "", "x", "zezong_erp-1-2-manual"])
def test_restore_rejects_bad_ids(cfg, store, bad):
    r = _restore(cfg, bad)
    assert r["ok"] is False


def test_restore_rejects_corrupt_or_tampered_backup(cfg, store):
    _stocked(store, "T1", 1)
    b = _post(cfg, "/api/erp/system/backups", {})["backup"]
    p = bk.backup_dir(cfg) / f"{b['id']}.db"
    _stocked(store, "T2", 1)

    con = sqlite3.connect(str(p))
    con.execute("UPDATE products SET name='被改' WHERE sku='T1'")
    con.commit()
    con.close()
    r = _restore(cfg, b["id"])
    assert r["ok"] is False and "校验和" in r["error"]

    p.write_bytes(p.read_bytes()[:1000])
    r = _restore(cfg, b["id"])
    assert r["ok"] is False
    assert _count(cfg, "products") == 2


def test_restore_older_schema_gets_migrated(cfg, store):
    _stocked(store, "M1", 1)
    b = _post(cfg, "/api/erp/system/backups", {})["backup"]
    p = bk.backup_dir(cfg) / f"{b['id']}.db"
    con = sqlite3.connect(str(p))
    con.execute("ALTER TABLE documents DROP COLUMN delivery_date")
    con.commit()
    con.close()
    meta = p.with_suffix(".json")
    m = json.loads(meta.read_text(encoding="utf-8"))
    m["sha256"] = bk._sha256(p)  # noqa: SLF001
    meta.write_text(json.dumps(m), encoding="utf-8")
    r = _restore(cfg, b["id"])
    assert r["ok"], r
    con = sqlite3.connect(str(erp_db_path(cfg)))
    cols = {x[1] for x in con.execute("PRAGMA table_info(documents)")}
    con.close()
    assert "delivery_date" in cols


# ───────── 系统初始化 ─────────


def test_init_status_and_preview(cfg, store):
    s = _get(cfg, "/api/erp/system/init-status")
    assert s["ok"] and s["has_business"] is False and s["has_archives"] is False
    _stocked(store, "I1", 4)
    s = _get(cfg, "/api/erp/system/init-status")
    assert s["has_business"] is True and s["has_archives"] is True and s["db_name"] == "zezong_erp.db"
    assert s["confirm_word"] == "确认初始化"
    pv = _get(cfg, "/api/erp/system/init-preview", mode="business")
    t = {r["table"]: r["rows"] for r in pv["rows"]}
    assert t["documents"] == 1 and t["inventory"] == 1 and "products" not in t
    pv_all = _get(cfg, "/api/erp/system/init-preview", mode="all")
    assert {"products", "partners"} <= {r["table"] for r in pv_all["rows"]}
    assert _get(cfg, "/api/erp/system/init-preview", mode="nope")["ok"] is False
    assert _count(cfg, "documents") == 1


def test_init_guards(cfg, store):
    _stocked(store, "G1", 1)
    base = {"mode": "business", **INIT, "ack_business": True}
    for patch in (
        {"confirm": ""},
        {"confirm": "确认"},
        {"db_name": "other.db"},
        {"db_name": ""},
        {"ack_business": False},
        {"mode": "bogus"},
        {"mode": "all", "ack_archives": False},
    ):
        r = _post(cfg, "/api/erp/system/init", {**base, **patch})
        assert r["ok"] is False, patch
    assert _count(cfg, "documents") == 1 and _count(cfg, "products") == 1
    assert not list(bk.backup_dir(cfg).glob("zezong_erp-*.db"))


def test_init_business_keeps_archives_and_settings(cfg, store):
    _stocked(store, "K1", 4)
    store.set_setting("warehouses", ["默认仓", "二仓"])
    store.stock_closing_snapshot()
    assert store.get_setting("stock_closings")
    r = _post(cfg, "/api/erp/system/init", {"mode": "business", **INIT, "ack_business": True})
    assert r["ok"], r
    assert r["deleted"]["documents"] == 1 and r["deleted"]["inventory"] == 1
    assert r["pre_backup"]["kind"] == "pre_init" and r["pre_backup"]["counts"]["documents"] == 1
    assert _count(cfg, "documents") == 0 and _count(cfg, "document_lines") == 0 and _count(cfg, "inventory") == 0
    assert _count(cfg, "stock_moves") == 0
    assert _count(cfg, "products") == 1
    assert store.get_setting("warehouses") == ["默认仓", "二仓"]
    assert not store.get_setting("stock_closings")
    assert store.next_doc_no("other_in").endswith("0001")
    back = _restore(cfg, r["pre_backup"]["id"])
    assert back["ok"] and _count(cfg, "documents") == 1


def test_init_all_clears_archives_too(cfg, store):
    _stocked(store, "A1", 2)
    r = _post(cfg, "/api/erp/system/init", {"mode": "all", **INIT, "ack_business": True, "ack_archives": True})
    assert r["ok"], r
    assert _count(cfg, "products") == 0 and _count(cfg, "documents") == 0
    assert r["pre_backup"]["counts"]["products"] == 1


def test_init_empty_account_needs_no_business_ack(cfg, store):
    r = _post(cfg, "/api/erp/system/init", {"mode": "business", **INIT})
    assert r["ok"] and r["total_deleted"] == 0


def test_init_failure_rolls_back_atomically(cfg, store):
    _stocked(store, "F1", 2)
    con = sqlite3.connect(str(erp_db_path(cfg)))
    con.execute("CREATE TRIGGER no_del_inv BEFORE DELETE ON inventory BEGIN SELECT RAISE(ABORT,'blocked'); END")
    con.commit()
    con.close()
    r = _post(cfg, "/api/erp/system/init", {"mode": "business", **INIT, "ack_business": True})
    assert r["ok"] is False and "已回滚" in r["error"]
    assert _count(cfg, "documents") == 1 and _count(cfg, "inventory") == 1 and _count(cfg, "document_lines") == 1
    ev = _get(cfg, "/api/erp/system/backups")["events"]
    assert ev[0]["action"] == "init" and ev[0]["ok"] is False and ev[0]["pre_backup"]


# ───────── 成本重算前备份点 / 结存 ─────────


def test_cost_recalc_with_backup_point_and_revert(cfg, store):
    store.upsert_product("CR1", "测CR1", cost=1.0, price=9)
    store.upsert_product("CR2", "测CR2", cost=5.0, price=9)
    _inbound(store, "CR1", 10, 4.0)
    _inbound(store, "CR2", 10, 5.0)
    _set_cost(cfg, "CR1", 1.0)
    _set_cost(cfg, "CR2", 5.0)
    pv = _get(cfg, "/api/erp/stock/cost-recalc", dry="1")
    assert pv["ok"] and pv["dry_run"] and pv["count"] == 2 and pv["changed"] == 1
    assert pv["rows"][0]["sku"] == "CR1"
    assert _cost(cfg, "CR1") == 1.0

    r = _post(cfg, "/api/erp/stock/cost-recalc", {"dry_run": False, "backup": True})
    assert r["ok"] and r["updated"] == 1 and r["backup"]["kind"] == "pre_cost_recalc"
    assert _cost(cfg, "CR1") == 4.0

    back = _restore(cfg, r["backup"]["id"])
    assert back["ok"] and _cost(cfg, "CR1") == 1.0


def test_cost_recalc_without_backup_flag_keeps_legacy_behaviour(cfg, store):
    store.upsert_product("CR3", "测CR3", cost=1.0, price=9)
    _inbound(store, "CR3", 10, 3.0)
    _set_cost(cfg, "CR3", 1.0)
    r = _post(cfg, "/api/erp/stock/cost-recalc", {"dry_run": False}, user=CEO)
    assert r["ok"] and r["updated"] == 1 and "backup" not in r
    assert not list(bk.backup_dir(cfg).glob("zezong_erp-*.db"))


def test_dry_run_with_backup_flag_does_not_backup(cfg, store):
    r = _post(cfg, "/api/erp/stock/cost-recalc", {"dry_run": True, "backup": True})
    assert r["ok"] and "backup" not in r
    assert not list(bk.backup_dir(cfg).glob("zezong_erp-*.db"))


def test_cost_recalc_backup_failure_blocks_recalc(cfg, store, monkeypatch):
    store.upsert_product("CR4", "测CR4", cost=1.0, price=9)
    _inbound(store, "CR4", 10, 3.0)
    _set_cost(cfg, "CR4", 1.0)

    def boom(*a, **k):
        raise bk.BackupError("磁盘已满")

    monkeypatch.setattr(bk, "create_backup", boom)
    r = _post(cfg, "/api/erp/stock/cost-recalc", {"dry_run": False, "backup": True})
    assert r["ok"] is False and "成本未被改动" in r["error"]
    assert _cost(cfg, "CR4") == 1.0


def test_closing_status_readonly_and_snapshot(cfg, store):
    s0 = _get(cfg, "/api/erp/stock/closing", user=CEO)
    assert s0["ok"] and s0["history"] == [] and s0["latest"]["lines"] == 0 and s0["preview"]["lines"] == 0
    _stocked(store, "S1", 5, 3.0)
    s1 = _get(cfg, "/api/erp/stock/closing", user=CEO)
    assert s1["preview"] == {"lines": 1, "stock_amt": 15.0}
    assert s1["history"] == []
    snap = _post(cfg, "/api/erp/stock/closing", {}, user=CEO)
    assert snap["ok"] and snap["lines"] == 1 and snap["stock_amt"] == 15.0
    s2 = _get(cfg, "/api/erp/stock/closing", user=CEO)
    assert len(s2["history"]) == 1 and s2["latest"]["lines"] == 1 and s2["latest"]["rows"][0]["sku"] == "S1"


def test_restore_backup_without_adjust_tables_still_serves_adjust_docs(cfg, store):
    """第十二批之前的旧备份里没有 adjust_docs / adjust_lines：还原后调价单接口照常可用。"""
    _stocked(store, "N1", 1)
    _get(cfg, "/api/erp/adjust-docs", kind="price")
    b = _post(cfg, "/api/erp/system/backups", {})["backup"]
    p = bk.backup_dir(cfg) / f"{b['id']}.db"
    con = sqlite3.connect(str(p))
    con.execute("DROP TABLE adjust_lines")
    con.execute("DROP TABLE adjust_docs")
    con.commit()
    con.close()
    meta = p.with_suffix(".json")
    m = json.loads(meta.read_text(encoding="utf-8"))
    m["sha256"] = bk._sha256(p)  # noqa: SLF001
    meta.write_text(json.dumps(m), encoding="utf-8")
    assert _restore(cfg, b["id"])["ok"]
    r = _get(cfg, "/api/erp/adjust-docs", kind="price")
    assert r["ok"] and r["rows"] == []
