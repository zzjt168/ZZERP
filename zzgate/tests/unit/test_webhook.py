"""Webhook：签名、指数退避、失败暂停。"""

from __future__ import annotations

from zzgate.services.webhook import (
    HEADER_SIGNATURE,
    WEBHOOK_MAX_ATTEMPTS,
    WEBHOOK_PAUSE_AFTER_FAILURES,
    DeliveryStatus,
    WebhookDispatcher,
    WebhookEndpoint,
    backoff_seconds,
    build_signed_headers,
    sign_payload,
)


def test_backoff_exponential() -> None:
    assert backoff_seconds(1, base=1.0) == 1.0
    assert backoff_seconds(2, base=1.0) == 2.0
    assert backoff_seconds(3, base=1.0) == 4.0
    assert backoff_seconds(10, base=1.0) == 60.0  # capped


def test_sign_payload_stable() -> None:
    body = b'{"a":1}'
    a = sign_payload(
        secret="demo-secret",
        timestamp="2026-11-19T00:00:00Z",
        nonce="n1",
        event="stock.low",
        body=body,
    )
    b = sign_payload(
        secret="demo-secret",
        timestamp="2026-11-19T00:00:00Z",
        nonce="n1",
        event="stock.low",
        body=body,
    )
    assert a == b
    assert len(a) == 64
    headers = build_signed_headers(
        secret="demo-secret",
        event="stock.low",
        body=body,
        timestamp="2026-11-19T00:00:00Z",
        nonce="n1",
    )
    assert headers[HEADER_SIGNATURE] == a


def test_deliver_success_signed(monkeypatch) -> None:
    sleeps: list[float] = []
    captured: list[tuple[str, bytes, dict]] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        captured.append((url, body, dict(headers)))
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=sleeps.append)
    ep = WebhookEndpoint(
        endpoint_id="ep-1",
        tenant_id="t1",
        url="https://example.invalid/hook",
        secret="demo-webhook-secret",
    )
    disp.register(ep)
    recs = disp.enqueue(
        tenant_id="t1",
        event="doc.created",
        payload={"doc_no": "SO-1"},
    )
    assert len(recs) == 1
    assert recs[0].status is DeliveryStatus.SUCCESS
    assert len(recs[0].attempts) == 1
    assert sleeps == []
    assert HEADER_SIGNATURE in captured[0][2]
    assert captured[0][2]["X-ZZ-Event"] == "doc.created"


def test_retry_then_success() -> None:
    calls = {"n": 0}
    sleeps: list[float] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        calls["n"] += 1
        if calls["n"] < 3:
            return 500, "boom"
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=sleeps.append, max_attempts=5)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep-1",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="s",
        )
    )
    recs = disp.enqueue(tenant_id="t1", event="ar.overdue", payload={"partner": "C1"})
    assert recs[0].status is DeliveryStatus.SUCCESS
    assert len(recs[0].attempts) == 3
    assert sleeps == [1.0, 2.0]


def test_exhausted_retries_mark_dead_and_pause() -> None:
    sleeps: list[float] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        return 503, "down"

    disp = WebhookDispatcher(
        transport=transport,
        sleep=sleeps.append,
        max_attempts=WEBHOOK_MAX_ATTEMPTS,
        pause_after=WEBHOOK_PAUSE_AFTER_FAILURES,
    )
    ep = WebhookEndpoint(
        endpoint_id="ep-1",
        tenant_id="t1",
        url="https://example.invalid/hook",
        secret="s",
    )
    disp.register(ep)

    # 连续失败达到 pause_after
    for _ in range(WEBHOOK_PAUSE_AFTER_FAILURES):
        recs = disp.enqueue(tenant_id="t1", event="sync.failed", payload={"err": "x"})
        assert recs[0].status is DeliveryStatus.DEAD
        assert len(recs[0].attempts) == WEBHOOK_MAX_ATTEMPTS

    assert ep.paused is True
    assert ep.consecutive_failures >= WEBHOOK_PAUSE_AFTER_FAILURES

    # 暂停后新事件直接 paused，不调用 transport
    before = len(sleeps)
    recs = disp.enqueue(tenant_id="t1", event="stock.low", payload={"sku": "A"})
    assert recs[0].status is DeliveryStatus.PAUSED
    assert len(sleeps) == before  # 无新退避

    disp.resume("ep-1")
    assert ep.paused is False


def test_unsupported_event() -> None:
    disp = WebhookDispatcher(transport=lambda *a: (200, "ok"), sleep=lambda s: None)
    try:
        disp.enqueue(tenant_id="t1", event="nope", payload={})
        assert False, "expected ValueError"
    except ValueError as exc:
        assert "unsupported" in str(exc)
