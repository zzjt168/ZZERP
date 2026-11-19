"""必做包 N · 数据质量加深：分位一致性 / UDM 自洽 / 主数据审计。"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.api.deps import get_ops_runtime, reset_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.services.amount_consistency import (
    build_amount_consistency_report,
    demo_amount_fixture,
)
from zzgate.services.audit import reset_audit_sink
from zzgate.services.master_data_audit import (
    MD_CHANGE_EVENT,
    demo_master_snapshots,
    diff_master_rows,
    emit_master_data_changes,
)
from zzgate.services.udm_integrity import (
    build_udm_integrity_report,
    demo_integrity_fixture,
)
from tests.unit.ops_hmac import reset_auth, signed_json_post

TENANT = "00000000-0000-4000-8000-000000000001"


def setup_function() -> None:
    clear_nonce_cache()
    reset_auth()
    reset_ops_runtime()
    reset_audit_sink()


def test_amount_consistency_finds_anomalies() -> None:
    headers, lines = demo_amount_fixture(tenant_id=TENANT)
    report = build_amount_consistency_report(
        tenant_id=TENANT, headers=headers, lines=lines
    )
    assert report.ok is False
    assert "SO-BAD-FEN" in report.abnormal_doc_nos
    assert "SO-BAD-FLOAT" in report.abnormal_doc_nos
    assert "SO-BAD-SUM" in report.abnormal_doc_nos
    kinds = {a.kind for a in report.anomalies}
    assert "fen_yuan_mismatch" in kinds
    assert "float_residue" in kinds
    assert "header_line_sum_mismatch" in kinds
    assert "SO-OK-001" not in report.abnormal_doc_nos


def test_amount_consistency_clean_pass() -> None:
    headers = [
        {
            "doc_no": "SO-1",
            "doc_id": "d1",
            "biz_date": "2026-11-01",
            "total_amount_fen": 1000,
            "total_amount_yuan": 10.0,
        }
    ]
    lines = [{"doc_id": "d1", "doc_no": "SO-1", "line_no": 1, "amount_fen": 1000}]
    report = build_amount_consistency_report(
        tenant_id=TENANT, headers=headers, lines=lines
    )
    assert report.ok is True
    assert report.abnormal_doc_nos == []


def test_cli_amount_consistency(tmp_path: Path) -> None:
    out = tmp_path / "ac.json"
    rc = cli_main(["amount-consistency", "--format", "json", "--out", str(out)])
    assert rc == 1  # demo fixture has anomalies
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["report"] == "amount_consistency"
    assert data["anomaly_count"] >= 1


def test_udm_integrity_dup_and_ghost() -> None:
    headers, lines = demo_integrity_fixture(tenant_id=TENANT)
    report = build_udm_integrity_report(
        tenant_id=TENANT, headers=headers, lines=lines
    )
    assert report.ok is False
    assert "SO-DUP-001" in report.duplicate_doc_nos
    assert "SO-GHOST-999" in report.ghost_doc_nos
    kinds = {f.kind for f in report.findings}
    assert "duplicate_doc_key" in kinds
    assert "ghost_line" in kinds
    assert "orphan_header" in kinds


def test_udm_integrity_clean_pass() -> None:
    headers = [
        {"doc_id": "h1", "doc_no": "A-1", "biz_date": "2026-11-01"},
    ]
    lines = [{"doc_id": "h1", "doc_no": "A-1", "line_no": 1, "amount_fen": 1}]
    report = build_udm_integrity_report(
        tenant_id=TENANT, headers=headers, lines=lines
    )
    assert report.ok is True


def test_cli_udm_integrity(tmp_path: Path) -> None:
    out = tmp_path / "ui.json"
    rc = cli_main(["udm-integrity", "--format", "json", "--out", str(out)])
    assert rc == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["report"] == "udm_integrity"
    assert data["finding_count"] >= 1


def test_master_data_field_diff_and_audit() -> None:
    pb, pa, kb, ka = demo_master_snapshots(tenant_id=TENANT)
    changes = diff_master_rows("md_product", pb, pa)
    kinds = {c.change for c in changes}
    assert "updated" in kinds
    assert "created" in kinds
    assert "deleted" in kinds
    updated = next(c for c in changes if c.key == "SKU-1001")
    fields = {f.field for f in updated.fields}
    assert "name" in fields
    assert "list_price_fen" in fields

    sink = reset_audit_sink()
    report = emit_master_data_changes(
        tenant_id=TENANT,
        entity="md_product",
        before_rows=pb,
        after_rows=pa,
        sink=sink,
        actor="test",
    )
    assert report.emitted == len(report.changes)
    events = sink.of_type(MD_CHANGE_EVENT)
    assert len(events) == report.emitted
    assert all(e.detail.get("action") == "md.change" for e in events)

    partner_report = emit_master_data_changes(
        tenant_id=TENANT,
        entity="md_partner",
        before_rows=kb,
        after_rows=ka,
        sink=sink,
    )
    assert partner_report.emitted >= 1
    partner_change = partner_report.changes[0]
    assert partner_change.key == "C-001"
    assert any(f.field == "credit_limit_fen" for f in partner_change.fields)


def test_cli_master_data_audit(tmp_path: Path) -> None:
    out = tmp_path / "md.json"
    rc = cli_main(
        [
            "master-data-audit",
            "--entity",
            "md_product",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["report"] == "master_data_audit"
    assert data["emitted"] >= 1


def test_quality_apis_hmac() -> None:
    rt = reset_ops_runtime()
    client = TestClient(create_app())

    path = "/api/v1/ops/quality/amount-consistency"
    body, headers = signed_json_post(path, {"use_demo": True}, request_id="n-ac-1")
    r = client.post(path, content=body, headers=headers)
    assert r.status_code == 200
    assert r.json()["code"] == 0
    assert r.json()["data"]["report"] == "amount_consistency"
    assert r.json()["request_id"]

    path2 = "/api/v1/ops/quality/udm-integrity"
    body2, headers2 = signed_json_post(path2, {"use_demo": True}, request_id="n-ui-1")
    r2 = client.post(path2, content=body2, headers=headers2)
    assert r2.status_code == 200
    assert r2.json()["data"]["report"] == "udm_integrity"

    path3 = "/api/v1/ops/quality/master-data-audit"
    body3, headers3 = signed_json_post(
        path3, {"use_demo": True, "entity": "md_product"}, request_id="n-md-1"
    )
    r3 = client.post(path3, content=body3, headers=headers3)
    assert r3.status_code == 200
    data = r3.json()["data"]
    assert data["report"] == "master_data_audit"
    assert data["emitted"] >= 1
    assert any(c["change"] in ("updated", "created", "deleted") for c in data["changes"])
    # API 写入 ops runtime 审计
    assert len(get_ops_runtime().audit.of_type(MD_CHANGE_EVENT)) >= 1
    assert rt is get_ops_runtime()


def test_quality_api_auth_required() -> None:
    client = TestClient(create_app())
    r = client.post("/api/v1/ops/quality/amount-consistency", json={"use_demo": True})
    assert r.status_code in (401, 403)
