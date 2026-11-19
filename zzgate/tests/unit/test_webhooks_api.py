"""Webhook 运维 API 烟测（HMAC）。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import get_ops_runtime, reset_ops_runtime, set_ops_runtime
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


def test_register_enqueue_resume() -> None:
    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())

    calls = {"n": 0}

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        calls["n"] += 1
        return 200, "ok"

    get_ops_runtime().webhooks.transport = transport
    get_ops_runtime().webhooks.sleep = lambda s: None

    reg_path = "/api/v1/ops/webhooks/endpoints"
    reg_body, reg_headers = signed_json_post(
        reg_path,
        {
            "tenant_id": "t1",
            "url": "https://example.invalid/hooks",
            "secret": "demo-secret-not-real",
            "endpoint_id": "ep-demo",
            "events": ["stock.low", "sync.failed"],
        },
        request_id="wh-1",
    )
    reg = client.post(reg_path, content=reg_body, headers=reg_headers)
    assert reg.status_code == 200
    assert reg.json()["code"] == 0
    assert reg.json()["request_id"] == "wh-1"
    assert "secret" not in reg.json()["data"]

    enq_path = "/api/v1/ops/webhooks/enqueue"
    enq_body, enq_headers = signed_json_post(
        enq_path,
        {"tenant_id": "t1", "event": "stock.low", "payload": {"sku": "A1", "qty": 1}},
    )
    enq = client.post(enq_path, content=enq_body, headers=enq_headers)
    assert enq.status_code == 200
    assert enq.json()["data"]["count"] == 1
    assert enq.json()["data"]["deliveries"][0]["status"] == "success"
    assert calls["n"] == 1

    bad_body, bad_headers = signed_json_post(
        enq_path,
        {"tenant_id": "t1", "event": "not.real", "payload": {}},
    )
    bad = client.post(enq_path, content=bad_body, headers=bad_headers)
    assert bad.status_code == 400
    set_ops_runtime(None)
