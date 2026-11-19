"""必做包 I：OpenAPI 导出 / 错误码目录 / 软删墓碑 / Webhook 验签联调。"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zzgate.adapters.base import BaseAdapter
from zzgate.api.app import create_app
from zzgate.api.error_catalog import (
    assert_catalog_covers_error_code_class,
    assert_catalog_covers_runtime_auth_codes,
    get_error_code,
    list_error_codes,
    load_error_catalog,
)
from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.services.openapi_export import build_openapi_dict, export_openapi_json
from zzgate.services.readonly_data import ReadonlyStore, reload_fixture
from zzgate.services.soft_delete import (
    apply_row_tombstones,
    live_doc_keys,
    reconcile_doc_tombstones,
)
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.webhook import (
    build_signed_headers,
    verify_webhook_signature,
)
from tests.unit.ops_hmac import reset_auth, signed_headers

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _reset_fixture_cache() -> None:
    reload_fixture()
    yield
    reload_fixture()


# ---------------------------------------------------------------------------
# 7. OpenAPI
# ---------------------------------------------------------------------------


def test_openapi_export_has_core_paths(tmp_path: Path) -> None:
    spec = build_openapi_dict()
    assert "openapi" in spec
    paths = spec["paths"]
    assert "/api/v1/orders" in paths
    assert "/api/v1/meta/error-codes" in paths
    assert "/api/v1/health" in paths
    out = export_openapi_json(tmp_path / "openapi.json")
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["info"]["title"] == "ZZGate"
    publish_readme = ROOT / "publish" / "README.md"
    assert publish_readme.is_file()
    assert "HMAC" in publish_readme.read_text(encoding="utf-8")


def test_publish_openapi_script_runs(tmp_path: Path) -> None:
    out = tmp_path / "oa.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "export_openapi.py"), "--out", str(out)],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.is_file()
    assert "paths" in json.loads(out.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 8. Error codes
# ---------------------------------------------------------------------------


def test_error_catalog_covers_existing_codes() -> None:
    catalog = load_error_catalog()
    assert catalog["_meta"]["title"]
    codes = {int(r["code"]) for r in catalog["codes"]}
    assert 0 in codes
    assert 1006 in codes
    assert 42900 in codes
    assert 50000 in codes
    assert assert_catalog_covers_error_code_class() == []
    assert assert_catalog_covers_runtime_auth_codes() == []
    row = get_error_code(1006)
    assert row is not None
    assert "签名" in row["zh"]
    auth = list_error_codes(category="auth")
    assert all(r["category"] == "auth" for r in auth)
    assert list_error_codes(q="限流")


def test_error_codes_api_public() -> None:
    client = TestClient(create_app())
    r = client.get("/api/v1/meta/error-codes")
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["data"]["count"] >= 15
    one = client.get("/api/v1/meta/error-codes/1001")
    assert one.status_code == 200
    assert one.json()["data"]["item"]["code"] == 1001
    missing = client.get("/api/v1/meta/error-codes/999999")
    assert missing.status_code == 404


# ---------------------------------------------------------------------------
# 9. Soft-delete tombstones
# ---------------------------------------------------------------------------


class _SnapshotAdapter(BaseAdapter):
    adapter_type = "snapshot-mock"

    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def test_connection(self) -> bool:
        return True

    def fetch_master(self, entity: str):
        return []

    def fetch_docs(self, since=None):
        return list(self._docs)

    def map_to_udm(self, entity: str, rows):
        for row in rows:
            yield {
                "doc_no": row["doc_no"],
                "biz_date": row["biz_date"],
                "doc_type": row.get("doc_type", "sale_out"),
                "total_amount_fen": row.get("total_amount_fen", 100),
                "tax_amount_fen": 0,
                "status": "posted",
                "source_ref": row["doc_no"],
            }


def test_soft_delete_reconcile_and_list_filter() -> None:
    store = MemoryUdmStore()
    tenant = "00000000-0000-4000-8000-000000000001"
    docs_v1 = [
        {"doc_no": "A-1", "biz_date": "2026-11-01", "total_amount_fen": 100},
        {"doc_no": "A-2", "biz_date": "2026-11-02", "total_amount_fen": 200},
    ]
    pipe = SyncPipeline(adapter=_SnapshotAdapter(docs_v1), store=store)
    r1 = pipe.run_entity(tenant, "doc_header")
    assert r1.rows_inserted == 2
    assert store.count("doc_header", tenant) == 2

    # 源端删除 A-2
    docs_v2 = [{"doc_no": "A-1", "biz_date": "2026-11-01", "total_amount_fen": 100}]
    pipe2 = SyncPipeline(adapter=_SnapshotAdapter(docs_v2), store=store)
    # 清水位以触发全量对账
    store_state = pipe2.sync_state
    # use fresh pipeline state but same udm store — force full snapshot
    r2 = pipe2.run_entity(tenant, "doc_header")
    assert r2.rows_tombstoned == 1
    assert store.count("doc_header", tenant) == 1
    assert store.count("doc_header", tenant, include_deleted=True) == 2
    deleted = [d for d in store.list_docs(tenant, include_deleted=True) if d.get("deleted_at")]
    assert len(deleted) == 1
    assert deleted[0]["doc_no"] == "A-2"


def test_explicit_tombstone_row_and_revive() -> None:
    store = MemoryUdmStore()
    tenant = "t1"
    store.upsert(
        "doc_header",
        tenant,
        [
            {
                "doc_no": "B-1",
                "biz_date": "2026-11-03",
                "doc_type": "sale_out",
                "total_amount_fen": 50,
                "tax_amount_fen": 0,
                "status": "posted",
            }
        ],
    )
    n = apply_row_tombstones(
        store,
        tenant,
        [{"doc_no": "B-1", "biz_date": "2026-11-03", "_deleted": True}],
    )
    assert n == 1
    assert store.count("doc_header", tenant) == 0
    live = live_doc_keys(
        tenant,
        [{"doc_no": "B-1", "biz_date": "2026-11-03"}],
    )
    rec = reconcile_doc_tombstones(store, tenant, live)
    assert rec.revived == 1
    assert store.count("doc_header", tenant) == 1


def test_orders_api_filters_deleted_by_default() -> None:
    reset_auth()
    reload_fixture()
    store = ReadonlyStore()
    live = store.orders()
    assert all(not o.get("deleted_at") for o in live)
    all_rows = store.orders(include_deleted=True)
    assert len(all_rows) > len(live)
    assert any(o.get("deleted_at") for o in all_rows)

    client = TestClient(create_app())
    path = "/api/v1/orders"
    r = client.get(path, headers=signed_headers("GET", path))
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    assert all(not i.get("deleted_at") for i in items)
    path2 = "/api/v1/orders?include_deleted=true"
    r2 = client.get(path2, headers=signed_headers("GET", path2))
    assert r2.status_code == 200
    assert r2.json()["data"]["count"] > len(items)


def test_soft_delete_sql_and_migration_present() -> None:
    sql = (ROOT / "db" / "sql" / "009_doc_soft_delete.sql").read_text(encoding="utf-8")
    assert "deleted_at" in sql
    assert "h.deleted_at IS NULL" in sql
    versions = ROOT / "db" / "alembic" / "versions"
    assert list(versions.glob("*doc_soft_delete.py"))


# ---------------------------------------------------------------------------
# 10. Webhook verify + mock receiver
# ---------------------------------------------------------------------------


def test_verify_webhook_signature_roundtrip() -> None:
    body = b'{"event":"stock.low","data":{}}'
    headers = build_signed_headers(
        secret="demo-webhook-secret",
        event="stock.low",
        body=body,
        timestamp="2026-11-19T00:00:00Z",
        nonce="n-test",
    )
    assert verify_webhook_signature(
        secret="demo-webhook-secret",
        timestamp=headers["X-ZZ-Timestamp"],
        nonce=headers["X-ZZ-Nonce"],
        event=headers["X-ZZ-Event"],
        body=body,
        signature=headers["X-ZZ-Signature"],
    )
    assert not verify_webhook_signature(
        secret="demo-webhook-secret",
        timestamp=headers["X-ZZ-Timestamp"],
        nonce=headers["X-ZZ-Nonce"],
        event=headers["X-ZZ-Event"],
        body=body,
        signature="deadbeef",
    )


def test_webhook_verify_receiver_demo_and_http() -> None:
    demo = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "webhook_verify_receiver.py"), "demo"],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
    )
    assert demo.returncode == 0, demo.stderr
    payload = json.loads(demo.stdout)
    assert payload["verify_ok"] is True
    assert payload["verify_bad_rejected"] is True

    # spin receiver briefly and send
    proc = subprocess.Popen(
        [
            sys.executable,
            str(ROOT / "scripts" / "webhook_verify_receiver.py"),
            "serve",
            "--port",
            "18766",
            "--timeout",
            "8",
        ],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        time.sleep(0.6)
        send = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "webhook_verify_receiver.py"),
                "send",
                "--url",
                "http://127.0.0.1:18766/hook",
            ],
            cwd=str(ROOT),
            check=False,
            capture_output=True,
            text=True,
        )
        assert send.returncode == 0, send.stderr + send.stdout
        body = json.loads(send.stdout)
        assert body["status"] == 200
    finally:
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
