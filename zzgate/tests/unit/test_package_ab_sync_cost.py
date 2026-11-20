"""必做包 AB · 复制同步与降本可见：席位估算 / 覆盖率 / 抽样对拍。"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import reset_ops_runtime
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.services.copy_coverage import (
    REQUIRED_DOC_TYPES,
    build_copy_coverage,
    default_demo_presence,
)
from zzgate.services.copy_sample_reconcile import (
    build_copy_sample_reconcile,
    default_demo_pairs,
    report_to_markdown,
)
from zzgate.services.readonly_data import set_store
from zzgate.services.seat_savings import (
    DEFAULT_FRONTLINE_SEATS,
    DEFAULT_ORIGINAL_SEATS,
    DEFAULT_SEAT_ANNUAL_FEN,
    DEFAULT_ZZ_ANNUAL_FEE_FEN,
    build_seat_savings,
)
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


# ── 1. ERP 席位降本估算 ─────────────────────────────────────


def test_seat_savings_estimate_defaults() -> None:
    report = build_seat_savings()
    d = report.as_dict()
    assert d["report"] == "seat_savings"
    assert d["is_estimate"] is True
    assert d["billing_api_connected"] is False
    assert d["original_seats"] == DEFAULT_ORIGINAL_SEATS
    assert d["frontline_seats"] == DEFAULT_FRONTLINE_SEATS
    original = DEFAULT_ORIGINAL_SEATS * DEFAULT_SEAT_ANNUAL_FEN
    frontline = DEFAULT_FRONTLINE_SEATS * DEFAULT_SEAT_ANNUAL_FEN
    zezong = frontline + DEFAULT_ZZ_ANNUAL_FEE_FEN
    assert d["estimate_original_annual_fen"] == original
    assert d["estimate_frontline_annual_fen"] == frontline
    assert d["estimate_zezong_total_annual_fen"] == zezong
    assert d["estimate_savings_fen"] == original - zezong
    assert d["estimate_savings_fen"] > 0
    assert "estimate_" in " ".join(d.keys())


def test_seat_savings_rejects_bad_frontline() -> None:
    with pytest.raises(ValueError, match="frontline_seats"):
        build_seat_savings(original_seats=3, frontline_seats=5)


def test_seat_savings_api(client: TestClient) -> None:
    path = (
        "/api/v1/ops/seat-savings"
        "?original_seats=50&frontline_seats=2"
        f"&seat_annual_price_fen={DEFAULT_SEAT_ANNUAL_FEN}"
        f"&zz_annual_fee_fen={DEFAULT_ZZ_ANNUAL_FEE_FEN}"
    )
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ab-seat-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["is_estimate"] is True
    assert data["estimate_savings_fen"] > 0
    assert data["unlimited_supervise_accounts"] is True


def test_seat_savings_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/ops/seat-savings").status_code == 401


# ── 2. 全量复制同步覆盖率 ───────────────────────────────────


def test_copy_coverage_demo_has_gaps() -> None:
    start, end = date(2026, 11, 1), date(2026, 11, 7)
    report = build_copy_coverage(
        tenant_id="t1",
        window_start=start,
        window_end=end,
    )
    d = report.as_dict()
    assert d["report"] == "copy_coverage"
    assert d["required_doc_types"] == list(REQUIRED_DOC_TYPES)
    assert d["gap_count"] > 0
    assert d["overall_coverage_bps"] < 10000
    by = {x["doc_type"]: x for x in d["doc_types"]}
    assert by["md_product"]["fully_covered"] is True
    assert by["sale_out"]["gap_count"] == 1  # last day missing in demo
    assert by["production"]["covered_days"] == 0


def test_copy_coverage_from_rows_full() -> None:
    start, end = date(2026, 11, 1), date(2026, 11, 2)
    rows = [
        {"doc_type": "sale_out", "biz_date": "2026-11-01"},
        {"doc_type": "sale_out", "biz_date": "2026-11-02"},
    ]
    report = build_copy_coverage(
        tenant_id="t1",
        window_start=start,
        window_end=end,
        doc_types=["sale_out"],
        copy_rows=rows,
    )
    assert report.gap_count == 0
    assert report.overall_coverage_bps == 10000


def test_copy_coverage_api(client: TestClient) -> None:
    path = "/api/v1/sync/copy-coverage?window_start=2026-11-01&window_end=2026-11-07"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ab-cov-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "copy_coverage"
    assert data["gap_count"] > 0
    assert len(data["doc_types"]) == len(REQUIRED_DOC_TYPES)


def test_copy_coverage_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sync/copy-coverage").status_code == 401


def test_default_demo_presence_keys() -> None:
    p = default_demo_presence(
        window_start=date(2026, 11, 1),
        window_end=date(2026, 11, 3),
    )
    assert "sale_out" in p
    assert "2026-11-01" in p["sale_out"]


# ── 3. 复制库抽样对拍（金额/单号）───────────────────────────


def test_copy_sample_reconcile_demo() -> None:
    report = build_copy_sample_reconcile(tenant_id="t1", sample_size=4, seed=1)
    d = report.as_dict()
    assert d["report"] == "copy_sample_reconcile"
    assert d["compare_keys"] == ["doc_no", "total_amount_fen"]
    assert d["amounts_unit"] == "fen"
    assert d["sample_size"] == 4
    assert d["missing_count"] + d["mismatch_count"] + d["matched_count"] == 4
    assert d["all_matched"] is False
    # seed=1 应抽到含缺失或差额
    assert d["missing_count"] >= 1 or d["mismatch_count"] >= 1


def test_copy_sample_reconcile_all_matched() -> None:
    source, _ = default_demo_pairs()
    copy = [dict(r) for r in source]
    report = build_copy_sample_reconcile(
        tenant_id="t1",
        source_rows=source,
        copy_rows=copy,
        sample_size=4,
        seed=0,
    )
    assert report.all_matched is True
    assert report.matched_count == 4


def test_copy_sample_reconcile_markdown() -> None:
    report = build_copy_sample_reconcile(tenant_id="t1", sample_size=2, seed=2)
    md = report_to_markdown(report)
    assert "复制库抽样对拍" in md
    assert "doc_no" in md


def test_sample_reconcile_api(client: TestClient) -> None:
    path = "/api/v1/sync/sample-reconcile?sample_size=4&seed=1"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ab-sr-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    data = body["data"]
    assert data["report"] == "copy_sample_reconcile"
    assert data["sample_size"] == 4


def test_sample_reconcile_requires_hmac(client: TestClient) -> None:
    assert client.get("/api/v1/sync/sample-reconcile").status_code == 401


# ── CLI ─────────────────────────────────────────────────────


def test_cli_seat_savings(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli_main(["seat-savings", "--original-seats", "50", "--frontline-seats", "2"]) == 0
    out = capsys.readouterr().out
    assert "seat_savings" in out
    assert "estimate_savings_fen" in out


def test_cli_copy_coverage(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli_main(
        ["copy-coverage", "--from", "2026-11-01", "--to", "2026-11-07", "--tenant", "t1"]
    )
    assert code == 1  # demo has gaps
    out = capsys.readouterr().out
    assert "copy_coverage" in out


def test_cli_sample_reconcile(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli_main(["sample-reconcile", "--sample-size", "4", "--seed", "1"])
    assert code == 1  # demo not fully matched
    out = capsys.readouterr().out
    assert "copy_sample_reconcile" in out
