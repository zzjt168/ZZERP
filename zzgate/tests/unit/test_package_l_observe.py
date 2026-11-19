"""必做包 L · 可观测与交付：请求日志 / 死信工单 / schema diff / 演示剧本。"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime, set_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.services.demo_playbook import PLAYBOOK_STEPS, run_demo_playbook
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION, build_metric_schema
from zzgate.services.request_log import (
    REQUEST_LOG_EXPORT_ACTION,
    MemoryRequestLogStore,
    export_request_logs,
)
from zzgate.services.schema_diff import diff_against_current, diff_metric_schemas
from zzgate.services.sync_failure_ticket import build_sync_failure_ticket
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
PREV_SCHEMA = ROOT / "examples" / "metric_schema_prev.json"


def test_request_log_query_export_by_request_id() -> None:
    store = MemoryRequestLogStore()
    store.record(
        request_id="req-l-1",
        method="GET",
        path="/api/v1/products",
        status_code=200,
        business_code=0,
        tenant_id="t1",
        duration_ms=2.5,
    )
    store.record(
        request_id="req-l-2",
        method="GET",
        path="/api/v1/orders",
        status_code=200,
        tenant_id="t1",
    )
    rows = store.query(request_id="req-l-1")
    assert len(rows) == 1
    assert rows[0].path == "/api/v1/products"

    body, exported = export_request_logs(store, fmt="ndjson", request_id="req-l-1")
    assert len(exported) == 1
    assert '"request_id": "req-l-1"' in body or '"request_id":"req-l-1"' in body.replace(
        " ", ""
    )
    csv_body, _ = export_request_logs(store, fmt="csv", tenant_id="t1")
    assert "log_id,request_id" in csv_body


def test_request_log_api_and_middleware() -> None:
    reset_auth()
    rt = reset_ops_runtime()
    client = TestClient(create_app())

    health = client.get("/api/v1/health", headers={"X-Request-ID": "pkg-l-health"})
    assert health.status_code == 200
    assert health.headers.get("X-Request-ID") == "pkg-l-health"

    # middleware 写入全局 store；与 ops runtime 共用
    found = rt.request_logs.query(request_id="pkg-l-health")
    assert len(found) >= 1
    assert found[0].path == "/api/v1/health"

    qpath = "/api/v1/ops/request-logs?request_id=pkg-l-health"
    q = client.get(qpath, headers=signed_headers("GET", qpath, request_id="q-rl-1"))
    assert q.status_code == 200
    assert q.json()["code"] == 0
    assert q.json()["data"]["count"] >= 1

    ex_path = "/api/v1/ops/request-logs/export?request_id=pkg-l-health&fmt=json"
    ex = client.post(ex_path, headers=signed_headers("POST", ex_path, request_id="ex-rl-1"))
    assert ex.status_code == 200
    data = ex.json()["data"]
    assert data["row_count"] >= 1
    assert data["export_audit_id"]
    trail = [e for e in rt.audit.items if e.detail.get("action") == REQUEST_LOG_EXPORT_ACTION]
    assert trail
    set_ops_runtime(None)


def test_sync_failure_ticket_markdown() -> None:
    rt = reset_ops_runtime()
    rt.dead_letters.write(
        tenant_id="t1",
        entity="doc_header",
        payload={"doc_no": "X1"},
        error_message="bad date",
        error_code="bad_date",
        source_ref="RAW-1",
    )
    rt.dead_letters.write(
        tenant_id="t1",
        entity="doc_header",
        payload={"doc_no": "X2"},
        error_message="bad date again",
        error_code="bad_date",
        source_ref="RAW-2",
    )
    rt.dead_letters.write(
        tenant_id="t1",
        entity="md_product",
        payload={"sku": "S"},
        error_message="null sku",
        error_code="null_sku",
    )
    ticket = build_sync_failure_ticket(rt.dead_letters, tenant_id="t1")
    assert ticket.open_count == 3
    assert ticket.bucket_count == 2
    assert ticket.buckets[0].count == 2
    assert ticket.severity in {"warn", "critical", "info"}
    assert "# " in ticket.markdown
    assert "doc_header" in ticket.markdown
    assert "旁路只读" in ticket.markdown

    reset_auth()
    client = TestClient(create_app())
    path = "/api/v1/ops/sync-failure-ticket?tenant_id=t1&fmt=json"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="ticket-1"))
    assert resp.status_code == 200
    assert resp.json()["data"]["open_count"] == 3

    md_path = "/api/v1/ops/sync-failure-ticket/generate?fmt=markdown"
    md = client.post(md_path, headers=signed_headers("POST", md_path))
    assert md.status_code == 200
    assert "同步失败" in md.text
    set_ops_runtime(None)


def test_schema_diff_prev_fixture() -> None:
    assert PREV_SCHEMA.is_file()
    report = diff_against_current(left_path=PREV_SCHEMA)
    assert report.left_version == "2026.11.18.0"
    assert report.right_version == METRIC_SCHEMA_VERSION
    assert not report.identical
    assert report.added >= 1  # gift_line / sale-preview
    assert report.changed >= 1
    keys = { (i.kind, i.change, i.key) for i in report.items }
    assert ("metric", "added", "gift_line") in keys
    assert any(i.kind == "metric" and i.change == "changed" and i.key == "sales_amount" for i in report.items)

    same = diff_metric_schemas(build_metric_schema(), build_metric_schema())
    assert same.identical

    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())
    # POST body = prev schema
    body, headers = signed_json_post(
        "/api/v1/meta/schema/diff?fmt=json",
        json.loads(PREV_SCHEMA.read_text(encoding="utf-8")),
        request_id="diff-1",
    )
    resp = client.post("/api/v1/meta/schema/diff?fmt=json", content=body, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
    assert resp.json()["data"]["identical"] is False
    set_ops_runtime(None)


def test_demo_playbook_five_steps(tmp_path: Path) -> None:
    out_pack = tmp_path / "demo_pack.json"
    result = run_demo_playbook(out_pack=out_pack, include_quality_issues=True)
    assert result.ok
    assert len(result.steps) == 5
    assert [s.step for s in result.steps] == list(PLAYBOOK_STEPS)
    assert all(s.ok for s in result.steps)
    assert out_pack.is_file()
    pack = json.loads(out_pack.read_text(encoding="utf-8"))
    assert pack.get("meta", {}).get("fictional") is True
    text = result.to_text()
    assert "1/5" in text and "5/5" in text


def test_package_l_cli_commands(tmp_path: Path, capsys) -> None:
    assert cli_main(["export-request-logs", "--seed-demo", "--request-id", "demo-req-1", "--format", "json"]) == 0
    out = tmp_path / "ticket.md"
    assert (
        cli_main(
            [
                "sync-failure-ticket",
                "--seed-demo",
                "--format",
                "markdown",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert out.is_file()
    assert "同步失败" in out.read_text(encoding="utf-8")

    assert (
        cli_main(
            [
                "schema-diff",
                "--left",
                str(PREV_SCHEMA),
                "--format",
                "json",
            ]
        )
        == 0
    )

    pb_out = tmp_path / "playbook.txt"
    pack = tmp_path / "pack.json"
    assert (
        cli_main(
            [
                "demo-playbook",
                "--out-pack",
                str(pack),
                "--format",
                "text",
                "--out",
                str(pb_out),
            ]
        )
        == 0
    )
    assert "OK" in pb_out.read_text(encoding="utf-8")
    assert pack.is_file()
