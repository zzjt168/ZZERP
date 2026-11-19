"""必做包 U · 交付与合规：按人审计导出 / 脱敏 zip / SLA / 保留报告。"""

from __future__ import annotations

import base64
import io
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.services.audit import (
    AUDIT_EXPORT_BY_ACTOR_ACTION,
    MemoryAuditStore,
    export_audit,
)
from zzgate.services.ops_report import MemorySyncStatStore, SyncStatSample
from zzgate.services.retention_cleanup import RetentionSettings
from zzgate.services.retention_report import build_retention_policy_report
from zzgate.services.sla_board import (
    MemoryRequestSampleStore,
    SlaThresholds,
    build_sla_board,
)
from zzgate.services.tenant_export import build_tenant_export_zip
from tests.unit.ops_hmac import reset_auth, signed_headers


def setup_function() -> None:
    reset_auth()
    reset_ops_runtime()


def test_audit_filter_and_export_by_actor() -> None:
    store = MemoryAuditStore()
    t0 = datetime(2026, 11, 19, 10, 0, tzinfo=timezone.utc)
    store.append(
        event_type="api.call",
        tenant_id="t1",
        actor="alice",
        request_id="r1",
        created_at=t0,
    )
    store.append(
        event_type="api.call",
        tenant_id="t1",
        actor="bob",
        request_id="r2",
        created_at=t0 + timedelta(minutes=1),
    )
    store.append(
        event_type="admin.change",
        tenant_id="t1",
        actor="alice",
        request_id="r3",
        created_at=t0 + timedelta(minutes=2),
    )

    by_alice = store.query(actor="alice")
    assert len(by_alice) == 2
    assert all(r.actor == "alice" for r in by_alice)

    body, trail, rows = export_audit(
        store,
        fmt="csv",
        filter_actor="alice",
        tenant_id="t1",
        export_request_id="ex-actor-1",
    )
    assert len(rows) == 2
    assert all(r.actor == "alice" for r in rows)
    assert "alice" in body
    assert trail.detail["action"] == AUDIT_EXPORT_BY_ACTOR_ACTION
    assert trail.detail["filters"]["actor"] == "alice"


def test_audit_by_actor_api() -> None:
    rt = reset_ops_runtime()
    client = TestClient(create_app())
    rt.audit.append(
        event_type="api.call",
        tenant_id="t1",
        actor="carol",
        request_id="c1",
        resource="GET /api/v1/products",
    )
    rt.audit.append(
        event_type="api.call",
        tenant_id="t1",
        actor="dave",
        request_id="d1",
    )

    qpath = "/api/v1/ops/audit?tenant_id=t1&actor=carol"
    q = client.get(qpath, headers=signed_headers("GET", qpath, request_id="u-q-1"))
    assert q.status_code == 200
    assert q.json()["code"] == 0
    assert q.json()["data"]["count"] == 1
    assert q.json()["data"]["filters"]["actor"] == "carol"

    ex = "/api/v1/ops/audit/export?tenant_id=t1&actor=carol&fmt=json"
    resp = client.post(ex, headers=signed_headers("POST", ex, request_id="u-ex-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["row_count"] == 1
    assert data["filter_actor"] == "carol"
    assert data["export_audit_id"]


def test_tenant_export_desensitized_zip(tmp_path: Path) -> None:
    blob, manifest = build_tenant_export_zip(include_quality_issues=True)
    assert manifest.desensitized is True
    assert any(f["name"] == "partners.csv" for f in manifest.files)

    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        names = set(zf.namelist())
        assert "partners.csv" in names
        assert "products.csv" in names
        assert "manifest.json" in names
        partners = zf.read("partners.csv").decode("utf-8")
        assert "phone_masked" in partners
        assert "13800138000" not in partners
        assert "password" not in partners.lower()
        assert "secret" not in partners.lower()

    out = tmp_path / "export.zip"
    out.write_bytes(blob)
    assert out.stat().st_size > 0


def test_tenant_export_api() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/tenant-export"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="u-te-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["manifest"]["desensitized"] is True
    blob = base64.b64decode(body["data"]["zip_base64"])
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        assert "docs.csv" in zf.namelist()


def test_sla_board_met_and_miss() -> None:
    sync = MemorySyncStatStore()
    day = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
    sync.add(
        SyncStatSample(
            tenant_id="t1",
            status="success",
            started_at=day,
            finished_at=day + timedelta(minutes=5),
            lag_seconds=120.0,
        )
    )
    req = MemoryRequestSampleStore()
    for _ in range(100):
        req.add(status_code=200, tenant_id="t1", business_code=0)
    board = build_sla_board(
        sync_stats=sync,
        request_samples=req,
        tenant_id="t1",
        report_date="2026-11-19",
        thresholds=SlaThresholds(sync_lag_seconds=3600, api_availability_target=0.995),
    )
    assert board.overall_met is True
    names = {m.name for m in board.metrics}
    assert names == {"sync_lag", "api_availability"}

    bad_req = MemoryRequestSampleStore()
    for _ in range(90):
        bad_req.add(status_code=200, tenant_id="t1")
    for _ in range(10):
        bad_req.add(status_code=500, tenant_id="t1")
    miss = build_sla_board(
        sync_stats=None,
        request_samples=bad_req,
        tenant_id="t1",
        sync_lag_seconds=5000,
        thresholds=SlaThresholds(sync_lag_seconds=3600, api_availability_target=0.995),
    )
    assert miss.overall_met is False
    assert "SLA" in miss.to_markdown()


def test_sla_board_api() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/sla-board?sync_lag_seconds=10&format=json"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="u-sla-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "overall_met" in data
    assert len(data["metrics"]) == 2


def test_retention_policy_report_dry_run() -> None:
    rt = reset_ops_runtime()
    old = datetime.now(timezone.utc) - timedelta(days=200)
    rt.audit.append(
        event_type="api.access",
        tenant_id="t1",
        actor="ops",
        created_at=old,
    )
    report = build_retention_policy_report(
        audit_store=rt.audit,
        dead_letter_store=rt.dead_letters,
        settings=RetentionSettings(audit_days=180, dead_letter_days=90, dry_run=True),
    )
    assert report.dry_run is True
    assert report.compliant is True
    assert report.execution["audit"]["matched"] >= 1
    assert report.execution["audit"]["deleted"] == 0
    assert "合规" in report.to_markdown() or "预览" in report.to_markdown()


def test_retention_report_api() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/retention-report?format=json"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="u-rr-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["dry_run"] is True
    assert "policy" in data
    assert "execution" in data


def test_package_u_cli(tmp_path: Path) -> None:
    zip_path = tmp_path / "u.zip"
    assert cli_main(["tenant-export", "--out", str(zip_path)]) == 0
    assert zip_path.is_file()

    assert (
        cli_main(
            [
                "export-audit-by-actor",
                "--actor",
                "ops",
                "--seed-demo",
                "--format",
                "json",
                "--out",
                str(tmp_path / "audit.json"),
            ]
        )
        == 0
    )

    assert (
        cli_main(
            [
                "sla-board",
                "--seed-demo",
                "--sync-lag-seconds",
                "10",
                "--format",
                "json",
                "--out",
                str(tmp_path / "sla.json"),
            ]
        )
        == 0
    )

    assert (
        cli_main(
            [
                "retention-report",
                "--format",
                "markdown",
                "--out",
                str(tmp_path / "ret.md"),
            ]
        )
        == 0
    )
    assert (tmp_path / "ret.md").read_text(encoding="utf-8")
