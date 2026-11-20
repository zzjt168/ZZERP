"""必做包 AF · 找方向三件套：问题排序 / 最严重提醒 / 自动·优先选择。"""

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
    CHOICE_PRIORITY_N,
    Issue,
    build_issue_list,
    build_issue_list_from_store,
    get_top_issue,
    record_issue_choice,
    reset_issue_choice_store,
)
from zzgate.services.native_entries import create_attendance, reset_native_store
from zzgate.services.readonly_data import ReadonlyStore, set_store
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
    reset_ai_audit_store()
    set_store(None)
    yield
    set_store(None)
    reset_native_store()
    reset_resume_store()
    reset_issue_choice_store()
    reset_ai_audit_store()
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


# ── #5 问题点挖掘与紧急度排序 ───────────────────────────────


def test_issues_sorted_urgency_desc() -> None:
    issues = [
        Issue(
            issue_id="a",
            category="x",
            title="低",
            summary="s",
            urgency=10,
            source="erp_copy",
        ),
        Issue(
            issue_id="b",
            category="x",
            title="高",
            summary="s",
            urgency=90,
            source="erp_copy",
        ),
        Issue(
            issue_id="c",
            category="x",
            title="中",
            summary="s",
            urgency=50,
            source="erp_copy",
        ),
    ]
    payload = build_issue_list(tenant_id="t-af", issues=issues)
    assert payload["report"] == "ai_issues"
    assert payload["sorted_by"] == "urgency_desc"
    assert payload["writes_source_erp"] is False
    urgencies = [i["urgency"] for i in payload["items"]]
    assert urgencies == sorted(urgencies, reverse=True)
    assert payload["items"][0]["priority"] == 1
    assert payload["items"][0]["issue_id"] == "b"
    assert payload["top_issue_id"] == "b"


def test_issues_mine_stock_and_native() -> None:
    create_attendance(
        tenant_id="t-af",
        staff_code="E001",
        staff_name="张三",
        biz_date="2026-11-20",
        status="absent",
    )
    payload = build_issue_list_from_store(
        ReadonlyStore(),
        tenant_id="t-af",
        limit=50,
    )
    assert payload["count"] >= 2
    cats = {i["category"] for i in payload["items"]}
    assert "stock_low" in cats
    assert "attendance_anomaly" in cats
    sources = {i["source"] for i in payload["items"]}
    assert "erp_copy" in sources
    assert "zezong_native" in sources
    assert all(i["writes_source_erp"] is False for i in payload["items"])
    urgencies = [i["urgency"] for i in payload["items"]]
    assert urgencies == sorted(urgencies, reverse=True)


def test_issues_api(client: TestClient) -> None:
    path = "/api/v1/ai/issues?limit=20"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="af-iss-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["report"] == "ai_issues"
    assert data["sorted_by"] == "urgency_desc"
    assert data["writes_source_erp"] is False
    assert data["count"] >= 1
    assert data["items"][0]["priority"] == 1


def test_issues_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/issues").status_code == 401


# ── #6 最严重项老板提醒 ─────────────────────────────────────


def test_top_issue_is_first() -> None:
    create_attendance(
        tenant_id="t-af",
        staff_code="E009",
        staff_name="缺勤员",
        biz_date="2026-11-20",
        status="absent",
    )
    top = get_top_issue(ReadonlyStore(), tenant_id="t-af")
    listed = build_issue_list_from_store(ReadonlyStore(), tenant_id="t-af")
    assert top["report"] == "ai_top_issue"
    assert top["writes_source_erp"] is False
    assert top["top_issue"] is not None
    assert top["top_issue"]["issue_id"] == listed["items"][0]["issue_id"]
    assert "今天最严重" in top["boss_reminder"]
    assert top["prompt"]["choices"]


def test_top_issue_api(client: TestClient) -> None:
    path = "/api/v1/ai/top-issue"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="af-top-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "ai_top_issue"
    assert data["top_issue"]["priority"] == 1
    assert data["writes_source_erp"] is False


def test_top_issue_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ai/top-issue").status_code == 401


