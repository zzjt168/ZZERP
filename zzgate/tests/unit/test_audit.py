"""审计查询与导出（导出写审计；API 需 HMAC）。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime, set_ops_runtime
from zzgate.services.audit import (
    AUDIT_EXPORT_ACTION,
    MemoryAuditStore,
    export_audit,
)
from tests.unit.ops_hmac import reset_auth, signed_headers


def test_query_by_request_id_tenant_time() -> None:
    store = MemoryAuditStore()
    t0 = datetime(2026, 11, 19, 10, 0, tzinfo=timezone.utc)
    store.append(
        event_type="api.access",
        tenant_id="t1",
        request_id="req-a",
        resource="/api/v1/health",
        created_at=t0,
    )
    store.append(
        event_type="sync.fail",
        tenant_id="t1",
        request_id="req-b",
        created_at=t0 + timedelta(hours=1),
    )
    store.append(
        event_type="api.access",
        tenant_id="t2",
        request_id="req-a",
        created_at=t0,
    )

    by_rid = store.query(request_id="req-a")
    assert len(by_rid) == 2

    by_tenant = store.query(tenant_id="t1")
    assert len(by_tenant) == 2

    by_time = store.query(
        tenant_id="t1",
        time_from="2026-11-19T10:30:00Z",
        time_to="2026-11-19T12:00:00Z",
    )
    assert len(by_time) == 1
    assert by_time[0].request_id == "req-b"


def test_export_writes_audit_trail() -> None:
    store = MemoryAuditStore()
    store.append(event_type="auth.ok", tenant_id="t1", request_id="r1")
    store.append(event_type="api.access", tenant_id="t1", request_id="r2")

    body, trail, rows = export_audit(
        store,
        fmt="json",
        tenant_id="t1",
        export_request_id="export-1",
    )
    assert '"event_type"' in body
    assert len(rows) == 2
    assert trail.event_type == "admin.change"
    assert trail.detail["action"] == AUDIT_EXPORT_ACTION
    assert trail.detail["row_count"] == 2
    assert trail.request_id == "export-1"
    assert len(store.items) == 3

    csv_body, trail2, _ = export_audit(store, fmt="csv", tenant_id="t1")
    assert "audit_id," in csv_body
    assert trail2.detail["format"] == "csv"


def test_audit_api_query_and_export() -> None:
    reset_auth()
    rt = reset_ops_runtime()
    client = TestClient(create_app())
    rt.audit.append(
        event_type="sync.start",
        tenant_id="t1",
        request_id="sync-1",
        resource="doc_header",
    )

    qpath = "/api/v1/ops/audit?tenant_id=t1&request_id=sync-1"
    q = client.get(qpath, headers=signed_headers("GET", qpath, request_id="q-1"))
    assert q.status_code == 200
    assert q.json()["code"] == 0
    assert q.json()["request_id"] == "q-1"
    assert q.json()["data"]["count"] == 1

    ex_path = "/api/v1/ops/audit/export?tenant_id=t1&fmt=json"
    ex = client.post(ex_path, headers=signed_headers("POST", ex_path, request_id="ex-1"))
    assert ex.status_code == 200
    data = ex.json()["data"]
    assert data["row_count"] >= 1
    assert data["export_audit_id"]

    trail_path = "/api/v1/ops/audit?tenant_id=t1&event_type=admin.change"
    trail = client.get(trail_path, headers=signed_headers("GET", trail_path))
    assert trail.json()["data"]["count"] >= 1
    set_ops_runtime(None)
