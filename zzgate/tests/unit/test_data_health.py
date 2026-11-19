"""Data health report — scoring + desensitization."""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.core.demo_credentials import DEMO_TENANT_CODE
from zzgate.services.data_health import (
    assert_report_desensitized,
    build_data_health_report,
    report_to_json,
    report_to_markdown,
)
from zzgate.services.demo_tenant import build_demo_pack


def test_score_detects_null_negative_and_dlq() -> None:
    pack = build_demo_pack(include_quality_issues=True)
    report = build_data_health_report(
        tenant_code=pack.tenant_code,
        products=pack.products,
        partners=pack.partners,
        docs=pack.docs,
        lines=pack.lines,
        stock=pack.stock,
        dead_letters=pack.dead_letters,
        quality=pack.quality,
    )
    assert 0 <= report.score <= 100
    assert report.grade in {"A", "B", "C", "D", "F"}
    codes = {i.code for i in report.issues}
    assert "null_required" in codes
    assert "negative_stock" in codes
    assert "parse_failure" in codes
    assert_report_desensitized(report)
    md = report_to_markdown(report)
    assert "数据健康报告" in md
    assert "13800138000" not in md
    assert "password" not in report_to_json(report).lower()


def test_clean_pack_scores_high() -> None:
    pack = build_demo_pack(include_quality_issues=False)
    report = build_data_health_report(
        tenant_code=pack.tenant_code,
        products=pack.products,
        partners=pack.partners,
        docs=pack.docs,
        lines=pack.lines,
        stock=pack.stock,
        dead_letters=pack.dead_letters,
        quality=pack.quality,
    )
    assert report.score >= 90
    assert report.issues == []


def test_data_health_endpoint_json() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/data-health", headers={"X-Request-ID": "dh-1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"] == "dh-1"
    assert body["data"]["format"] == "json"
    report = body["data"]["report"]
    assert report["tenant_code"] == DEMO_TENANT_CODE
    assert "score" in report
    assert "password" not in resp.text.lower()
    assert "zz_master_key" not in resp.text.lower()


def test_data_health_endpoint_markdown() -> None:
    client = TestClient(create_app())
    resp = client.get("/api/v1/data-health?format=markdown")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["format"] == "markdown"
    assert "数据健康报告" in body["data"]["markdown"]