# ── #7 自动处理 / 优先第几项 ─────────────────────────────────


def test_issue_choice_auto_selects_first() -> None:
    result = record_issue_choice(
        tenant_id="t-af",
        mode=CHOICE_AUTO,
        store=ReadonlyStore(),
    )
    assert result["report"] == "ai_issue_choice"
    assert result["writes_source_erp"] is False
    assert result["choice"]["mode"] == CHOICE_AUTO
    assert result["selected_priority"] == 1
    assert result["selected_issue"]["priority"] == 1
    assert result["choice"]["writes_source_erp"] is False

    audit = list_ai_audit(tenant_id="t-af", intent="issue_choice")
    assert audit["count"] >= 1
    assert audit["items"][0]["wrote_source_erp"] is False


def test_issue_choice_priority_n() -> None:
    listed = build_issue_list_from_store(ReadonlyStore(), tenant_id="t-af")
    assert listed["count"] >= 2
    second = listed["items"][1]
    result = record_issue_choice(
        tenant_id="t-af",
        mode=CHOICE_PRIORITY_N,
        priority=2,
        store=ReadonlyStore(),
    )
    assert result["selected_priority"] == 2
    assert result["selected_issue"]["issue_id"] == second["issue_id"]
    assert result["choice"]["mode"] == CHOICE_PRIORITY_N


def test_issue_choice_rejects_bad_mode_and_range() -> None:
    with pytest.raises(ValueError, match="mode must be"):
        record_issue_choice(tenant_id="t-af", mode="maybe", store=ReadonlyStore())
    with pytest.raises(ValueError, match="priority_n requires"):
        record_issue_choice(
            tenant_id="t-af",
            mode=CHOICE_PRIORITY_N,
            store=ReadonlyStore(),
        )
    with pytest.raises(ValueError, match="out of range"):
        record_issue_choice(
            tenant_id="t-af",
            mode=CHOICE_PRIORITY_N,
            priority=9999,
            store=ReadonlyStore(),
        )


def test_issue_choice_api_auto(client: TestClient) -> None:
    path = "/api/v1/ai/issue-choice"
    body, headers = signed_json_post(
        path, {"mode": "auto"}, request_id="af-ch-1"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["choice"]["mode"] == "auto"
    assert data["selected_priority"] == 1
    assert data["writes_source_erp"] is False


def test_issue_choice_api_priority_n(client: TestClient) -> None:
    path = "/api/v1/ai/issue-choice"
    body, headers = signed_json_post(
        path, {"mode": "priority_n", "priority": 2}, request_id="af-ch-2"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["choice"]["mode"] == "priority_n"
    assert data["selected_priority"] == 2


def test_issue_choice_api_alias_n(client: TestClient) -> None:
    path = "/api/v1/ai/issue-choice"
    body, headers = signed_json_post(
        path, {"mode": "priority_n", "n": 1}, request_id="af-ch-3"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["selected_priority"] == 1


def test_issue_choice_api_bad_mode(client: TestClient) -> None:
    path = "/api/v1/ai/issue-choice"
    body, headers = signed_json_post(
        path, {"mode": "whatever"}, request_id="af-ch-bad"
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 400


def test_issue_choice_requires_hmac(client: TestClient) -> None:
    assert (
        client.post("/api/v1/ai/issue-choice", json={"mode": "auto"}).status_code
        == 401
    )


# ── CLI ─────────────────────────────────────────────────────


def test_cli_issues_and_choice(tmp_path, capsys) -> None:
    out = tmp_path / "issues.json"
    assert cli_main(["issues", "--tenant", "t-af", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "ai_issues" in text
    assert "urgency" in text

    assert cli_main(["top-issue", "--tenant", "t-af"]) == 0
    captured = capsys.readouterr().out
    assert "ai_top_issue" in captured

    assert (
        cli_main(
            ["issue-choice", "--tenant", "t-af", "--mode", "auto"]
        )
        == 0
    )
    captured = capsys.readouterr().out
    assert "ai_issue_choice" in captured
    assert "writes_source_erp" in captured
