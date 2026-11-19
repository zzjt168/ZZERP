"""包 H · Prometheus 风格指标端点。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.adapters.circuit_breaker import AdapterCircuitBreaker, get_circuit_breaker
from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime
from zzgate.services.metrics import MetricsRegistry, get_metrics_registry


def test_registry_render_contains_required_series() -> None:
    reg = MetricsRegistry()
    reg.observe_request(method="GET", path="/api/v1/products", status_code=200)
    reg.observe_request(
        method="GET",
        path="/api/v1/orders",
        status_code=401,
        business_code=1006,
    )
    reg.set_sync_lag_seconds(42.5)
    reg.set_dead_letter_open(3)
    br = AdapterCircuitBreaker(name="gjp", failure_threshold=1)
    try:
        br.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
    except RuntimeError:
        pass
    reg.circuit_provider = lambda: br

    text = reg.render_prometheus()
    assert "zzgate_requests_total" in text
    assert 'path="/api/v1/products"' in text
    assert "zzgate_auth_fail_total 1" in text
    assert "zzgate_sync_lag_seconds 42.500" in text
    assert "zzgate_dead_letter_open 3" in text
    assert "zzgate_circuit_breaker_state" in text
    assert 'state="open"' in text
    assert "zzgate_circuit_breaker_failures" in text


def test_metrics_endpoint_prometheus_and_json() -> None:
    reset_ops_runtime()
    client = TestClient(create_app())
    # 触发请求计数
    client.get("/api/v1/health")
    # 鉴权失败
    bad = client.get("/api/v1/products")
    assert bad.status_code == 401

    resp = client.get("/api/v1/metrics")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers.get("content-type", "")
    body = resp.text
    assert "zzgate_requests_total" in body
    assert "zzgate_auth_fail_total" in body
    assert "zzgate_sync_lag_seconds" in body
    assert "zzgate_dead_letter_open" in body
    assert "zzgate_circuit_breaker_state" in body
    assert "password" not in body.lower()
    assert "master_key" not in body.lower()

    js = client.get("/api/v1/metrics/json")
    assert js.status_code == 200
    envelope = js.json()
    assert envelope["code"] == 0
    data = envelope["data"]
    assert "auth_fail_total" in data
    assert "circuit_breaker" in data
    assert data["auth_fail_total"] >= 1


def test_metrics_reflect_dead_letters_and_circuit() -> None:
    rt = reset_ops_runtime()
    rt.dead_letters.write(
        tenant_id="00000000-0000-4000-8000-000000000001",
        entity="doc_header",
        payload={"x": 1},
        error_message="bad",
    )
    br = get_circuit_breaker("gjp", create=True)
    assert br is not None
    br.failure_threshold = 1
    try:
        br.call(lambda: (_ for _ in ()).throw(RuntimeError("down")))
    except RuntimeError:
        pass

    client = TestClient(create_app())
    text = client.get("/api/v1/metrics").text
    assert "zzgate_dead_letter_open 1" in text
    assert 'state="open"' in text

    # 注册表观察
    reg = get_metrics_registry()
    snap = reg.snapshot()
    assert snap["circuit_breaker"]["state"] == "open"
