"""必做包 AA · 人效与接入体验：业务员排行 / 接入健康 / 用量日报 / 移动首页卡。"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.services.mobile_home_card import build_mobile_home_card_from_store
from zzgate.services.onboarding_health import (
    build_onboarding_health,
    sync_signals_from_log,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.staff_sales_rank import build_staff_sales_rank
from zzgate.services.usage_daily import (
    build_usage_daily,
    classify_usage_alert,
)
from zzgate.services.webhook import WebhookEndpoint
from zzgate.cli import main as cli_main
from tests.unit.ops_hmac import reset_auth, signed_headers


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_rate_limiter(daily_quota=100)
    set_store(None)
    yield
    set_store(None)
    reset_ops_runtime()
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


# ── 7. 业务员销售排行 ───────────────────────────────────────


def test_staff_sales_rank_day_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_staff_sales_rank(
        orders=store.orders(limit=500),
        period="day",
        as_of=date(2026, 11, 10),
    )
    assert payload["report"] == "staff_sales_rank"
    assert payload["window_start"] == "2026-11-10"
    assert payload["count"] == 1
    row = payload["items"][0]
    assert row["staff_code"] == "STAFF-01"
    assert row["staff_name"] == "张三"
    assert row["sales_amount_fen"] == 19800
    assert row["doc_count"] == 1
    assert row["rank"] == 1


def test_staff_sales_rank_month_net_of_returns() -> None:
    store = ReadonlyStore()
    payload = build_staff_sales_rank(
        orders=store.orders(limit=500),
        period="month",
        as_of=date(2026, 11, 19),
    )
    by = {i["staff_code"]: i for i in payload["items"]}
    assert by["STAFF-01"]["sales_amount_fen"] == 19800
    assert by["STAFF-01"]["doc_count"] == 1
    # 17600 - 8800
    assert by["STAFF-02"]["sales_amount_fen"] == 8800
    assert by["STAFF-02"]["doc_count"] == 1
    assert by["STAFF-02"]["return_doc_count"] == 1
    # 金额更高的排前
    assert payload["items"][0]["staff_code"] == "STAFF-01"


def test_staff_sales_rank_api(client: TestClient) -> None:
    path = "/api/v1/sales/staff-rank?period=day&as_of=2026-11-10"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="aa-staff-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    assert body["data"]["items"][0]["staff_code"] == "STAFF-01"

    bad = "/api/v1/sales/staff-rank?period=week"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_staff_sales_rank_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sales/staff-rank").status_code == 401


# ── 8. 租户接入健康检查清单 ─────────────────────────────────


def test_onboarding_health_all_ready() -> None:
    report = build_onboarding_health(
        tenant_id="t1",
        has_demo_pair=True,
        sync_success_count=2,
        last_ok_at="2026-11-19T09:00:00Z",
        webhook_endpoints=[
            WebhookEndpoint(
                endpoint_id="ep1",
                tenant_id="t1",
                url="https://example.invalid/hook",
                secret="demo-secret-not-real",
            )
        ],
        now=datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc),
    )
    d = report.as_dict()
    assert d["report"] == "onboarding_health"
    assert d["overall_ready"] is True
    by = {c["id"]: c for c in d["checks"]}
    assert by["credentials"]["ready"] is True
    assert by["sync"]["ready"] is True
    assert by["webhook"]["ready"] is True


def test_onboarding_health_missing_pieces() -> None:
    report = build_onboarding_health(
        tenant_id="t2",
        has_demo_pair=False,
        sync_success_count=0,
        last_fail_reason="timeout",
        webhook_endpoints=[],
    )
    d = report.as_dict()
    assert d["overall_ready"] is False
    by = {c["id"]: c for c in d["checks"]}
    assert by["credentials"]["status"] == "missing"
    assert by["sync"]["status"] == "degraded"
    assert by["webhook"]["status"] == "missing"


def test_sync_signals_from_log() -> None:
    rt = reset_ops_runtime()
    r1 = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="doc_header")
    rt.sync_log.finish(r1.sync_id, status="success", rows_read=1, rows_upserted=1)
    success, last_ok, fail = sync_signals_from_log(rt.sync_log.records, tenant_id="t1")
    assert success == 1
    assert last_ok
    assert fail is None


def test_onboarding_health_api(client: TestClient) -> None:
    rt = reset_ops_runtime()
    rec = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="md_product")
    rt.sync_log.finish(rec.sync_id, status="success", rows_read=1, rows_upserted=1)
    rt.webhooks.register(
        WebhookEndpoint(
            endpoint_id="ep-aa",
            tenant_id="t1",
            url="https://example.invalid/aa",
            secret="demo-secret-not-real",
        )
    )
    path = "/api/v1/ops/onboarding-health?tenant_id=t1"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="aa-ob-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["overall_ready"] is True
    assert data["ready_count"] == 3


def test_onboarding_health_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ops/onboarding-health").status_code == 401


# ── 9. API 用量日报 ─────────────────────────────────────────


def test_classify_usage_alert() -> None:
    assert classify_usage_alert(daily_calls=10, daily_quota=100) == "ok"
    assert classify_usage_alert(daily_calls=70, daily_quota=100) == "warn"
    assert classify_usage_alert(daily_calls=90, daily_quota=100) == "critical"


def test_usage_daily_with_seeded_hits() -> None:
    limiter = reset_rate_limiter(daily_quota=100)
    # 75 hits → warn at 70%
    for _ in range(75):
        limiter.check("tenant-aa")
    report = build_usage_daily(tenant_id="tenant-aa", warn_bps=7000, critical_bps=9000)
    d = report.as_dict()
    assert d["report"] == "usage_daily"
    assert d["items"][0]["daily_calls"] == 75
    assert d["items"][0]["alert"] == "warn"
    assert d["warn_count"] == 1


def test_usage_daily_api(client: TestClient) -> None:
    limiter = reset_rate_limiter(daily_quota=1000)
    for _ in range(5):
        limiter.check("00000000-0000-4000-8000-000000000001")
    path = "/api/v1/ops/usage-daily"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="aa-usage-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "usage_daily"
    assert data["count"] >= 1
    assert data["items"][0]["alert"] in {"ok", "warn", "critical"}


def test_usage_daily_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ops/usage-daily").status_code == 401


# ── 10. 移动端经营首页包 ────────────────────────────────────


def test_mobile_home_card_from_fixture() -> None:
    store = ReadonlyStore()
    card = build_mobile_home_card_from_store(store, as_of=date(2026, 11, 10))
    assert card["card"] == "mobile_home"
    assert card["sales_fen"] == 19800
    assert card["sales_doc_count"] == 1
    # AR credits: 5000 + 8800
    assert card["receipts_fen"] == 13800
    assert card["ar_fen"] == 23600
    assert card["stock_alert_count"] >= 1
    assert "sales_fen" in card and "ar_fen" in card


def test_mobile_home_card_api(client: TestClient) -> None:
    path = "/api/v1/mobile/home-card?as_of=2026-11-12"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="aa-mob-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    # 17600 - 8800
    assert data["sales_fen"] == 8800
    assert data["ar_fen"] == 23600


def test_mobile_home_card_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/mobile/home-card").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_staff_sales_rank(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        cli_main(
            [
                "staff-sales-rank",
                "--period",
                "month",
                "--as-of",
                "2026-11-19",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "staff_sales_rank" in out
    assert "STAFF-01" in out


def test_cli_onboarding_health(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["onboarding-health", "--tenant", "t1"]) == 1  # not fully ready
    out = capsys.readouterr().out
    assert "onboarding_health" in out


def test_cli_usage_daily(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["usage-daily", "--tenant", "t-demo"]) == 0
    out = capsys.readouterr().out
    assert "usage_daily" in out


def test_cli_mobile_home_card(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["mobile-home-card", "--as-of", "2026-11-10"]) == 0
    out = capsys.readouterr().out
    assert "mobile_home" in out
    assert "19800" in out
