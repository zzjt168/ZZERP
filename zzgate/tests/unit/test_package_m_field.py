"""必做包 M · 客户现场可用性：降级缓存 / 同步日历 / 连通性诊断。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.services.connectivity_diag import run_connectivity_diag
from zzgate.services.readonly_cache import (
    ReadonlySnapshotCache,
    SourceOfflineError,
    SourceTimeoutError,
    reset_readonly_cache,
)
from zzgate.services.sync_window_calendar import (
    build_sync_window_calendar,
    planned_local_datetime,
    record_skip,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
TENANT = str(DEMO_TENANT_ID)


def setup_function() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_readonly_cache(stale_after_seconds=60, expire_after_seconds=300)


# ── 1. 降级只读缓存 ──────────────────────────────────────────


def test_readonly_cache_fresh_then_stale_expired() -> None:
    clock = {"t": 1_000.0}

    def now() -> float:
        return clock["t"]

    cache = ReadonlySnapshotCache(
        stale_after_seconds=60,
        expire_after_seconds=300,
        clock=now,
    )
    cache.put(tenant_id=TENANT, resource="products", payload={"n": 1})
    fresh = cache.read_cached(TENANT, "products")
    assert fresh.status == "fresh"
    assert fresh.degraded is False
    assert fresh.stale is False

    clock["t"] = 1_070.0
    stale = cache.read_cached(TENANT, "products")
    assert stale.status == "stale"
    assert stale.degraded is True
    assert stale.stale is True
    assert stale.payload == {"n": 1}

    clock["t"] = 1_400.0
    expired = cache.read_cached(TENANT, "products")
    assert expired.status == "expired"
    assert expired.expired is True
    assert expired.payload == {"n": 1}

    refused = cache.read_cached(TENANT, "products", allow_expired=False)
    assert refused.status == "expired"
    assert refused.payload is None


def test_readonly_cache_degrades_on_timeout_and_offline() -> None:
    cache = reset_readonly_cache(stale_after_seconds=60, expire_after_seconds=3600)
    cache.put(tenant_id=TENANT, resource="products", payload={"items": [1]})

    def boom_timeout():
        raise SourceTimeoutError("src timeout")

    r1 = cache.get_or_fetch(
        tenant_id=TENANT, resource="products", fetcher=boom_timeout
    )
    assert r1.degraded is True
    assert r1.payload == {"items": [1]}
    assert "SourceTimeoutError" in (r1.reason or "")

    def boom_offline():
        raise SourceOfflineError("src offline")

    r2 = cache.get_or_fetch(
        tenant_id=TENANT, resource="products", fetcher=boom_offline
    )
    assert r2.degraded is True
    assert r2.payload == {"items": [1]}

    empty = reset_readonly_cache()
    miss = empty.get_or_fetch(
        tenant_id=TENANT, resource="products", fetcher=boom_timeout
    )
    assert miss.status == "miss"
    assert miss.payload is None


def test_readonly_cache_api_and_cli() -> None:
    reset_readonly_cache()
    client = TestClient(create_app())

    put_path = "/api/v1/ops/readonly-cache/put"
    body, headers = signed_json_post(
        put_path,
        {"tenant_id": TENANT, "resource": "products", "payload": {"items": ["a"]}},
    )
    put = client.post(put_path, content=body, headers=headers)
    assert put.status_code == 200
    assert put.json()["code"] == 0

    fetch_path = "/api/v1/ops/readonly-cache/fetch"
    body2, headers2 = signed_json_post(
        fetch_path,
        {"tenant_id": TENANT, "resource": "products", "simulate": "timeout"},
    )
    fetch = client.post(fetch_path, content=body2, headers=headers2)
    assert fetch.status_code == 200
    data = fetch.json()["data"]
    assert data["degraded"] is True
    assert data["payload"]["items"] == ["a"]

    assert cli_main(["readonly-cache", "put", "--resource", "products"]) == 0
    assert cli_main(["readonly-cache", "fetch", "--simulate", "offline"]) == 0


# ── 2. 同步窗口日历 ──────────────────────────────────────────


def test_planned_local_1730_shanghai() -> None:
    dt = planned_local_datetime("2026-11-19")
    assert dt.hour == 17 and dt.minute == 30
    assert str(dt.tzinfo) in {"Asia/Shanghai", "UTC+08:00"} or "Shanghai" in repr(dt.tzinfo)


def test_sync_window_calendar_planned_success_skipped_missed() -> None:
    log = MemorySyncLogStore()
    # 11-17 success
    rec = log.start(
        tenant_id=TENANT,
        adapter_type="gjp",
        entity="doc_header",
    )
    rec.started_at = datetime(2026, 11, 17, 9, 30, 0)  # UTC ≈ 17:30 CST
    log.finish(rec.sync_id, status="success", rows_upserted=3)

    # 11-18 skipped
    record_skip(
        log,
        tenant_id=TENANT,
        reason="sync.disabled",
        now=datetime(2026, 11, 18, 9, 30, 0, tzinfo=timezone.utc),
    )

    now = datetime(2026, 11, 19, 12, 0, 0, tzinfo=timezone.utc)  # 已过 17:30 CST
    cal = build_sync_window_calendar(
        tenant_id=TENANT,
        from_date="2026-11-17",
        to_date="2026-11-20",
        sync_log=log,
        now=now,
    )
    by_date = {d.biz_date: d for d in cal.days}
    assert by_date["2026-11-17"].status == "success"
    assert by_date["2026-11-17"].rows_upserted == 3
    assert by_date["2026-11-18"].status == "skipped"
    assert by_date["2026-11-18"].skip_reason == "sync.disabled"
    assert by_date["2026-11-19"].status == "missed"
    assert by_date["2026-11-20"].status == "planned"
    assert cal.as_dict()["report"] == "sync_window_calendar"


def test_sync_calendar_api_and_cli(tmp_path: Path) -> None:
    client = TestClient(create_app())
    skip_path = "/api/v1/ops/sync/calendar/skip"
    body, headers = signed_json_post(
        skip_path,
        {"tenant_id": TENANT, "reason": "outside_window", "biz_date": "2026-11-18"},
    )
    sk = client.post(skip_path, content=body, headers=headers)
    assert sk.status_code == 200
    assert sk.json()["data"]["skip_reason"] == "outside_window"

    path = "/api/v1/ops/sync/calendar?from_date=2026-11-18&to_date=2026-11-18"
    g = client.get(path, headers=signed_headers("GET", path))
    assert g.status_code == 200
    days = g.json()["data"]["days"]
    assert len(days) == 1
    assert days[0]["status"] == "skipped"

    out = tmp_path / "cal.md"
    assert (
        cli_main(
            [
                "sync-calendar",
                "--from",
                "2026-11-17",
                "--to",
                "2026-11-19",
                "--format",
                "markdown",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert "同步窗口日历" in out.read_text(encoding="utf-8")


# ── 3. 连通性诊断 ────────────────────────────────────────────


def test_connectivity_diag_four_checks_no_secrets() -> None:
    report = run_connectivity_diag(
        tenant_id=TENANT,
        lag_seconds=30,
        gap_count=0,
        environ={},  # no DSN → degraded mock
    )
    names = [c.name for c in report.checks]
    assert names == ["dsn", "hmac", "mapping", "watermark"]
    by = {c.name: c for c in report.checks}
    assert by["hmac"].status == "ok"
    assert by["mapping"].status == "ok"
    assert by["dsn"].status == "degraded"
    assert by["dsn"].extras.get("dsn_value_redacted") is True
    blob = json.dumps(report.as_dict())
    assert "password" not in blob.lower() or "redacted" in blob.lower()
    assert "CHANGE_ME" not in blob
    # 不应出现连接串样式
    assert "Server=" not in blob
    assert report.overall in {"ok", "degraded", "fail"}


def test_connectivity_diag_api_and_cli(tmp_path: Path, capsys) -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/connectivity-diag?lag_seconds=10&gap_count=0"
    r = client.get(path, headers=signed_headers("GET", path))
    assert r.status_code == 200
    assert r.json()["code"] == 0
    assert len(r.json()["data"]["checks"]) == 4

    out = tmp_path / "diag.txt"
    rc = cli_main(
        [
            "field-diagnose",
            "--lag-seconds",
            "10",
            "--gap-count",
            "0",
            "--format",
            "text",
            "--out",
            str(out),
        ]
    )
    assert rc in {0, 1}  # degraded DSN → overall may be degraded (0) or fail
    text = out.read_text(encoding="utf-8")
    assert "dsn" in text and "hmac" in text and "mapping" in text and "watermark" in text
    assert "demo_hmac_secret" not in text
