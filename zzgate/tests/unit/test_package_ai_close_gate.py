"""必做包 AI · 执行闭环与人审闸门：进度状态机 / 自动处理闸门。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.services.ai_guardrails import reset_ai_audit_store
from zzgate.services.auto_gate import (
    evaluate_auto_gate,
    get_auto_gate_report,
    risk_level_for_issue,
)
from zzgate.services.issue_miner import reset_issue_choice_store
from zzgate.services.native_entries import reset_native_store
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.remediation_plan import (
    build_remediation_plan,
    get_remediation_progress,
    get_remediation_store,
    patch_remediation_status,
    reset_remediation_store,
    update_remediation_task_status,
)
from zzgate.services.sync_resume import reset_resume_store
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_patch, signed_json_post


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_rate_limiter(daily_quota=100)
    reset_native_store()
    reset_resume_store()
    reset_issue_choice_store()
    reset_remediation_store()
    reset_ai_audit_store()
    set_store(None)
    yield
    set_store(None)
    reset_native_store()
    reset_resume_store()
    reset_issue_choice_store()
    reset_remediation_store()
    reset_ai_audit_store()
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


def _landed_plan(tenant: str = "t-ai") -> dict:
    return build_remediation_plan(
        tenant_id=tenant,
        priority=1,
        execute=True,
        store=ReadonlyStore(),
    )


# ── #11 执行进度与闭环回写 ───────────────────────────────────


def test_remediation_progress_after_land() -> None:
    payload = _landed_plan()
    plan_id = payload["plan"]["plan_id"]
    assert payload["plan"]["status"] == "landed"

    progress = get_remediation_progress(plan_id=plan_id, tenant_id="t-ai")
    assert progress["report"] == "ai_remediation_progress"
    assert progress["writes_source_erp"] is False
    prog = progress["progress"]
    assert prog["status"] == "landed"
    assert prog["status_label"] == "已落泽众任务"
    assert prog["task_total"] >= 3
    assert prog["task_done"] == 0
    assert prog["boss_can_close"] is True
    assert "pending_confirm" in prog["allowed_next"]
    assert "resolved" in prog["allowed_next"]
    assert progress["acceptance"]["trackable"] is True


def test_status_machine_landed_to_resolved_via_confirm() -> None:
    payload = _landed_plan()
    plan_id = payload["plan"]["plan_id"]
    tasks = get_remediation_store().list_tasks(tenant_id="t-ai", plan_id=plan_id)

    # 全部任务完成 → pending_confirm
    for t in tasks:
        update_remediation_task_status(
            task_id=t.task_id, tenant_id="t-ai", status="done"
        )
    plan = get_remediation_store().get_plan(plan_id)
    assert plan is not None
    assert plan.status == "pending_confirm"

    closed = patch_remediation_status(
        plan_id=plan_id,
        tenant_id="t-ai",
        status="resolved",
        note="老板确认结案",
    )
    assert closed["changed"] is True
    assert closed["to_status"] == "resolved"
    assert closed["progress"]["status_label"] == "已消灭"
    assert closed["progress"]["terminal"] is True
    assert closed["writes_source_erp"] is False


def test_status_machine_rejects_illegal_and_open_resolve() -> None:
    payload = _landed_plan()
    plan_id = payload["plan"]["plan_id"]

    with pytest.raises(ValueError, match="illegal transition"):
        patch_remediation_status(
            plan_id=plan_id, tenant_id="t-ai", status="draft"
        )

    with pytest.raises(ValueError, match="open tasks"):
        patch_remediation_status(
            plan_id=plan_id, tenant_id="t-ai", status="resolved"
        )


def test_status_machine_cancel_and_withdraw() -> None:
    payload = _landed_plan()
    plan_id = payload["plan"]["plan_id"]
    cancelled = patch_remediation_status(
        plan_id=plan_id,
        tenant_id="t-ai",
        status="cancelled",
        note="撤回自动处理",
    )
    assert cancelled["to_status"] == "cancelled"
    assert cancelled["progress"]["terminal"] is True

    with pytest.raises(ValueError, match="illegal transition"):
        patch_remediation_status(
            plan_id=plan_id, tenant_id="t-ai", status="in_progress"
        )


def test_task_progress_advances_to_in_progress() -> None:
    payload = _landed_plan()
    plan_id = payload["plan"]["plan_id"]
    tasks = get_remediation_store().list_tasks(tenant_id="t-ai", plan_id=plan_id)
    assert len(tasks) >= 2

    first = update_remediation_task_status(
        task_id=tasks[0].task_id, tenant_id="t-ai", status="done"
    )
    assert first["task"]["status"] == "done"
    assert first["writes_source_erp"] is False
    plan = get_remediation_store().get_plan(plan_id)
    assert plan is not None
    assert plan.status == "in_progress"
    prog = get_remediation_progress(plan_id=plan_id, tenant_id="t-ai")
    assert prog["progress"]["task_done"] == 1
    assert prog["progress"]["progress_pct"] > 0


def test_remediation_status_api(client: TestClient) -> None:
    # 先落计划
    path_plan = "/api/v1/ai/remediation-plan"
    body, headers = signed_json_post(
        path_plan, {"priority": 1, "execute": True}, request_id="ai-prep-1"
    )
    resp = client.post(path_plan, content=body, headers=headers)
    assert resp.status_code == 200
    plan_id = resp.json()["data"]["plan"]["plan_id"]

    path = f"/api/v1/ai/remediation/{plan_id}"
    get_resp = client.get(
        path, headers=signed_headers("GET", path, request_id="ai-get-1")
    )
    assert get_resp.status_code == 200
    data = get_resp.json()["data"]
    assert data["report"] == "ai_remediation_progress"
    assert data["progress"]["status"] == "landed"

    # 推进到 pending_confirm（先完成任务）
    tasks = data["tasks"]
    for t in tasks:
        tpath = f"/api/v1/ai/remediation/{plan_id}/tasks/{t['task_id']}"
        tbody, theaders = signed_json_patch(
            tpath, {"status": "done"}, request_id=f"ai-t-{t['task_id'][-4:]}"
        )
        assert (
            client.patch(tpath, content=tbody, headers=theaders).status_code
            == 200
        )

    mid = client.get(
        path, headers=signed_headers("GET", path, request_id="ai-get-2")
    ).json()["data"]
    assert mid["progress"]["status"] == "pending_confirm"

    pbody, pheaders = signed_json_patch(
        path, {"status": "resolved", "note": "结案"}, request_id="ai-patch-1"
    )
    patch_resp = client.patch(path, content=pbody, headers=pheaders)
    assert patch_resp.status_code == 200
    pdata = patch_resp.json()["data"]
    assert pdata["to_status"] == "resolved"
    assert pdata["writes_source_erp"] is False


def test_remediation_status_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/remediation/rp_x").status_code == 401
    assert (
        client.patch(
            "/api/v1/ai/remediation/rp_x", json={"status": "resolved"}
        ).status_code
        == 401
    )


# ── #12 自动处理人审闸门 ─────────────────────────────────────


def test_auto_gate_high_risk_needs_confirm() -> None:
    d = evaluate_auto_gate(
        issue={"issue_id": "i1", "urgency": 92, "category": "ar_overdue", "title": "逾期"}
    )
    assert d.risk_level == "high"
    assert d.decision == "needs_confirm"
    assert d.can_auto is False
    assert d.needs_human_confirm is True
    assert d.withdrawable is True
    assert d.recommended_status == "pending_confirm"
    assert d.as_dict()["writes_source_erp"] is False


def test_auto_gate_low_risk_can_auto() -> None:
    d = evaluate_auto_gate(
        issue={
            "issue_id": "i2",
            "urgency": 40,
            "category": "attendance_anomaly",
            "title": "缺勤",
        }
    )
    assert d.risk_level == "low"
    assert d.decision == "auto_ok"
    assert d.can_auto is True
    assert d.needs_human_confirm is False
    assert d.withdrawable is True


def test_auto_gate_medium_and_rules_report() -> None:
    assert risk_level_for_issue({"urgency": 60, "category": "stock_low"}) == "medium"
    report = get_auto_gate_report(
        tenant_id="t-ai",
        urgency=60,
        category="stock_low",
        store=ReadonlyStore(),
    )
    assert report["report"] == "ai_auto_gate"
    assert report["package"] == "AI"
    assert report["rule_count"] >= 5
    assert report["acceptance"]["high_risk_needs_confirm"] is True
    assert report["acceptance"]["low_risk_can_auto"] is True
    assert report["acceptance"]["rules_clear"] is True
    assert report["writes_source_erp"] is False
    ev = report["evaluation"]
    assert ev is not None
    assert ev["decision"] == "auto_ok"
    assert ev["risk_level"] == "medium"
    ids = {r["id"] for r in report["rules"]}
    assert "urgency_high" in ids
    assert "zezong_only" in ids
    assert "withdrawable" in ids


def test_auto_gate_api(client: TestClient) -> None:
    path = "/api/v1/ai/auto-gate?urgency=90&category=ar_overdue"
    resp = client.get(
        path, headers=signed_headers("GET", path, request_id="ai-gate-1")
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "ai_auto_gate"
    assert data["evaluation"]["decision"] == "needs_confirm"
    assert data["evaluation"]["needs_human_confirm"] is True

    path2 = "/api/v1/ai/auto-gate?priority=1"
    resp2 = client.get(
        path2, headers=signed_headers("GET", path2, request_id="ai-gate-2")
    )
    assert resp2.status_code == 200
    assert resp2.json()["data"]["rule_count"] >= 1


def test_auto_gate_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/auto-gate").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_remediation_status_and_auto_gate(tmp_path, capsys) -> None:
    plan_out = tmp_path / "plan.json"
    assert (
        cli_main(
            [
                "remediation-plan",
                "--tenant",
                "t-ai",
                "--priority",
                "1",
                "--out",
                str(plan_out),
            ]
        )
        == 0
    )
    import json

    plan_id = json.loads(plan_out.read_text(encoding="utf-8"))["plan"]["plan_id"]

    assert (
        cli_main(
            [
                "remediation-status",
                "--tenant",
                "t-ai",
                "--plan-id",
                plan_id,
            ]
        )
        == 0
    )
    out1 = capsys.readouterr().out
    assert "ai_remediation_progress" in out1

    assert (
        cli_main(
            [
                "remediation-status",
                "--tenant",
                "t-ai",
                "--plan-id",
                plan_id,
                "--set-status",
                "pending_confirm",
                "--note",
                "人审",
            ]
        )
        == 0
    )
    out2 = capsys.readouterr().out
    assert "pending_confirm" in out2

    gate_out = tmp_path / "gate.json"
    assert (
        cli_main(
            [
                "auto-gate",
                "--tenant",
                "t-ai",
                "--urgency",
                "95",
                "--category",
                "ar_overdue",
                "--out",
                str(gate_out),
            ]
        )
        == 0
    )
    gate = json.loads(gate_out.read_text(encoding="utf-8"))
    assert gate["report"] == "ai_auto_gate"
    assert gate["evaluation"]["decision"] == "needs_confirm"
