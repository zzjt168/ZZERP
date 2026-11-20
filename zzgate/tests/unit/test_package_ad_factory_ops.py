"""必做包 AD · 经营可见与工厂前端：工序卡 / 齐套 / 老板日报 / 监管模板。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.services.boss_daily import (
    build_boss_daily_from_store,
    estimate_seat_savings,
)
from zzgate.services.kitting_gaps import (
    build_kitting_gaps_from_store,
    compute_material_gap,
)
from zzgate.services.readonly_data import ReadonlyStore, set_store
from zzgate.services.supervise_templates import (
    SUPERVISE_TEMPLATE_IDS,
    list_supervise_templates,
)
from zzgate.services.work_orders import build_work_orders_from_store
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


# ── 7. 工厂工序卡 ───────────────────────────────────────────


def test_work_orders_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_work_orders_from_store(store)
    assert payload["report"] == "factory_work_orders"
    assert payload["readonly"] is True
    assert payload["count"] == 3
    # in_progress first
    assert payload["items"][0]["wo_no"] == "WO-20261119-001"
    assert payload["items"][0]["status"] == "in_progress"
    assert payload["items"][0]["current_step"] == "装配"
    assert payload["items"][0]["steps_done"] == 1
    assert payload["by_status"]["in_progress"] == 1
    assert payload["by_status"]["done"] == 1
    assert payload["by_status"]["planned"] == 1


def test_work_orders_filter_status() -> None:
    payload = build_work_orders_from_store(ReadonlyStore(), status="planned")
    assert payload["count"] == 1
    assert payload["items"][0]["wo_no"] == "WO-20261120-003"


def test_work_orders_api(client: TestClient) -> None:
    path = "/api/v1/factory/work-orders?status=in_progress"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ad-wo-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    assert body["data"]["items"][0]["wo_no"] == "WO-20261119-001"

    bad = "/api/v1/factory/work-orders?status=flying"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_work_orders_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/factory/work-orders").status_code == 401


# ── 8. 齐套缺口 ─────────────────────────────────────────────


def test_compute_material_gap() -> None:
    ok = compute_material_gap(qty_required=10, qty_on_hand=12)
    assert ok["kit_ok"] is True
    assert ok["qty_short"] == 0
    short = compute_material_gap(qty_required=80, qty_on_hand=40)
    assert short["is_short"] is True
    assert short["qty_short"] == 40


def test_kitting_gaps_from_fixture() -> None:
    store = ReadonlyStore()
    payload = build_kitting_gaps_from_store(store)
    assert payload["report"] == "factory_kitting_gaps"
    assert payload["count"] == 3
    # WO-20261119-001: SKU-1002 WH-MAIN need 80, available 40 → short
    # SKU-1001 WH-EAST need 20, available 28 → ok
    by_wo = {i["wo_no"]: i for i in payload["items"]}
    assert by_wo["WO-20261119-001"]["kit_ok"] is False
    assert by_wo["WO-20261119-001"]["short_material_count"] == 1
    mats = {m["sku_code"]: m for m in by_wo["WO-20261119-001"]["materials"]}
    assert mats["SKU-1002"]["qty_short"] == 40.0
    # WO-20261118-002: need 30, available 40 → ok
    assert by_wo["WO-20261118-002"]["kit_ok"] is True
    # WO-20261120-003: SKU-1002 WH-EAST need 25, available 10 → short
    assert by_wo["WO-20261120-003"]["kit_ok"] is False
    assert payload["kits_short"] == 2
    assert payload["kits_ok"] == 1


def test_kitting_gaps_short_only() -> None:
    payload = build_kitting_gaps_from_store(ReadonlyStore(), short_only=True)
    assert payload["count"] == 2
    assert all(not i["kit_ok"] for i in payload["items"])


def test_kitting_gaps_api(client: TestClient) -> None:
    path = "/api/v1/factory/kitting-gaps?short_only=true"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ad-kit-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "factory_kitting_gaps"
    assert data["count"] == 2


def test_kitting_gaps_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/factory/kitting-gaps").status_code == 401


# ── 9. 老板经营日报 ─────────────────────────────────────────


def test_estimate_seat_savings() -> None:
    from zzgate.services.seat_savings import DEFAULT_ZZ_ANNUAL_FEE_FEN

    s = estimate_seat_savings(
        erp_seats_before=50,
        erp_entry_seats_after=3,
        seat_price_fen_per_year=150_000,
        zz_annual_fee_fen=DEFAULT_ZZ_ANNUAL_FEE_FEN,
    )
    assert s["estimate"] is True
    assert s["source_report"] == "seat_savings"
    assert s["seats_saved"] == 47
    # AB 口径：原年费 −（一线席年费 + 泽众年费）
    assert s["annual_savings_fen_estimate"] == 50 * 150_000 - (
        3 * 150_000 + DEFAULT_ZZ_ANNUAL_FEE_FEN
    )
    assert s["supervise_accounts_unlimited"] is True


def test_boss_daily_from_fixture() -> None:
    from zzgate.services.seat_savings import (
        DEFAULT_FRONTLINE_SEATS,
        DEFAULT_ORIGINAL_SEATS,
        DEFAULT_SEAT_ANNUAL_FEN,
        DEFAULT_ZZ_ANNUAL_FEE_FEN,
    )

    store = ReadonlyStore()
    report = build_boss_daily_from_store(store, as_of=date(2026, 11, 10))
    assert report["report"] == "boss_daily"
    assert report["sales_fen"] == 19800
    assert report["receipts_fen"] == 13800
    assert report["ar_fen"] == 23600
    assert report["stock_alert_count"] >= 1
    assert "seat_savings" in report
    assert report["seat_savings"]["estimate"] is True
    expected = DEFAULT_ORIGINAL_SEATS * DEFAULT_SEAT_ANNUAL_FEN - (
        DEFAULT_FRONTLINE_SEATS * DEFAULT_SEAT_ANNUAL_FEN + DEFAULT_ZZ_ANNUAL_FEE_FEN
    )
    assert report["seat_savings"]["annual_savings_fen_estimate"] == expected


def test_boss_daily_api(client: TestClient) -> None:
    from zzgate.services.seat_savings import DEFAULT_ZZ_ANNUAL_FEE_FEN

    path = (
        "/api/v1/reports/boss-daily?as_of=2026-11-10"
        "&erp_seats_before=20&erp_entry_seats_after=2&seat_price_fen_per_year=100000"
    )
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ad-boss-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["sales_fen"] == 19800
    assert data["seat_savings"]["seats_saved"] == 18
    assert data["seat_savings"]["annual_savings_fen_estimate"] == 20 * 100_000 - (
        2 * 100_000 + DEFAULT_ZZ_ANNUAL_FEE_FEN
    )


def test_boss_daily_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/reports/boss-daily").status_code == 401


# ── 10. 监管权限模板 ────────────────────────────────────────


def test_supervise_templates_catalog() -> None:
    payload = list_supervise_templates()
    assert payload["report"] == "supervise_templates"
    assert payload["count"] == 3
    assert payload["template_ids"] == list(SUPERVISE_TEMPLATE_IDS)
    by = {i["template_id"]: i for i in payload["items"]}
    assert by["boss"]["can_write_erp"] is False
    assert by["ops"]["can_enter_docs"] is False
    assert by["warehouse"]["can_ai_write_source"] is False
    assert "finance:read" in by["boss"]["scopes"]
    assert "stock:read" in by["warehouse"]["scopes"]
    assert payload["guards"]["can_write_erp"] is False


def test_supervise_templates_filter() -> None:
    payload = list_supervise_templates(template_id="ops")
    assert payload["count"] == 1
    assert payload["items"][0]["template_id"] == "ops"


def test_supervise_templates_api(client: TestClient) -> None:
    path = "/api/v1/auth/supervise-templates"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ad-tpl-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["count"] == 3

    one = "/api/v1/auth/supervise-templates?template_id=boss"
    r2 = client.get(one, headers=signed_headers("GET", one))
    assert r2.status_code == 200
    assert r2.json()["data"]["items"][0]["label"] == "老板只读套装"

    bad = "/api/v1/auth/supervise-templates?template_id=hacker"
    assert client.get(bad, headers=signed_headers("GET", bad)).status_code == 400


def test_supervise_templates_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/auth/supervise-templates").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_factory_work_orders(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["factory-work-orders", "--status", "in_progress"]) == 0
    out = capsys.readouterr().out
    assert "factory_work_orders" in out
    assert "WO-20261119-001" in out


def test_cli_factory_kitting_gaps(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["factory-kitting-gaps", "--short-only"]) == 0
    out = capsys.readouterr().out
    assert "factory_kitting_gaps" in out


def test_cli_boss_daily(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["boss-daily", "--as-of", "2026-11-10"]) == 0
    out = capsys.readouterr().out
    assert "boss_daily" in out
    assert "seat_savings" in out


def test_cli_supervise_templates(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["supervise-templates", "--template", "warehouse"]) == 0
    out = capsys.readouterr().out
    assert "supervise_templates" in out
    assert "仓管只读套装" in out
