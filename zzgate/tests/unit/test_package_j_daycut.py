"""必做包 J：昨日单据核对 / 应收日切 / 同步水位健康分。"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.v1.sync_ops import reset_demo_udm_store
from zzgate.cli import main as cli_main
from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore, MemoryUdmStore
from zzgate.services.ar_daycut import (
    freeze_ar_daycut_from_fixture,
    recall_ar_daycut,
    reset_ar_daycut_store,
)
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.sync_watermark_health import (
    score_from_signals,
    traffic_light,
    build_sync_watermark_health,
)
from zzgate.services.yesterday_doc_check import (
    biz_yesterday,
    build_yesterday_doc_check,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"
FIXTURE = ROOT / "examples" / "gjp_mock_rows.json"
AR_FIXTURE = ROOT / "examples" / "ar_aging_fixture.json"
TENANT = "00000000-0000-4000-8000-000000000001"


def setup_function() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_demo_udm_store()
    reset_ar_daycut_store()


def test_biz_yesterday_shanghai() -> None:
    # 2026-11-19 01:00 UTC = 09:00 Shanghai → yesterday 2026-11-18
    now = datetime(2026, 11, 19, 1, 0, 0, tzinfo=timezone.utc)
    assert biz_yesterday(now=now) == date(2026, 11, 18)


def test_yesterday_check_matched_and_missing() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=store).run_entity(TENANT, "doc_header")

    ok = build_yesterday_doc_check(
        tenant_id=TENANT,
        adapter=adapter,
        store=store,
        biz_date="2026-11-01",
    )
    assert ok.matched is True
    assert ok.source_count == 1
    assert ok.missing_doc_nos == []
    assert ok.as_dict()["report"] == "yesterday_doc_check"

    # 删掉当日单 → 缺号
    keys = [k for k in store.docs if k[0] == TENANT and k[1] == "XS-20261101-001"]
    assert keys
    del store.docs[keys[0]]
    bad = build_yesterday_doc_check(
        tenant_id=TENANT,
        adapter=adapter,
        store=store,
        biz_date="2026-11-01",
    )
    assert bad.matched is False
    assert "XS-20261101-001" in bad.missing_doc_nos


def test_cli_yesterday_check(tmp_path: Path) -> None:
    out = tmp_path / "y.json"
    rc = cli_main(
        [
            "yesterday-check",
            "--biz-date",
            "2026-11-02",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["biz_date"] == "2026-11-02"
    assert data["matched"] is True
    assert "missing_doc_nos" in data


def test_ar_daycut_freeze_immutable_and_recall() -> None:
    store = reset_ar_daycut_store()
    first = freeze_ar_daycut_from_fixture(
        tenant_id=TENANT,
        fixture_path=AR_FIXTURE,
        store=store,
    )
    assert first.created is True
    assert first.snapshot.partner_count >= 1
    assert first.snapshot.total_closing_fen > 0
    run_id = first.snapshot.freeze_run_id

    again = freeze_ar_daycut_from_fixture(
        tenant_id=TENANT,
        fixture_path=AR_FIXTURE,
        store=store,
        force=False,
    )
    assert again.created is False
    assert again.overwritten is False
    assert again.snapshot.freeze_run_id == run_id  # 不可变

    forced = freeze_ar_daycut_from_fixture(
        tenant_id=TENANT,
        fixture_path=AR_FIXTURE,
        store=store,
        force=True,
    )
    assert forced.overwritten is True
    assert forced.snapshot.freeze_run_id != run_id

    recalled = recall_ar_daycut(
        tenant_id=TENANT,
        as_of="2026-11-19",
        store=store,
    )
    assert recalled is not None
    assert recalled.as_of_date == "2026-11-19"
    assert recalled.total_closing_fen == forced.snapshot.total_closing_fen


def test_cli_ar_daycut_freeze_recall(tmp_path: Path) -> None:
    freeze_out = tmp_path / "freeze.json"
    rc = cli_main(
        [
            "ar-daycut",
            "freeze",
            "--as-of",
            "2026-11-19",
            "--out",
            str(freeze_out),
        ]
    )
    assert rc == 0
    data = json.loads(freeze_out.read_text(encoding="utf-8"))
    assert data["report"] == "ar_daycut"
    assert data["created"] is True

    recall_out = tmp_path / "recall.json"
    rc2 = cli_main(
        [
            "ar-daycut",
            "recall",
            "--as-of",
            "2026-11-19",
            "--out",
            str(recall_out),
        ]
    )
    assert rc2 == 0
    recalled = json.loads(recall_out.read_text(encoding="utf-8"))
    assert recalled["as_of_date"] == "2026-11-19"
    assert recalled["partner_count"] == data["partner_count"]


def test_watermark_score_lights() -> None:
    assert traffic_light(95) == "green"
    assert traffic_light(70) == "yellow"
    assert traffic_light(40) == "red"

    green = score_from_signals(
        tenant_id=TENANT,
        lag_seconds=60,
        gap_count=0,
        dead_letter_open=0,
    )
    assert green.score >= 80
    assert green.light == "green"

    red = score_from_signals(
        tenant_id=TENANT,
        lag_seconds=None,
        gap_count=5,
        dead_letter_open=20,
    )
    assert red.score < 60
    assert red.light == "red"
    assert red.as_dict()["report"] == "sync_watermark_health"


def test_watermark_from_sync_log() -> None:
    slog = MemorySyncLogStore()
    now = datetime(2026, 11, 19, 8, 5, 0, tzinfo=timezone.utc)
    rec = slog.start(tenant_id=TENANT, adapter_type="gjp", entity="doc_header")
    slog.finish(rec.sync_id, status="success", rows_read=1, rows_upserted=1)
    for r in slog.records:
        if r.sync_id == rec.sync_id:
            r.finished_at = datetime(2026, 11, 19, 8, 0, 0)  # naive UTC
            r.started_at = datetime(2026, 11, 19, 7, 59, 0)
    dl = MemoryDeadLetterStore()
    report = build_sync_watermark_health(
        tenant_id=TENANT,
        sync_log=slog,
        dead_letters=dl,
        gap_count=0,
        now=now,
    )
    assert report.lag_seconds is not None
    assert report.lag_seconds == pytest.approx(300.0)
    assert report.light in {"green", "yellow", "red"}


def test_cli_sync_health(tmp_path: Path) -> None:
    out = tmp_path / "h.md"
    rc = cli_main(
        [
            "sync-health",
            "--lag-seconds",
            "100",
            "--gap-count",
            "0",
            "--dead-letters",
            "0",
            "--format",
            "markdown",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "同步水位健康分" in text
    assert "绿" in text or "green" in text


def test_package_j_apis_hmac() -> None:
    client = TestClient(create_app())

    # yesterday-check
    path = "/api/v1/ops/sync/yesterday-check"
    body, headers = signed_json_post(
        path,
        {"biz_date": "2026-11-03", "seed_from_mock": True},
    )
    resp = client.post(path, headers=headers, content=body)
    assert resp.status_code == 200
    envelope = resp.json()
    assert envelope["code"] == 0
    assert "request_id" in envelope
    assert envelope["data"]["report"] == "yesterday_doc_check"
    assert envelope["data"]["matched"] is True

    # watermark-health GET
    wh_path = "/api/v1/ops/sync/watermark-health?gap_count=0"
    resp2 = client.get(wh_path, headers=signed_headers("GET", wh_path))
    assert resp2.status_code == 200
    assert resp2.json()["data"]["report"] == "sync_watermark_health"
    assert resp2.json()["data"]["light"] in {"green", "yellow", "red"}

    # ar-daycut freeze + recall
    freeze_path = "/api/v1/ops/ar-daycut/freeze"
    body3, headers3 = signed_json_post(freeze_path, {"as_of": "2026-11-19"})
    resp3 = client.post(freeze_path, headers=headers3, content=body3)
    assert resp3.status_code == 200
    assert resp3.json()["data"]["report"] == "ar_daycut"
    assert resp3.json()["data"]["created"] is True

    recall_path = "/api/v1/ops/ar-daycut/recall?as_of=2026-11-19"
    resp4 = client.get(recall_path, headers=signed_headers("GET", recall_path))
    assert resp4.status_code == 200
    assert resp4.json()["data"]["as_of_date"] == "2026-11-19"


def test_package_j_apis_require_hmac() -> None:
    client = TestClient(create_app())
    assert client.post("/api/v1/ops/sync/yesterday-check", json={}).status_code == 401
    assert client.get("/api/v1/ops/sync/watermark-health").status_code == 401
    assert client.post("/api/v1/ops/ar-daycut/freeze", json={}).status_code == 401
