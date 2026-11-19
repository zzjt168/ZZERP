"""库存低于安全线 → stock.low webhook。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime, set_ops_runtime
from zzgate.services.stock_low import (
    DEFAULT_SAFETY_QTY,
    STOCK_LOW_SELECT_SQL,
    find_low_stock,
    scan_and_push,
)
from zzgate.services.webhook import DeliveryStatus, WebhookDispatcher, WebhookEndpoint
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


def test_find_low_stock_deterministic() -> None:
    rows = [
        {"sku_code": "A", "warehouse_code": "W1", "qty_on_hand": 10, "safety_qty": 20},
        {"sku_code": "B", "warehouse_code": "W1", "qty_on_hand": 50, "safety_qty": 20},
        {"sku_code": "C", "warehouse_code": "W1", "qty_on_hand": 5},  # default safety
    ]
    low = find_low_stock(rows, default_safety_qty=30)
    codes = [r.sku_code for r in low]
    assert codes == ["C", "A"]
    assert low[0].qty_short == 25.0
    assert "v_ai_stock_low" in STOCK_LOW_SELECT_SQL
    assert DEFAULT_SAFETY_QTY == 50.0


def test_scan_and_push_stock_low_webhook() -> None:
    captured: list[tuple[str, bytes, dict]] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        captured.append((url, body, dict(headers)))
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=lambda s: None)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep-low",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="demo-webhook-secret",
            events=frozenset({"stock.low"}),
        )
    )
    result = scan_and_push(
        tenant_id="t1",
        rows=[
            {"sku_code": "SKU-1", "warehouse_code": "WH", "qty_on_hand": 2, "safety_qty": 10},
            {"sku_code": "SKU-2", "warehouse_code": "WH", "qty_on_hand": 100, "safety_qty": 10},
        ],
        dispatcher=disp,
        push=True,
        batch=True,
    )
    assert result.as_dict()["low_count"] == 1
    assert result.pushed is True
    assert len(result.deliveries) == 1
    assert result.deliveries[0].status is DeliveryStatus.SUCCESS
    assert result.deliveries[0].event == "stock.low"
    assert captured[0][2]["X-ZZ-Event"] == "stock.low"
    assert b"SKU-1" in captured[0][1]
    assert b"SKU-2" not in captured[0][1]


def test_stock_low_scan_api() -> None:
    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())

    # register webhook
    path = "/api/v1/ops/webhooks/endpoints"
    body, headers = signed_json_post(
        path,
        {
            "tenant_id": "t1",
            "url": "https://example.invalid/hook",
            "secret": "demo-webhook-secret",
            "endpoint_id": "ep1",
            "events": ["stock.low"],
        },
    )
    # inject transport that always succeeds
    from zzgate.api.deps import get_ops_runtime

    rt = get_ops_runtime()
    rt.webhooks.transport = lambda *a: (200, "ok")
    rt.webhooks.sleep = lambda s: None
    r = client.post(path, content=body, headers=headers)
    assert r.status_code == 200

    scan_path = "/api/v1/ops/stock-low/scan"
    scan_body, scan_headers = signed_json_post(
        scan_path,
        {
            "tenant_id": "t1",
            "rows": [
                {
                    "sku_code": "LOW-1",
                    "warehouse_code": "WH",
                    "qty_on_hand": 1,
                    "safety_qty": 5,
                }
            ],
            "push": True,
        },
        request_id="stock-low-1",
    )
    resp = client.post(scan_path, content=scan_body, headers=scan_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["code"] == 0
    assert data["request_id"] == "stock-low-1"
    assert data["data"]["low_count"] == 1
    assert data["data"]["pushed"] is True
    assert data["data"]["deliveries"][0]["event"] == "stock.low"
    assert data["data"]["deliveries"][0]["status"] == "success"

    sql_path = "/api/v1/ops/stock-low/sql"
    sql = client.get(sql_path, headers=signed_headers("GET", sql_path))
    assert sql.json()["data"]["view"] == "zz.v_ai_stock_low"
    set_ops_runtime(None)
