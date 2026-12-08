"""AI 闭环人审闸门 · 泽众侧（采纳/忽略/批准/驳回 · 禁写原 ERP）。"""

from __future__ import annotations

from zezong.essence_loop import (
    approve_plan,
    get_loop_status,
    get_oplog,
    get_or_build_plan,
    list_issues_with_disposition,
    reject_plan,
    reset_essence_store,
    set_disposition,
)


def setup_function() -> None:
    reset_essence_store()


def test_step3_locked_until_adopt() -> None:
    listing = list_issues_with_disposition()
    assert listing["writes_source_erp"] is False
    assert listing["step3_unlocked"] is False
    assert listing["count"] >= 1

    plan = get_or_build_plan()
    assert plan["ok"] is False
    assert "采纳" in str(plan.get("error") or "")

    first = listing["items"][0]["issue_id"]
    set_disposition(issue_id=first, action="ignore")
    assert list_issues_with_disposition()["step3_unlocked"] is False

    set_disposition(issue_id=first, action="adopt")
    listing2 = list_issues_with_disposition()
    assert listing2["step3_unlocked"] is True
    assert listing2["adopted_count"] >= 1


def test_approve_rejects_before_adopt_and_executes_after() -> None:
    listing = list_issues_with_disposition()
    iid = listing["items"][0]["issue_id"]

    bad = approve_plan()
    assert bad["ok"] is False

    set_disposition(issue_id=iid, action="adopt")
    draft = get_or_build_plan()
    assert draft["ok"] is True
    assert draft["plan"]["status"] == "draft"
    assert draft["plan"]["writes_source_erp"] is False
    assert draft["readonly_before_approve"] is True

    ok = approve_plan()
    assert ok["ok"] is True
    assert ok["writes_source_erp"] is False
    assert ok["plan"]["status"] in {"pending_confirm", "in_progress", "landed", "executing"}
    assert ok["plan"]["progress_pct"] > 0


def test_reject_cancels_without_execute() -> None:
    listing = list_issues_with_disposition()
    set_disposition(issue_id=listing["items"][0]["issue_id"], action="adopt")
    rej = reject_plan()
    assert rej["ok"] is True
    assert rej["plan"]["status"] == "cancelled"
    assert rej["writes_source_erp"] is False

    log = get_oplog()
    actions = {r["action"] for r in log["items"]}
    assert "adopt" in actions
    assert "reject" in actions
    assert all(r.get("writes_source_erp") is False for r in log["items"])
    assert "writes_source_erp" in (log.get("export_text") or "")
    assert "false" in (log.get("export_text") or "")


def test_resolve_after_approve_and_blocked_before() -> None:
    from zezong.essence_loop import resolve_plan

    listing = list_issues_with_disposition()
    iid = listing["items"][0]["issue_id"]
    set_disposition(issue_id=iid, action="adopt")
    bad = resolve_plan()
    assert bad["ok"] is False
    assert "批准" in str(bad.get("error") or "")

    ok = approve_plan()
    assert ok["ok"] is True
    done = resolve_plan()
    assert done["ok"] is True
    assert done["plan"]["status"] == "resolved"
    assert done["plan"]["progress_pct"] == 100
    assert done["writes_source_erp"] is False


def test_loop_status_flags() -> None:
    st = get_loop_status(sync_summary={"cover_pct": 88.5, "latest_sync": "2026-11-22 10:00:00", "gaps": []})
    assert st["ok"] is True
    assert st["writes_source_erp"] is False
    assert st["find_data"]["cover_pct"] == 88.5
    assert st["find_data"]["show_gaps_link"] is True
    assert st["kill"]["unlocked"] is False


def test_find_dir_lists_at_least_five_ranked() -> None:
    """找方向禁止空清单：至少 5 条，紧急度降序，可勾选。"""
    listing = list_issues_with_disposition()
    assert listing["ok"] is True
    assert listing["count"] >= 5
    items = listing["items"]
    assert len(items) >= 5
    urgencies = [float(it["urgency"]) for it in items]
    assert urgencies == sorted(urgencies, reverse=True)
    for i, it in enumerate(items, start=1):
        assert it["priority"] == i
        assert it.get("writes_source_erp") is False
        assert it.get("title")
        assert it.get("issue_id")
