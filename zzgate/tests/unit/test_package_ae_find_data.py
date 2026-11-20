"""必做包 AE · 找数据三件套：覆盖水位 / 自有录入 / 双源汇合。"""

from __future__ import annotations

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.repo.udm_store import MemorySyncStateStore
from zzgate.services.copy_coverage import build_copy_coverage
from zzgate.services.native_entries import (
    create_attendance,
    create_payroll,
    list_attendance,
    list_payroll,
    reset_native_store,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.sync_resume import (
    EntityRunRecord,
    SyncResumeCheckpoint,
    reset_resume_store,
)
from zzgate.services.sync_watermark import build_sync_watermark, demo_entity_states
from zzgate.services.unified_ops_view import (
    SOURCE_ERP_COPY,
    SOURCE_NATIVE,
    build_unified_ops_view,
    build_unified_ops_view_from_store,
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


# ── #1 ERP 复制覆盖与水位 ───────────────────────────────────


def test_sync_watermark_demo_has_resumable() -> None:
    report = build_sync_watermark(tenant_id="t-ae")
    d = report.as_dict()
    assert d["report"] == "sync_watermark"
    assert d["readonly"] is True
    assert d["entity_count"] >= 4
    by_ent = {e["entity"]: e for e in d["entities"]}
    assert "sale_out" in by_ent
    assert by_ent["sale_out"]["resumable"] is True
    assert by_ent["sale_out"]["last_error"] == "source_timeout"


def test_sync_watermark_from_state_store() -> None:
    store = MemorySyncStateStore()
    now = datetime(2026, 11, 20, 10, 0, 0)
    for rec in demo_entity_states(tenant_id="t-ae", now=now):
        store.save(rec)
    cp = SyncResumeCheckpoint(
        tenant_id="t-ae",
        run_id="run_ae_1",
        entities=["md_product", "doc_header", "sale_out"],
        completed=["md_product"],
        current_entity="doc_header",
        status="partial",
        entity_runs=[
            EntityRunRecord(entity="md_product", status="success"),
            EntityRunRecord(entity="doc_header", status="failed", error="timeout"),
        ],
    )
    report = build_sync_watermark(
        tenant_id="t-ae",
        state_store=store,
        resume_checkpoint=cp,
        use_demo=False,
        now=now,
    )
    assert report.resume["can_resume"] is True
    assert report.resume["next_entity"] == "doc_header"
    assert "doc_header" in report.resume["failed_entities"]


def test_copy_coverage_include_watermark() -> None:
    report = build_copy_coverage(
        tenant_id="t-ae",
        window_start="2026-11-01",
        window_end="2026-11-07",
        include_watermark=True,
    )
    d = report.as_dict()
    assert d["report"] == "copy_coverage"
    assert "watermark" in d
    assert d["watermark"]["report"] == "sync_watermark"
    assert "resume" in d


def test_sync_watermark_api(client: TestClient) -> None:
    path = "/api/v1/sync/watermark"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ae-wm-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    assert body["data"]["report"] == "sync_watermark"
    assert body["data"]["readonly"] is True


def test_sync_watermark_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sync/watermark").status_code == 401


def test_copy_coverage_api_with_watermark(client: TestClient) -> None:
    path = (
        "/api/v1/sync/copy-coverage"
        "?window_start=2026-11-01&window_end=2026-11-07&include_watermark=true"
    )
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ae-cc-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["watermark"]["report"] == "sync_watermark"


# ── #2 泽众自有录入 ─────────────────────────────────────────


def test_native_attendance_create_list() -> None:
    created = create_attendance(
        tenant_id="t-ae",
        staff_code="E001",
        staff_name="张三",
        biz_date="2026-11-20",
        status="present",
        hours=8,
    )
    assert created["writes_source_erp"] is False
    assert created["entry"]["kind"] == "attendance"
    assert created["entry"]["source"] == "zezong_native"

    listed = list_attendance(tenant_id="t-ae", biz_date="2026-11-20")
    assert listed["count"] == 1
    assert listed["items"][0]["staff_code"] == "E001"
    assert listed["writes_source_erp"] is False


def test_native_payroll_create_list() -> None:
    created = create_payroll(
        tenant_id="t-ae",
        staff_code="E001",
        staff_name="张三",
        period="2026-11",
        amount_fen=850_000,
    )
    assert created["writes_source_erp"] is False
    assert created["entry"]["amount_fen"] == 850_000
    listed = list_payroll(tenant_id="t-ae", period="2026-11")
    assert listed["count"] == 1
    assert listed["total_amount_fen"] == 850_000


def test_native_rejects_bad_status_and_amount() -> None:
    with pytest.raises(ValueError, match="status must be"):
        create_attendance(
            tenant_id="t-ae",
            staff_code="E001",
            staff_name="x",
            biz_date="2026-11-20",
            status="flying",
        )
    with pytest.raises(ValueError, match="amount_fen"):
        create_payroll(
            tenant_id="t-ae",
            staff_code="E001",
            staff_name="x",
            period="2026-11",
            amount_fen=-1,
        )


def test_native_attendance_api(client: TestClient) -> None:
    path = "/api/v1/native/attendance"
    body, headers = signed_json_post(
        path,
        {
            "staff_code": "E002",
            "staff_name": "李四",
            "biz_date": "2026-11-19",
            "status": "late",
            "hours": 7.5,
        },
        request_id="ae-att-1",
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["writes_source_erp"] is False

    get_path = "/api/v1/native/attendance?biz_date=2026-11-19"
    g = client.get(
        get_path, headers=signed_headers("GET", get_path, request_id="ae-att-2")
    )
    assert g.status_code == 200
    assert g.json()["data"]["count"] == 1


def test_native_payroll_api(client: TestClient) -> None:
    path = "/api/v1/native/payroll"
    body, headers = signed_json_post(
        path,
        {
            "staff_code": "E003",
            "staff_name": "王五",
            "period": "2026-11",
            "amount_fen": 900000,
        },
        request_id="ae-pay-1",
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["data"]["entry"]["kind"] == "payroll"

    get_path = "/api/v1/native/payroll?period=2026-11"
    g = client.get(
        get_path, headers=signed_headers("GET", get_path, request_id="ae-pay-2")
    )
    assert g.status_code == 200
    assert g.json()["data"]["total_amount_fen"] == 900000


def test_native_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/native/attendance").status_code == 401
    assert client.get("/api/v1/native/payroll").status_code == 401


# ── #3 双源汇合 ─────────────────────────────────────────────


def test_unified_view_merges_erp_and_native() -> None:
    create_attendance(
        tenant_id="t-ae",
        staff_code="E001",
        staff_name="张三",
        biz_date="2026-11-10",
    )
    create_payroll(
        tenant_id="t-ae",
        staff_code="E001",
        staff_name="张三",
        period="2026-11",
        amount_fen=10000,
    )
    view = build_unified_ops_view_from_store(
        ReadonlyStore(),
        tenant_id="t-ae",
        biz_date="2026-11-10",
    )
    assert view["report"] == "unified_ops_view"
    assert view["writes_source_erp"] is False
    assert view["by_source"][SOURCE_ERP_COPY] >= 1
    assert view["by_source"][SOURCE_NATIVE] >= 1
    sources = {i["source"] for i in view["items"]}
    assert SOURCE_ERP_COPY in sources
    assert SOURCE_NATIVE in sources
    calibers = {i["caliber"] for i in view["items"]}
    assert "erp_copy_readonly" in calibers
    assert any(c.startswith("zezong_native") for c in calibers)


def test_unified_view_filter_source() -> None:
    create_attendance(
        tenant_id="t-ae",
        staff_code="E009",
        staff_name="赵六",
        biz_date="2026-11-10",
    )
    only_native = build_unified_ops_view(
        tenant_id="t-ae",
        source="native",
        biz_date="2026-11-10",
    )
    assert only_native["count"] >= 1
    assert all(i["source"] == SOURCE_NATIVE for i in only_native["items"])

    only_erp = build_unified_ops_view(tenant_id="t-ae", source="erp_copy")
    assert only_erp["count"] >= 1
    assert all(i["source"] == SOURCE_ERP_COPY for i in only_erp["items"])


def test_unified_view_api(client: TestClient) -> None:
    # seed native
    path_att = "/api/v1/native/attendance"
    body, headers = signed_json_post(
        path_att,
        {
            "staff_code": "E010",
            "staff_name": "周七",
            "biz_date": "2026-11-10",
            "status": "present",
        },
        request_id="ae-uv-seed",
    )
    assert client.post(path_att, content=body, headers=headers).status_code == 200

    path = "/api/v1/ops/unified-view?biz_date=2026-11-10"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ae-uv-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "unified_ops_view"
    assert data["by_source"][SOURCE_NATIVE] >= 1
    assert data["readonly_erp"] is True


def test_unified_view_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ops/unified-view").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_sync_watermark(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli_main(["sync-watermark", "--tenant", "t1"])
    out = capsys.readouterr().out
    assert "sync_watermark" in out
    assert code in (0, 1)


def test_cli_native_and_unified(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        cli_main(
            [
                "native-attendance",
                "--tenant",
                "t1",
                "--staff-code",
                "E100",
                "--staff-name",
                "测试",
                "--biz-date",
                "2026-11-20",
            ]
        )
        == 0
    )
    assert (
        cli_main(
            [
                "native-payroll",
                "--tenant",
                "t1",
                "--staff-code",
                "E100",
                "--staff-name",
                "测试",
                "--period",
                "2026-11",
                "--amount-fen",
                "1000",
            ]
        )
        == 0
    )
    assert cli_main(["unified-view", "--tenant", "t1", "--limit", "50"]) == 0
    out = capsys.readouterr().out
    assert "native_attendance" in out or "zezong_native" in out
    assert "unified_ops_view" in out


def test_cli_copy_coverage_include_watermark(capsys: pytest.CaptureFixture[str]) -> None:
    cli_main(
        [
            "copy-coverage",
            "--from",
            "2026-11-01",
            "--to",
            "2026-11-07",
            "--include-watermark",
            "--tenant",
            "t1",
        ]
    )
    out = capsys.readouterr().out
    assert "copy_coverage" in out
    assert "sync_watermark" in out
