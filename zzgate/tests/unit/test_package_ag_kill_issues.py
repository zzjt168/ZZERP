"""必做包 AG · 消灭问题护栏：改造计划生成 / 只写泽众禁写原 ERP。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.services.ai_guardrails import list_ai_audit, reset_ai_audit_store
from zzgate.services.issue_miner import (
    CHOICE_AUTO,
    record_issue_choice,
    reset_issue_choice_store,
)
from zzgate.services.native_entries import create_attendance, reset_native_store
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.remediation_plan import (
    build_remediation_plan,
    execute_remediation_plan,
    list_remediation_tasks,
    reset_remediation_store,
    run_remediation_guard,
)
from zzgate.services.sync_resume import reset_resume_store
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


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


# ── #9 泽众侧改造计划生成 ───────────────────────────────────


def test_remediation_plan_has_steps_owner_done_when() -> None:
    create_attendance(
        tenant_id="t-ag",
        staff_code="E001",
        staff_name="缺勤员",
        biz_date="2026-11-20",
        status="absent",
    )
    payload = build_remediation_plan(
        tenant_id="t-ag",
        priority=1,
        execute=False,
        store=ReadonlyStore(),
    )
    assert payload["report"] == "ai_remediation_plan"
    assert payload["writes_source_erp"] is False
    plan = payload["plan"]
    assert plan["writes_source_erp"] is False
    assert plan["target"] == "zezong_only"
    assert plan["step_count"] >= 3
    steps = plan["steps"]
    assert all(s["owner"] for s in steps)
    assert all(s["done_when"] for s in steps)
    assert all(s["writes_source_erp"] is False for s in steps)
    assert all(s["target"] == "zezong" for s in steps)
    acc = payload["acceptance"]
    assert acc["has_steps"] and acc["has_owner"] and acc["has_done_when"]
    assert acc["zezong_only"] is True

    audit = list_ai_audit(tenant_id="t-ag", intent="remediation_plan")
    assert audit["count"] >= 1
    assert audit["items"][0]["wrote_source_erp"] is False


def test_remediation_plan_from_choice_and_execute() -> None:
    choice = record_issue_choice(
        tenant_id="t-ag",
        mode=CHOICE_AUTO,
        store=ReadonlyStore(),
    )
    choice_id = choice["choice"]["choice_id"]
    payload = build_remediation_plan(
        tenant_id="t-ag",
        choice_id=choice_id,
        execute=True,
        store=ReadonlyStore(),
    )
    assert payload["plan"]["choice_id"] == choice_id
    assert payload["plan"]["status"] == "landed"
    assert "execution" in payload
    exec_payload = payload["execution"]
    assert exec_payload["writes_source_erp"] is False
    assert exec_payload["task_count"] >= 3
    assert all(t["writes_source_erp"] is False for t in exec_payload["tasks"])
    assert all(t["target"] == "zezong" for t in exec_payload["tasks"])

    tasks = list_remediation_tasks(tenant_id="t-ag")
    assert tasks["count"] >= 3
    assert tasks["writes_source_erp"] is False


def test_remediation_plan_rejects_bad_priority() -> None:
    with pytest.raises(ValueError, match="out of range"):
        build_remediation_plan(
            tenant_id="t-ag",
            priority=9999,
            execute=False,
            store=ReadonlyStore(),
        )


def test_remediation_plan_api(client: TestClient) -> None:
    path = "/api/v1/ai/remediation-plan"
    body, headers = signed_json_post(
        path, {"priority": 1, "execute": True}, request_id="ag-rp-1"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    body_json = resp.json()
    assert body_json["code"] == 0
    assert body_json["request_id"]
    data = body_json["data"]
    assert data["report"] == "ai_remediation_plan"
    assert data["writes_source_erp"] is False
    assert data["plan"]["step_count"] >= 1
    assert data["execution"]["task_count"] >= 1


def test_remediation_plan_api_no_execute(client: TestClient) -> None:
    path = "/api/v1/ai/remediation-plan"
    body, headers = signed_json_post(
        path, {"priority": 1, "execute": False}, request_id="ag-rp-2"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["plan"]["status"] == "draft"
    assert "execution" not in data


def test_remediation_plan_requires_hmac(client: TestClient) -> None:
    assert (
        client.post(
            "/api/v1/ai/remediation-plan", json={"priority": 1}
        ).status_code
        == 401
    )


# ── #10 改造只写泽众、禁写原 ERP ─────────────────────────────


def test_remediation_guard_passes_after_execute() -> None:
    build_remediation_plan(
        tenant_id="t-ag",
        priority=1,
        execute=True,
        store=ReadonlyStore(),
    )
    guard = run_remediation_guard(tenant_id="t-ag")
    assert guard["report"] == "ai_remediation_guard"
    assert guard["overall_ok"] is True
    assert guard["failed"] == 0
    assert guard["writes_source_erp"] is False
    ids = {c["id"] for c in guard["checks"]}
    assert "policy_zezong_only" in ids
    assert "store_no_source_write" in ids
    assert "audit_no_source_write" in ids
    assert "block_source_write_sql" in ids
    assert all(c["ok"] for c in guard["checks"])
    assert "红线" in guard["demo_line"]


def test_execute_rejects_forbidden_target() -> None:
    payload = build_remediation_plan(
        tenant_id="t-ag",
        priority=1,
        execute=False,
        store=ReadonlyStore(),
    )
    plan_id = payload["plan"]["plan_id"]
    from zzgate.services.remediation_plan import get_remediation_store

    plan = get_remediation_store().get_plan(plan_id)
    assert plan is not None
    plan.steps[0].target = "source_erp"
    with pytest.raises(ValueError, match="forbidden remediation target"):
        execute_remediation_plan(plan_id=plan_id, tenant_id="t-ag")


def test_remediation_guard_api(client: TestClient) -> None:
    # 先落一条计划，再自检
    path_plan = "/api/v1/ai/remediation-plan"
    body, headers = signed_json_post(
        path_plan, {"priority": 1, "execute": True}, request_id="ag-g-prep"
    )
    assert client.post(path_plan, content=body, headers=headers).status_code == 200

    path = "/api/v1/ai/remediation-guard"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ag-g-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "ai_remediation_guard"
    assert data["overall_ok"] is True
    assert data["writes_source_erp"] is False


def test_remediation_guard_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/remediation-guard").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_remediation_plan_and_guard(tmp_path, capsys) -> None:
    out = tmp_path / "plan.json"
    assert (
        cli_main(
            [
                "remediation-plan",
                "--tenant",
                "t-ag",
                "--priority",
                "1",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    text = out.read_text(encoding="utf-8")
    assert "ai_remediation_plan" in text
    assert "writes_source_erp" in text
    assert "zezong" in text

    assert cli_main(["remediation-guard", "--tenant", "t-ag"]) == 0
    captured = capsys.readouterr().out
    assert "ai_remediation_guard" in captured
    assert "overall_ok" in captured
