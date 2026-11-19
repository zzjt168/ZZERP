"""包 H · 管家婆适配器熔断：开闸 / 半开 / sync.failed 钩子。"""

from __future__ import annotations

import pytest

from zzgate.adapters.circuit_breaker import (
    AdapterCircuitBreaker,
    CircuitGuardedAdapter,
    CircuitOpenError,
    CircuitState,
    make_sync_failed_hook,
)
from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter, MockSqlExecutor
from zzgate.services.webhook import WebhookDispatcher, WebhookEndpoint
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"


def test_opens_after_consecutive_failures_and_alerts() -> None:
    alerts: list[dict] = []

    disp = WebhookDispatcher(
        transport=lambda url, body, headers: (200, "ok"),
        sleep=lambda _s: None,
    )
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep1",
            tenant_id="t1",
            url="http://127.0.0.1/hook",
            secret="demo_secret_not_real",
            events=frozenset({"sync.failed"}),
        )
    )

    br = AdapterCircuitBreaker(
        name="gjp",
        failure_threshold=3,
        recovery_timeout_seconds=30,
        on_open=make_sync_failed_hook(
            tenant_id="t1",
            webhooks=disp,
            alert_fn=lambda p: alerts.append(p),
        ),
    )

    def boom() -> None:
        raise RuntimeError("sql timeout")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            br.call(boom)
        assert br.state is CircuitState.CLOSED

    with pytest.raises(RuntimeError):
        br.call(boom)
    assert br.state is CircuitState.OPEN
    assert len(alerts) == 1
    assert alerts[0]["reason"] == "circuit_open"
    assert any(r.event == "sync.failed" for r in disp.deliveries)

    with pytest.raises(CircuitOpenError):
        br.call(lambda: 1)


def test_half_open_probe_success_closes() -> None:
    clock = {"t": 0.0}

    br = AdapterCircuitBreaker(
        name="gjp",
        failure_threshold=2,
        recovery_timeout_seconds=10,
        clock=lambda: clock["t"],
    )
    for _ in range(2):
        with pytest.raises(RuntimeError):
            br.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
    assert br.state is CircuitState.OPEN

    clock["t"] = 10.0
    assert br.state is CircuitState.HALF_OPEN
    assert br.call(lambda: "ok") == "ok"
    assert br.state is CircuitState.CLOSED
    assert br.consecutive_failures == 0


def test_half_open_probe_failure_reopens() -> None:
    clock = {"t": 0.0}
    opened = {"n": 0}
    br = AdapterCircuitBreaker(
        name="gjp",
        failure_threshold=1,
        recovery_timeout_seconds=5,
        clock=lambda: clock["t"],
        on_open=lambda _b, _e: opened.__setitem__("n", opened["n"] + 1),
    )
    with pytest.raises(RuntimeError):
        br.call(lambda: (_ for _ in ()).throw(RuntimeError("fail1")))
    assert br.state is CircuitState.OPEN
    assert opened["n"] == 1

    clock["t"] = 5.0
    assert br.state is CircuitState.HALF_OPEN
    with pytest.raises(RuntimeError):
        br.call(lambda: (_ for _ in ()).throw(RuntimeError("probe fail")))
    assert br.state is CircuitState.OPEN
    assert opened["n"] == 2


def test_guarded_adapter_blocks_when_open() -> None:
    class BoomExecutor(MockSqlExecutor):
        def execute(self, sql, params=None):  # type: ignore[no-untyped-def]
            raise RuntimeError("db down")

    executor = BoomExecutor({"Ptype": []})
    raw = GjpSqlServerAdapter(MAPPING, executor=executor, page_size=10)
    br = AdapterCircuitBreaker(name="gjp", failure_threshold=2, recovery_timeout_seconds=60)
    guarded = CircuitGuardedAdapter(adapter=raw, breaker=br)

    with pytest.raises(RuntimeError):
        guarded.test_connection()
    with pytest.raises(RuntimeError):
        guarded.test_connection()
    assert br.state is CircuitState.OPEN
    with pytest.raises(CircuitOpenError):
        guarded.test_connection()


def test_prometheus_state_encoding() -> None:
    br = AdapterCircuitBreaker(failure_threshold=1)
    assert br.prometheus_state() == 0
    with pytest.raises(RuntimeError):
        br.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
    assert br.prometheus_state() == 2
    assert br.as_dict()["state"] == "open"
