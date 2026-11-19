"""同步状态看板：上次成功、延迟、死信数。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import get_ops_runtime, reset_ops_runtime, set_ops_runtime
from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.sync_status import build_sync_status_board
from tests.unit.ops_hmac import reset_auth, signed_headers


def test_build_sync_status_board_fields() -> None:
    now = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
    log = MemorySyncLogStore()
    rec = log.start(tenant_id="t1", adapter_type="gjp", entity="doc_header")
    # finished_at is set by finish(); manipulate lag via finished_at
    log.finish(rec.sync_id, status="success", rows_read=10, rows_upserted=10)
    # backdate finished_at to 2 hours ago
    for r in log.records:
        if r.sync_id == rec.sync_id:
            r.finished_at = (now - timedelta(hours=2)).replace(tzinfo=None)
            r.started_at = (now - timedelta(hours=2, minutes=1)).replace(tzinfo=None)

    dlq = MemoryDeadLetterStore()
    for _ in range(3):
        dlq.write(tenant_id="t1", entity="doc_header", payload={}, error_message="x")

    board = build_sync_status_board(
        tenant_id="t1",
        sync_log=log,
        dead_letters=dlq,
        now=now,
        lag_threshold_seconds=3600,
        dead_letter_threshold=10,
    )
    d = board.as_dict()
    assert d["last_success_at"] == "2026-11-19T10:00:00Z"
    assert d["last_success_sync_id"] == rec.sync_id
    assert d["lag_seconds"] == 7200.0
    assert d["dead_letter_open"] == 3
    assert d["last_status"] == "success"
    assert any(a["code"] == "sync.lag" for a in d["alerts"])
    assert d["healthy"] is False


def test_sync_status_api() -> None:
    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())
    rt = get_ops_runtime()
    now = datetime.now(timezone.utc)
    rec = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="doc_header")
    rt.sync_log.finish(rec.sync_id, status="success", rows_read=1, rows_upserted=1)
    for r in rt.sync_log.records:
        if r.sync_id == rec.sync_id:
            r.finished_at = now.replace(tzinfo=None)
            r.started_at = now.replace(tzinfo=None)
    rt.dead_letters.write(
        tenant_id="t1", entity="doc_header", payload={}, error_message="bad"
    )

    path = "/api/v1/ops/sync-status?tenant_id=t1"
    r = client.get(path, headers=signed_headers("GET", path, request_id="sync-board-1"))
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["request_id"] == "sync-board-1"
    assert body["data"]["last_success_sync_id"] == rec.sync_id
    assert body["data"]["dead_letter_open"] == 1
    assert "lag_seconds" in body["data"]
    assert "thresholds" in body["data"]
    set_ops_runtime(None)
