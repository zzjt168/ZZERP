"""必做包 AH · 同步日报与证据闭环：健康日报补跑 / 问题证据链。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.services.issue_miner import (
    build_issue_evidence,
    build_issue_list_from_store,
    get_issue_by_id,
)
from zzgate.services.native_entries import create_attendance, reset_native_store
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.sync_health_daily import (
    RESUME_ENDPOINT,
    build_sync_health_daily,
    render_sync_health_paragraph,
)
from zzgate.services.sync_resume import (
    EntityRunRecord,
    SyncResumeCheckpoint,
    reset_resume_store,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_rate_limiter(daily_quota=100)
    reset_native_store()
    reset_resume_store()
    set_store(None)
    yield
    set_store(None)
    reset_native_store()
    reset_resume_store()
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


# ── #4 同步健康日报与补跑入口 ───────────────────────────────


def test_sync_health_daily_paragraph_mentions_resume() -> None:
    text = render_sync_health_paragraph(
        score=40,
        light="red",
        lag_seconds=7200,
        gap_count=2,
        dead_letter_open=3,
        resumable_count=1,
        can_resume=True,
        next_entity="sale_out",
        failed_entities=["sale_out"],
    )
    assert "补跑" in text
    assert "sale_out" in text


def test_sync_health_daily_demo_has_cta() -> None:
    cp = SyncResumeCheckpoint(
        tenant_id="t-ah",
        run_id="run_ah_1",
        entities=["md_product", "doc_header", "sale_out"],
        completed=["md_product"],
        current_entity="doc_header",
        status="partial",
        entity_runs=[
            EntityRunRecord(entity="md_product", status="success"),
            EntityRunRecord(entity="doc_header", status="failed", error="timeout"),
        ],
    )
    report = build_sync_health_daily(
        tenant_id="t-ah",
        resume_checkpoint=cp,
        lag_seconds=4000,
        gap_count=1,
    )
    d = report.as_dict()
    assert d["report"] == "sync_health_daily"
    assert d["readonly"] is True
    assert d["writes_source_erp"] is False
    assert d["paragraph"]
    assert "补跑" in d["paragraph"] or d["resume"]["can_resume"]
    assert d["resume"]["endpoint"] == RESUME_ENDPOINT
    assert d["resume"]["path"] == "/api/v1/sync/resume"
    assert d["acceptance"]["failure_visible"] is True
    assert d["acceptance"]["one_click_resume"] is True


def test_sync_health_daily_api(client: TestClient) -> None:
    path = "/api/v1/sync/health-daily"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ah-hd-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["report"] == "sync_health_daily"
    assert data["resume"]["endpoint"] == RESUME_ENDPOINT
    assert data["writes_source_erp"] is False


def test_sync_health_daily_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sync/health-daily").status_code == 401


def test_sync_resume_one_click_api(client: TestClient) -> None:
    path = "/api/v1/sync/resume"
    body, headers = signed_json_post(
        path,
        {"resume": False, "seed_from_mock": True},
        request_id="ah-rs-1",
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "sync_resume"
    assert data["one_click"] is True
    assert data["writes_source_erp"] is False
    assert data["status"] in {"success", "partial", "failed"}


def test_sync_resume_requires_hmac(client: TestClient) -> None:
    assert client.post("/api/v1/sync/resume", json={"resume": True}).status_code == 401


# ── #8 问题证据链可对拍 ─────────────────────────────────────


def test_issue_evidence_has_concrete_refs() -> None:
    create_attendance(
        tenant_id="t-ah",
        staff_code="E001",
        staff_name="缺勤员",
        biz_date="2026-11-20",
        status="absent",
    )
    issues = build_issue_list_from_store(
        ReadonlyStore(),
        tenant_id="t-ah",
        limit=50,
    )
    assert issues["count"] >= 1
    issue_id = issues["items"][0]["issue_id"]
    payload = build_issue_evidence(
        tenant_id="t-ah",
        issue_id=issue_id,
        store=ReadonlyStore(),
    )
    assert payload["report"] == "ai_issue_evidence"
    assert payload["issue_id"] == issue_id
    assert payload["evidence_count"] >= 1
    assert payload["acceptance"]["not_empty_talk"] is True
    assert payload["acceptance"]["has_concrete_refs"] is True
    assert payload["writes_source_erp"] is False
    assert any(c.get("verifiable") for c in payload["evidence_chain"])


def test_issue_evidence_from_mined_list() -> None:
    listed = build_issue_list_from_store(
        ReadonlyStore(),
        tenant_id="t-ah",
        limit=20,
    )
    assert listed["count"] >= 1
    issue_id = listed["items"][0]["issue_id"]
    issue = get_issue_by_id(
        ReadonlyStore(),
        tenant_id="t-ah",
        issue_id=issue_id,
    )
    assert issue is not None
    payload = build_issue_evidence(
        tenant_id="t-ah",
        issue_id=issue_id,
        store=ReadonlyStore(),
    )
    assert payload["evidence_count"] >= 1
    assert payload["acceptance"]["has_metric_or_doc"] is True
    assert any(c.get("verifiable") for c in payload["evidence_chain"])


def test_issue_evidence_missing_raises() -> None:
    with pytest.raises(ValueError, match="not found"):
        build_issue_evidence(
            tenant_id="t-ah",
            issue_id="iss_does_not_exist",
            store=ReadonlyStore(),
        )


def test_issue_evidence_api(client: TestClient) -> None:
    # 先拿清单里的 id
    list_path = "/api/v1/ai/issues?limit=5"
    listed = client.get(
        list_path, headers=signed_headers("GET", list_path, request_id="ah-ev-prep")
    )
    assert listed.status_code == 200
    issue_id = listed.json()["data"]["items"][0]["issue_id"]

    path = f"/api/v1/ai/issues/{issue_id}/evidence"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ah-ev-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["report"] == "ai_issue_evidence"
    assert data["issue_id"] == issue_id
    assert data["acceptance"]["not_empty_talk"] is True


def test_issue_evidence_api_404(client: TestClient) -> None:
    path = "/api/v1/ai/issues/iss_missing_ah/evidence"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ah-ev-404"))
    assert resp.status_code == 404


def test_issue_evidence_requires_hmac(client: TestClient) -> None:
    assert (
        client.get("/api/v1/ai/issues/iss_demo_ar_worst/evidence").status_code == 401
    )


# ── CLI ─────────────────────────────────────────────────────


def test_cli_sync_health_daily_and_issue_evidence(tmp_path, capsys) -> None:
    out = tmp_path / "health.json"
    code = cli_main(
        [
            "sync-health-daily",
            "--tenant",
            "t-ah",
            "--lag-seconds",
            "120",
            "--gap-count",
            "0",
            "--out",
            str(out),
        ]
    )
    assert code in (0, 1)
    text = out.read_text(encoding="utf-8")
    assert "sync_health_daily" in text
    assert "/api/v1/sync/resume" in text

    listed = build_issue_list_from_store(ReadonlyStore(), tenant_id="t-ah", limit=5)
    issue_id = listed["items"][0]["issue_id"]
    assert (
        cli_main(
            [
                "issue-evidence",
                "--tenant",
                "t-ah",
                "--issue-id",
                issue_id,
            ]
        )
        == 0
    )
    captured = capsys.readouterr().out
    assert "ai_issue_evidence" in captured
    assert "evidence_chain" in captured
