"""找方向 · 采纳/忽略 + 消灭问题人批准闸门。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.services.ai_guardrails import reset_ai_audit_store
from zzgate.services.issue_miner import (
    list_issues_with_disposition,
    record_issue_disposition,
    reset_issue_choice_store,
    reset_issue_disposition_store,
)
from zzgate.services.native_entries import create_attendance, reset_native_store
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.remediation_plan import (
    approve_remediation_plan,
    build_remediation_plan,
    reject_remediation_plan,
    reset_remediation_store,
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
    reset_issue_disposition_store()
    reset_remediation_store()
    reset_ai_audit_store()
    set_store(None)
    yield
    set_store(None)
    reset_native_store()
    reset_resume_store()
    reset_issue_choice_store()
    reset_issue_disposition_store()
    reset_remediation_store()
    reset_ai_audit_store()
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


def _seed_issue(tenant: str = "t-disp") -> str:
    create_attendance(
        tenant_id=tenant,
        staff_code="E9",
        staff_name="缺勤",
        biz_date="2026-11-21",
        status="absent",
    )
    listing = list_issues_with_disposition(ReadonlyStore(), tenant_id=tenant)
    assert listing["items"]
    return str(listing["items"][0]["issue_id"])


def test_disposition_unlocks_step3() -> None:
    iid = _seed_issue()
    before = list_issues_with_disposition(ReadonlyStore(), tenant_id="t-disp")
    assert before["step3_unlocked"] is False

    record_issue_disposition(
        tenant_id="t-disp",
        issue_id=iid,
        action="ignore",
        store=ReadonlyStore(),
    )
    mid = list_issues_with_disposition(ReadonlyStore(), tenant_id="t-disp")
    assert mid["step3_unlocked"] is False

    out = record_issue_disposition(
        tenant_id="t-disp",
        issue_id=iid,
        action="adopt",
        store=ReadonlyStore(),
    )
    assert out["writes_source_erp"] is False
    assert out["step3_unlocked"] is True


def test_approve_requires_adopt() -> None:
    iid = _seed_issue()
    plan = build_remediation_plan(
        tenant_id="t-disp",
        issue_id=iid,
        execute=False,
        store=ReadonlyStore(),
    )
    plan_id = plan["plan"]["plan_id"]

    with pytest.raises(ValueError, match="采纳"):
        approve_remediation_plan(plan_id=plan_id, tenant_id="t-disp")

    record_issue_disposition(
        tenant_id="t-disp",
        issue_id=iid,
        action="adopt",
        store=ReadonlyStore(),
    )
    ok = approve_remediation_plan(plan_id=plan_id, tenant_id="t-disp")
    assert ok["writes_source_erp"] is False
    assert ok["execution"]["task_count"] >= 1


def test_reject_cancels_plan() -> None:
    iid = _seed_issue()
    record_issue_disposition(
        tenant_id="t-disp",
        issue_id=iid,
        action="adopt",
        store=ReadonlyStore(),
    )
    plan = build_remediation_plan(
        tenant_id="t-disp",
        issue_id=iid,
        execute=False,
        store=ReadonlyStore(),
    )
    rej = reject_remediation_plan(
        plan_id=plan["plan"]["plan_id"],
        tenant_id="t-disp",
        note="先不改",
    )
    assert rej["plan"]["status"] == "cancelled"
    assert rej["writes_source_erp"] is False


def test_disposition_api(client: TestClient) -> None:
    from zzgate.api.auth import DEMO_TENANT_ID

    tid = str(DEMO_TENANT_ID)
    iid = _seed_issue(tid)
    path = "/api/v1/ai/issue-disposition"
    body, headers = signed_json_post(
        path, {"issue_id": iid, "action": "adopt"}, request_id="disp-1"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["disposition"]["action"] == "adopt"
    assert data["writes_source_erp"] is False
    assert data["step3_unlocked"] is True

    issues_path = "/api/v1/ai/issues"
    resp2 = client.get(
        issues_path, headers=signed_headers("GET", issues_path, request_id="disp-2")
    )
    assert resp2.status_code == 200
    listed = resp2.json()["data"]
    assert listed["step3_unlocked"] is True
