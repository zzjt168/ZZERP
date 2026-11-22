"""必做包 AJ · L1+L2 开工交付（七项确认 2026-11-22）。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.rate_limit import reset_rate_limiter
from zzgate.cli import main as cli_main
from zzgate.core.config import RetentionConfig
from zzgate.services.l1l2_delivery import (
    L1L2_DELIVERY_VERSION,
    PUBLIC_DEMO_HOST,
    SEVEN_DECISIONS,
    build_l1l2_delivery,
    report_to_markdown,
    run_l1l2_demo,
)
from zzgate.services.metric_schema import (
    METRIC_SCHEMA_FROZEN_AT,
    METRIC_SCHEMA_VERSION,
    build_metric_schema,
    build_meta_info,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


@pytest.fixture(autouse=True)
def _reset() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_rate_limiter(daily_quota=100)
    yield
    reset_rate_limiter()
    clear_nonce_cache()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app())


def test_seven_decisions_confirmed() -> None:
    assert len(SEVEN_DECISIONS) == 7
    keys = {d["key"] for d in SEVEN_DECISIONS}
    assert "customer_zero_readonly_copy" in keys
    assert "metric_schema_frozen" in keys
    assert "no_customer_onprem" in keys
    assert "cf_free_erp_zzjt" in keys


def test_metric_schema_frozen_after_seven_decisions() -> None:
    assert METRIC_SCHEMA_VERSION == "2026.11.22.1"
    assert METRIC_SCHEMA_FROZEN_AT == "2026-11-22"
    schema = build_metric_schema()
    assert schema["frozen"] is True
    assert schema["frozen_confirmed_at"] == "2026-11-22"
    meta = build_meta_info(version="0.1.0")
    assert meta["writes_source_erp"] is False
    assert meta["metric_schema_frozen_at"] == "2026-11-22"


def test_build_l1l2_delivery_ok() -> None:
    report = build_l1l2_delivery(retention=RetentionConfig())
    assert report.version == L1L2_DELIVERY_VERSION
    assert report.ok is True
    assert report.writes_source_erp is False
    assert report.customer_local_deploy is False
    assert report.public_host == PUBLIC_DEMO_HOST
    assert report.cloudflare_plan == "free"
    assert report.metric_schema_version == METRIC_SCHEMA_VERSION
    assert len(report.decisions) == 7
    assert all(d["confirmed"] for d in report.decisions)
    payload = report.as_dict()
    assert payload["l3_included"] is False
    assert payload["writes_source_erp"] is False
    assert "鉴权" in report.boss_summary or "HMAC" in report.boss_summary
    assert "erp.zzjt.net" in report.boss_summary
    assert "deploy_zzerp_dual" in report.dual_deploy_hint


def test_build_l1l2_with_demo_steps() -> None:
    report = build_l1l2_delivery(retention=RetentionConfig(), run_demo=True)
    assert report.ok is True
    assert len(report.demo_steps) >= 5
    assert all(s.get("ok") for s in report.demo_steps)
    ids = {s["id"] for s in report.demo_steps}
    assert "bypass_readonly" in ids
    assert "no_erp_write" in ids


def test_run_l1l2_demo_standalone() -> None:
    steps = run_l1l2_demo()
    assert len(steps) == 6
    assert all(s["ok"] for s in steps)


def test_retention_detail_days_gate() -> None:
    bad = RetentionConfig(audit_days=180, detail_days=30, dead_letter_days=90)
    report = build_l1l2_delivery(retention=bad)
    assert report.ok is False
    ret_cap = next(c for c in report.capabilities if c.id == "retention_180")
    assert ret_cap.ok is False


def test_report_markdown_contains_boss_section() -> None:
    report = build_l1l2_delivery()
    md = report_to_markdown(report)
    assert "老板白话" in md
    assert "双端上映" in md
    assert "writes_source_erp" in md


def test_api_get_l1l2_delivery(client: TestClient) -> None:
    path = "/api/v1/delivery/l1l2"
    headers = signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    data = body["data"]
    assert data["report"] == "l1l2_delivery"
    assert data["writes_source_erp"] is False
    assert data["ok"] is True
    assert data["cloudflare_plan"] == "free"
    assert data["public_host"] == "erp.zzjt.net"


def test_api_get_l1l2_requires_hmac(client: TestClient) -> None:
    resp = client.get("/api/v1/delivery/l1l2")
    assert resp.status_code in (401, 403)


def test_api_post_demo(client: TestClient) -> None:
    path = "/api/v1/delivery/l1l2/demo"
    body, headers = signed_json_post(path, {})
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["ok"] is True
    assert data["writes_source_erp"] is False
    assert len(data["demo_steps"]) >= 5


def test_api_markdown_format(client: TestClient) -> None:
    path = "/api/v1/delivery/l1l2?format=markdown"
    headers = signed_headers("GET", path)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["format"] == "markdown"
    assert "L1+L2" in data["markdown"]


def test_cli_l1l2_delivery(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli_main(["l1l2-delivery", "--format", "json"])
    assert code == 0
    out = capsys.readouterr().out
    assert "l1l2_delivery" in out
    assert "writes_source_erp" in out


def test_cli_l1l2_demo(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli_main(["l1l2-delivery", "--demo", "--format", "markdown"])
    assert code == 0
    out = capsys.readouterr().out
    assert "老板白话" in out
