"""运维日报骨架与告警阈值。"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime, set_ops_runtime
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.ops_report import (
    DEFAULT_THRESHOLDS,
    OPS_THRESHOLD_DEAD_LETTER_OPEN,
    OPS_THRESHOLD_SYNC_FAIL_COUNT,
    OPS_THRESHOLD_SYNC_LAG_SECONDS,
    MemorySyncStatStore,
    OpsThresholds,
    SyncStatSample,
    build_daily_report,
    write_report,
)
from zzgate.services.webhook import DeliveryRecord, DeliveryStatus, WebhookDispatcher
from tests.unit.ops_hmac import reset_auth, signed_headers


def test_threshold_constants() -> None:
    assert OPS_THRESHOLD_SYNC_FAIL_COUNT == 3
    assert OPS_THRESHOLD_SYNC_LAG_SECONDS == 3600
    assert OPS_THRESHOLD_DEAD_LETTER_OPEN == 10
    assert DEFAULT_THRESHOLDS.sync_fail_count == OPS_THRESHOLD_SYNC_FAIL_COUNT


def test_build_daily_report_alerts(tmp_path: Path) -> None:
    day = datetime(2026, 11, 19, 8, 0, tzinfo=timezone.utc)
    sync = MemorySyncStatStore()
    for i in range(3):
        sync.add(
            SyncStatSample(
                tenant_id="t1",
                status="failed",
                started_at=day.replace(hour=8 + i),
                lag_seconds=4000.0,
            )
        )
    dlq = MemoryDeadLetterStore()
    for _ in range(10):
        dlq.write(tenant_id="t1", entity="doc_header", payload={}, error_message="x")

    wh = WebhookDispatcher(
        transport=lambda *a: (500, "x"), sleep=lambda s: None, max_attempts=1
    )
    for _ in range(5):
        wh.deliveries.append(
            DeliveryRecord(
                delivery_id="d",
                tenant_id="t1",
                endpoint_id="e",
                event="sync.failed",
                payload={},
                status=DeliveryStatus.DEAD,
                created_at="2026-11-19T09:00:00Z",
            )
        )

    report = build_daily_report(
        sync_stats=sync,
        dead_letters=dlq,
        webhook_dispatcher=wh,
        tenant_id="t1",
        report_date="2026-11-19",
        thresholds=OpsThresholds(
            sync_fail_count=3,
            sync_lag_seconds=3600,
            dead_letter_open=10,
            webhook_dead_count=5,
        ),
        now=datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc),
    )
    codes = {a.code for a in report.alerts}
    assert "sync.fail" in codes
    assert "sync.lag" in codes
    assert "dead_letter.open" in codes
    assert "webhook.dead" in codes

    text = write_report(report, path=tmp_path / "daily.txt", fmt="text")
    assert "运维日报" in text
    assert (tmp_path / "daily.txt").read_text(encoding="utf-8") == text

    js = write_report(report, path=tmp_path / "daily.json", fmt="json")
    assert '"sync_fail_count"' in js


def test_daily_report_api() -> None:
    reset_auth()
    rt = reset_ops_runtime()
    client = TestClient(create_app())
    rt.sync_stats.add(
        SyncStatSample(
            tenant_id="t1",
            status="success",
            started_at=datetime.now(timezone.utc),
            lag_seconds=10,
        )
    )
    path = "/api/v1/ops/daily-report?tenant_id=t1"
    r = client.get(path, headers=signed_headers("GET", path, request_id="ops-1"))
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["request_id"] == "ops-1"
    assert body["data"]["sync_success_count"] == 1
    assert "thresholds" in body["data"]

    thr_path = "/api/v1/ops/thresholds"
    thr = client.get(thr_path, headers=signed_headers("GET", thr_path))
    assert thr.json()["data"]["sync_fail_count"] == OPS_THRESHOLD_SYNC_FAIL_COUNT

    text_path = "/api/v1/ops/daily-report?fmt=text"
    text = client.get(text_path, headers=signed_headers("GET", text_path))
    assert text.status_code == 200
    assert "运维日报" in text.text
    set_ops_runtime(None)
