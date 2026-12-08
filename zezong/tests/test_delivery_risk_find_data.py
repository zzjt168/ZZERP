"""交期风险进找方向 + 找数据卡会话字段（优化清单 #4 / #8）。"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from zezong.erp_store import ErpStore
from zezong.essence_loop import (
    get_issue_evidence,
    get_loop_status,
    list_issues_with_disposition,
    reset_essence_store,
)


def setup_function() -> None:
    reset_essence_store()


def _temp_cfg(tmp_path: Path) -> dict:
    # ErpStore 走 data_hub/_系统/zezong_erp.db（忽略 database_path）
    hub = tmp_path / "hub"
    hub.mkdir(parents=True, exist_ok=True)
    return {"data_hub": str(hub), "app_name": "test"}


def _seed_open_orders(store: ErpStore) -> None:
    today = date.today()
    overdue = (today - timedelta(days=5)).isoformat()
    soon = (today + timedelta(days=2)).isoformat()
    later = (today + timedelta(days=20)).isoformat()

    def _mk(partner: str, delivery: str, *, confirm: bool = True) -> dict:
        doc = store.create_document(
            "so",
            partner_name=partner,
            warehouse="默认仓",
            created_by="tester",
            delivery_date=delivery,
            lines=[{"sku": "SKU-DUE-1", "product_name": "交期测试料", "qty": 10, "price": 12}],
        )
        if confirm:
            store.confirm_document(int(doc["id"]), user="tester")
            with store._conn() as con:  # noqa: SLF001
                con.execute(
                    "UPDATE documents SET gjp_state=? WHERE id=?",
                    ("部分调用", int(doc["id"])),
                )
        return doc

    _mk("逾期客户甲", overdue)
    _mk("临期客户乙", soon)
    _mk("远期客户丙", later)


def test_delivery_risk_report_overdue_and_due_soon(tmp_path: Path) -> None:
    store = ErpStore(_temp_cfg(tmp_path))
    _seed_open_orders(store)
    rep = store.delivery_risk_report(due_soon_days=3, limit=20)
    assert rep["ok"] is True
    assert rep["writes_source_erp"] is False
    assert "非自动排产" in str(rep.get("disclaimer") or rep.get("note") or "")
    assert int(rep["overdue_n"]) >= 1
    assert int(rep["due_soon_n"]) >= 1
    assert int(rep["total_risk_n"]) >= 2
    risks = {x["risk"] for x in rep["items"]}
    assert "overdue" in risks
    assert "due_soon" in risks
    for it in rep["items"]:
        assert it.get("doc_no")
        assert it.get("delivery_date")
        assert it.get("urgency") is not None


def test_find_dir_includes_delivery_risk(tmp_path: Path) -> None:
    cfg = _temp_cfg(tmp_path)
    store = ErpStore(cfg)
    _seed_open_orders(store)
    listing = list_issues_with_disposition(cfg=cfg)
    assert listing["ok"] is True
    cats = {str(it.get("category")) for it in listing["items"]}
    assert "delivery_risk" in cats
    due = next(it for it in listing["items"] if it.get("category") == "delivery_risk")
    assert "非自动排产" in str(due.get("summary") or "") + str(due.get("boss_hint") or "")
    ev = get_issue_evidence(issue_id=due["issue_id"], cfg=cfg)
    assert ev["ok"] is True
    assert ev["writes_source_erp"] is False
    assert ev.get("detail_kind") == "delivery_risk"
    assert (ev.get("detail") or {}).get("items")


def test_find_data_session_expired_plain_hint() -> None:
    st = get_loop_status(
        sync_summary={
            "cover_pct": 91.0,
            "latest_sync": "2026-12-08 10:00:00",
            "gaps": [{"kind": "so", "label": "销售订单", "empty": 2, "total": 10, "cover_pct": 80}],
            "session_expired": True,
            "session_hint": "同步登录已过期，复制暂时停了。请在电脑 Cursor 右侧浏览器重新登录后再点「立即同步」。",
        }
    )
    assert st["ok"] is True
    fd = st["find_data"]
    assert fd["session_expired"] is True
    assert "过期" in str(fd.get("session_hint") or "")
    assert fd["show_gaps_link"] is True
    assert fd["cover_pct"] == 91.0
