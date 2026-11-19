"""死信处理台 API：list / replay / resolve（HMAC）。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import OpsRuntime, reset_ops_runtime, set_ops_runtime
from tests.unit.ops_hmac import reset_auth, signed_headers


def _client() -> tuple[TestClient, OpsRuntime]:
    reset_auth()
    rt = reset_ops_runtime()
    return TestClient(create_app()), rt


def test_list_replay_resolve() -> None:
    client, rt = _client()
    rec = rt.dead_letters.write(
        tenant_id="00000000-0000-4000-8000-000000000001",
        entity="doc_header",
        payload={"doc_no": "BAD-1"},
        error_message="invalid amount",
        error_code="CLEANSE",
    )

    path = f"/api/v1/ops/dead-letters?tenant_id={rec.tenant_id}&status=open"
    r = client.get(path, headers=signed_headers("GET", path, request_id="dlq-1"))
    assert r.status_code == 200
    body = r.json()
    assert body["code"] == 0
    assert body["request_id"] == "dlq-1"
    assert body["data"]["count"] == 1
    assert body["data"]["items"][0]["dlq_id"] == rec.dlq_id

    replay_path = f"/api/v1/ops/dead-letters/{rec.dlq_id}/replay"
    r2 = client.post(replay_path, headers=signed_headers("POST", replay_path))
    assert r2.status_code == 200
    assert r2.json()["data"]["item"]["status"] == "retried"
    assert r2.json()["data"]["item"]["retry_count"] == 1

    rec2 = rt.dead_letters.write(
        tenant_id=rec.tenant_id,
        entity="doc_header",
        payload={"doc_no": "BAD-2"},
        error_message="bad",
    )
    resolve_path = f"/api/v1/ops/dead-letters/{rec2.dlq_id}/resolve"
    r3 = client.post(resolve_path, headers=signed_headers("POST", resolve_path))
    assert r3.status_code == 200
    assert r3.json()["data"]["item"]["status"] == "resolved"
    assert rt.dead_letters.count_open(rec.tenant_id) == 0

    audits = rt.audit.query(tenant_id=rec.tenant_id, event_type="admin.change")
    actions = {a.detail.get("action") for a in audits}
    assert "dead_letter.replay" in actions
    assert "dead_letter.resolve" in actions


def test_replay_missing_404() -> None:
    client, _ = _client()
    path = "/api/v1/ops/dead-letters/00000000-0000-4000-8000-000000000099/replay"
    r = client.post(path, headers=signed_headers("POST", path))
    assert r.status_code == 404


def test_cannot_replay_resolved() -> None:
    client, rt = _client()
    rec = rt.dead_letters.write(
        tenant_id="t1",
        entity="md_product",
        payload={},
        error_message="x",
    )
    rt.dead_letters.mark_resolved(rec.dlq_id)
    path = f"/api/v1/ops/dead-letters/{rec.dlq_id}/replay"
    r = client.post(path, headers=signed_headers("POST", path))
    assert r.status_code == 400


def test_dead_letters_require_hmac() -> None:
    client, _ = _client()
    r = client.get("/api/v1/ops/dead-letters")
    assert r.status_code == 401


def teardown_module(_mod=None) -> None:
    set_ops_runtime(None)
