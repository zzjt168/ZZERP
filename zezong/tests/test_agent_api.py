"""Agent 稳定只读 API · JSON 契约（复用现有经营逻辑，不平行造数）。"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from zezong.agent_api import (
    AGENT_TOOLS,
    AGENT_WRITE_PATHS,
    API_PREFIX,
    agent_ar_collection,
    agent_data_watermark,
    agent_delivery_risks,
    agent_issue_disposition,
    agent_kill_approve,
    agent_kill_oplog,
    agent_kill_plan,
    agent_kill_reject,
    agent_kill_resolve,
    agent_kill_status,
    agent_kitting,
    agent_list_issues,
    handle_agent_get,
    handle_agent_index,
    handle_agent_post,
    handle_agent_write_rejected,
)
from zezong.erp_store import ErpStore
from zezong.essence_loop import reset_essence_store


def setup_function() -> None:
    reset_essence_store()


def _temp_cfg(tmp_path: Path) -> dict:
    hub = tmp_path / "hub"
    hub.mkdir(parents=True, exist_ok=True)
    return {"data_hub": str(hub), "app_name": "test"}


def _assert_envelope(body: dict, *, tool: str) -> None:
    assert body["ok"] is True
    assert body["api"] == "agent"
    assert body["version"] == 1
    assert body["tool"] == tool
    assert body["readonly"] is True
    assert body["writes_source_erp"] is False


def test_agent_index_lists_tools() -> None:
    body = handle_agent_index()
    _assert_envelope(body, tool="index")
    paths = {t["path"] for t in body["tools"]}
    assert f"{API_PREFIX}/issues" in paths
    assert f"{API_PREFIX}/ar/collection" in paths
    assert f"{API_PREFIX}/kitting" in paths
    assert f"{API_PREFIX}/delivery-risks" in paths
    assert f"{API_PREFIX}/data-watermark" in paths
    assert f"{API_PREFIX}/kill/plan" in paths
    assert f"{API_PREFIX}/kill/approve" in paths
    assert f"{API_PREFIX}/kill/reject" in paths
    assert f"{API_PREFIX}/kill/resolve" in paths
    assert f"{API_PREFIX}/issues/disposition" in paths
    assert len(AGENT_TOOLS) >= 10
    assert any("不写原 ERP" in x or "禁止写原 ERP" in x for x in body["red_lines"])
    assert f"{API_PREFIX}/kill/approve" in AGENT_WRITE_PATHS


def test_agent_issues_stable_fields() -> None:
    body = agent_list_issues(cfg={}, user="tester", query={"limit": ["20"]})
    _assert_envelope(body, tool="issues")
    assert body["count"] >= 1
    assert len(body["items"]) >= 1
    urg = [float(x["urgency"]) for x in body["items"]]
    assert urg == sorted(urg, reverse=True)
    top = body["items"][0]
    assert top["id"]
    assert top["summary"]
    assert "evidence_ref" in top
    assert top["writes_source_erp"] is False
    assert "/api/erp/essence/issues" in body["reuses"]


def test_agent_ar_collection_contract(tmp_path: Path) -> None:
    cfg = _temp_cfg(tmp_path)
    body = agent_ar_collection(cfg=cfg, user="tester", query={"days": ["30"], "limit": ["20"]})
    _assert_envelope(body, tool="ar_collection")
    assert "items" in body
    assert body["days"] == 30
    assert "/api/erp/ar-collection-list" in body["reuses"]
    for it in body["items"]:
        assert it["id"]
        assert "urgency" in it
        assert "summary" in it
        assert it["evidence_ref"]["kind"] == "ar_collection"
        assert it["writes_source_erp"] is False


def test_agent_kitting_and_delivery_with_seed(tmp_path: Path) -> None:
    cfg = _temp_cfg(tmp_path)
    store = ErpStore(cfg)
    today = date.today()
    overdue = (today - timedelta(days=4)).isoformat()
    soon = (today + timedelta(days=2)).isoformat()
    doc = store.create_document(
        "so",
        partner_name="Agent测试客户",
        warehouse="默认仓",
        created_by="tester",
        delivery_date=overdue,
        lines=[{"sku": "SKU-AGENT-1", "product_name": "Agent缺料料", "qty": 100, "price": 9}],
    )
    store.confirm_document(int(doc["id"]), user="tester")
    with store._conn() as con:  # noqa: SLF001
        con.execute(
            "UPDATE documents SET gjp_state=? WHERE id=?",
            ("部分调用", int(doc["id"])),
        )
    doc2 = store.create_document(
        "so",
        partner_name="临期客户乙",
        warehouse="默认仓",
        created_by="tester",
        delivery_date=soon,
        lines=[{"sku": "SKU-AGENT-2", "product_name": "临期料", "qty": 5, "price": 3}],
    )
    store.confirm_document(int(doc2["id"]), user="tester")
    with store._conn() as con:  # noqa: SLF001
        con.execute(
            "UPDATE documents SET gjp_state=? WHERE id=?",
            ("部分调用", int(doc2["id"])),
        )

    kit = agent_kitting(cfg=cfg, user="tester", query={"limit": ["20"]})
    _assert_envelope(kit, tool="kitting")
    assert kit["count"] >= 1
    assert kit["items"][0]["id"].startswith("kit_")
    assert kit["items"][0]["evidence_ref"]["kind"] == "kitting_shortage"
    assert float(kit["items"][0]["short_qty"]) > 0

    by_order = agent_kitting(
        cfg=cfg,
        user="tester",
        query={"doc_no": [str(doc["doc_no"])], "limit": ["20"]},
    )
    _assert_envelope(by_order, tool="kitting")
    assert by_order["doc_no"] == doc["doc_no"]
    assert all(doc["doc_no"] in (it.get("doc_nos") or []) for it in by_order["items"])

    due = agent_delivery_risks(
        cfg=cfg,
        user="tester",
        query={"due_soon_days": ["3"], "limit": ["50"]},
    )
    _assert_envelope(due, tool="delivery_risk")
    assert int(due["overdue_n"]) + int(due["due_soon_n"]) >= 1
    assert due["disclaimer"]
    for it in due["items"]:
        assert it["id"]
        assert it["summary"]
        assert it["evidence_ref"]["kind"] == "delivery_risk"


def test_agent_data_watermark_contract() -> None:
    body = agent_data_watermark(cfg={}, user="tester", query={})
    _assert_envelope(body, tool="data_watermark")
    assert "cover_pct" in body
    assert "last_sync_at" in body
    assert "fail_reason" in body
    assert "summary" in body
    assert "cover_pct" in body["summary"]
    assert body["summary"]["last_sync_at"] == body["last_sync_at"]
    assert "/api/erp/gjp/sync_status" in body["reuses"]


def test_handle_agent_get_routes_and_unknown() -> None:
    idx = handle_agent_get("/api/agent/v1", {}, {}, "u")
    assert idx["tool"] == "index"
    issues = handle_agent_get("/api/agent/v1/issues", {"limit": ["5"]}, {}, "u")
    assert issues["tool"] == "issues"
    bad = handle_agent_get("/api/agent/v1/nope", {}, {}, "u")
    assert bad["ok"] is False
    assert "没有这个" in bad["error"]
    rej = handle_agent_write_rejected("/api/agent/v1/issues")
    assert rej["ok"] is False
    assert rej["writes_source_erp"] is False
    assert "不允许" in rej["error"] or "只读" in rej["error"]


def test_agent_kill_gate_approve_reject_resolve_and_oplog() -> None:
    locked = agent_kill_plan(cfg={}, user="tester")
    assert locked["ok"] is False
    assert locked["writes_source_erp"] is False
    assert "采纳" in str(locked.get("error") or "")

    issues = agent_list_issues(cfg={}, user="tester", query={"limit": ["5"]})
    iid = issues["items"][0]["id"]
    disp = agent_issue_disposition(
        cfg={},
        user="tester",
        body={"issue_id": iid, "action": "adopt"},
    )
    assert disp["ok"] is True
    assert disp["readonly"] is False
    assert disp["writes_source_erp"] is False
    assert disp["step3_unlocked"] is True

    plan = agent_kill_plan(cfg={}, user="tester")
    _assert_envelope(plan, tool="kill_plan")
    assert plan["readonly_before_approve"] is True
    assert plan["plan"]["status"] == "draft"
    assert plan["plan"]["progress_pct"] == 0

    st = agent_kill_status(cfg={}, user="tester")
    _assert_envelope(st, tool="kill_status")
    assert st["unlocked"] is True
    assert st["plan"]["status"] == "draft"

    rej = agent_kill_reject(cfg={}, user="tester", body={})
    assert rej["ok"] is True
    assert rej["readonly"] is False
    assert rej["writes_source_erp"] is False
    assert rej["plan"]["status"] == "cancelled"
    assert rej["side_effects"] == "none"

    # 驳回后再次拉方案应重建 draft
    plan2 = agent_kill_plan(cfg={}, user="tester")
    assert plan2["ok"] is True
    assert plan2["plan"]["status"] == "draft"

    appr = agent_kill_approve(cfg={}, user="tester", body={})
    assert appr["ok"] is True
    assert appr["writes_source_erp"] is False
    assert appr["side_effects"] == "zezong_tasks_only"
    assert appr["plan"]["progress_pct"] > 0
    assert appr["plan"]["status"] in {"pending_confirm", "in_progress", "executing", "landed"}

    done = agent_kill_resolve(cfg={}, user="tester", body={})
    assert done["ok"] is True
    assert done["plan"]["status"] == "resolved"
    assert done["plan"]["progress_pct"] == 100
    assert done["writes_source_erp"] is False

    log = agent_kill_oplog(cfg={}, user="tester", query={"limit": ["50"]})
    _assert_envelope(log, tool="kill_oplog")
    assert log["count"] >= 1
    assert "export_text" in log
    assert "writes_source_erp" in log["export_text"]
    assert all(x["writes_source_erp"] is False for x in log["items"])

    bad_post = handle_agent_post("/api/agent/v1/issues", {}, {}, "tester")
    assert bad_post["ok"] is False
    assert bad_post["tool"] == "write_rejected"
