"""Webhook 推送：签名头、指数退避重试、连续失败暂停（可测）。

事件（§6）：stock.low / ar.overdue / doc.created / sync.failed（另保留 ai.alert）。
真实密钥不得入库；单测注入占位 secret + 假 transport。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Mapping, MutableMapping, Protocol

# ---------------------------------------------------------------------------
# 常量（可测 / 可配置）
# ---------------------------------------------------------------------------

WEBHOOK_EVENTS = frozenset(
    {
        "stock.low",
        "ar.overdue",
        "doc.created",
        "sync.failed",
        "ai.alert",
    }
)

# 指数退避：delay = BASE * 2^(attempt-1)，封顶 MAX
WEBHOOK_RETRY_BASE_SECONDS = 1.0
WEBHOOK_RETRY_MAX_SECONDS = 60.0
WEBHOOK_MAX_ATTEMPTS = 5
# 同一 endpoint 连续失败达阈值 → 暂停投递
WEBHOOK_PAUSE_AFTER_FAILURES = 3

HEADER_TIMESTAMP = "X-ZZ-Timestamp"
HEADER_NONCE = "X-ZZ-Nonce"
HEADER_SIGNATURE = "X-ZZ-Signature"
HEADER_EVENT = "X-ZZ-Event"
HEADER_DELIVERY_ID = "X-ZZ-Delivery-Id"
HEADER_API_KEY = "X-ZZ-Api-Key"


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    PAUSED = "paused"
    SILENCED = "silenced"  # 维护期静默窗口（包 R）
    DEAD = "dead"  # 耗尽重试


Transport = Callable[[str, bytes, Mapping[str, str]], tuple[int, str]]
"""POST(url, body, headers) → (status_code, response_text)."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def backoff_seconds(attempt: int, *, base: float = WEBHOOK_RETRY_BASE_SECONDS) -> float:
    """1-based attempt → exponential delay, capped."""
    if attempt < 1:
        attempt = 1
    delay = base * (2 ** (attempt - 1))
    return min(delay, WEBHOOK_RETRY_MAX_SECONDS)


def sign_payload(
    *,
    secret: str,
    timestamp: str,
    nonce: str,
    event: str,
    body: bytes,
) -> str:
    """HMAC-SHA256 hex over ``timestamp\\nnonce\\nevent\\nbody``."""
    if not secret:
        raise ValueError("webhook secret must not be empty")
    material = b"\n".join(
        [
            timestamp.encode("utf-8"),
            nonce.encode("utf-8"),
            event.encode("utf-8"),
            body,
        ]
    )
    return hmac.new(secret.encode("utf-8"), material, hashlib.sha256).hexdigest()


def verify_webhook_signature(
    *,
    secret: str,
    timestamp: str,
    nonce: str,
    event: str,
    body: bytes,
    signature: str,
) -> bool:
    """客户侧验签：与 ``sign_payload`` 同一材料；constant-time compare。"""
    if not secret or not signature:
        return False
    expected = sign_payload(
        secret=secret,
        timestamp=timestamp,
        nonce=nonce,
        event=event,
        body=body,
    )
    return hmac.compare_digest(expected.lower(), signature.strip().lower())


def build_signed_headers(
    *,
    secret: str,
    event: str,
    body: bytes,
    api_key: str = "demo-api-key",
    delivery_id: str | None = None,
    timestamp: str | None = None,
    nonce: str | None = None,
) -> dict[str, str]:
    ts = timestamp or utc_now_iso()
    n = nonce or uuid.uuid4().hex
    did = delivery_id or str(uuid.uuid4())
    sig = sign_payload(secret=secret, timestamp=ts, nonce=n, event=event, body=body)
    return {
        HEADER_API_KEY: api_key,
        HEADER_TIMESTAMP: ts,
        HEADER_NONCE: n,
        HEADER_SIGNATURE: sig,
        HEADER_EVENT: event,
        HEADER_DELIVERY_ID: did,
        "Content-Type": "application/json",
    }


@dataclass
class WebhookEndpoint:
    endpoint_id: str
    tenant_id: str
    url: str
    secret: str  # 占位/测试用；生产应从 tenant_secret 解密
    api_key: str = "demo-api-key"
    events: frozenset[str] = field(default_factory=lambda: WEBHOOK_EVENTS)
    paused: bool = False
    consecutive_failures: int = 0
    pause_reason: str | None = None


@dataclass
class DeliveryAttempt:
    attempt: int
    status_code: int | None
    error: str | None
    at: str
    delay_seconds: float = 0.0


@dataclass
class DeliveryRecord:
    delivery_id: str
    tenant_id: str
    endpoint_id: str
    event: str
    payload: dict[str, Any]
    status: DeliveryStatus = DeliveryStatus.PENDING
    attempts: list[DeliveryAttempt] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def as_dict(self) -> dict[str, Any]:
        return {
            "delivery_id": self.delivery_id,
            "tenant_id": self.tenant_id,
            "endpoint_id": self.endpoint_id,
            "event": self.event,
            "status": self.status.value,
            "attempts": [
                {
                    "attempt": a.attempt,
                    "status_code": a.status_code,
                    "error": a.error,
                    "at": a.at,
                    "delay_seconds": a.delay_seconds,
                }
                for a in self.attempts
            ],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class SleepFn(Protocol):
    def __call__(self, seconds: float) -> None: ...


def _default_transport(url: str, body: bytes, headers: Mapping[str, str]) -> tuple[int, str]:
    """Minimal stdlib POST — production may swap httpx."""
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        url,
        data=body,
        headers=dict(headers),
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 — caller controls URL
            return int(resp.status), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        return int(exc.code), text
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc)


@dataclass
class WebhookDispatcher:
    """投递编排：签名 → POST → 退避重试 → 连续失败暂停；维护期静默（包 R）。"""

    endpoints: MutableMapping[str, WebhookEndpoint] = field(default_factory=dict)
    deliveries: list[DeliveryRecord] = field(default_factory=list)
    transport: Transport = field(default=_default_transport)
    sleep: SleepFn = field(default=time.sleep)
    max_attempts: int = WEBHOOK_MAX_ATTEMPTS
    pause_after: int = WEBHOOK_PAUSE_AFTER_FAILURES
    retry_base: float = WEBHOOK_RETRY_BASE_SECONDS
    # 可选注入；默认读全局 MemorySilenceStore
    silence_store: Any = None

    def register(self, endpoint: WebhookEndpoint) -> WebhookEndpoint:
        self.endpoints[endpoint.endpoint_id] = endpoint
        return endpoint

    def list_endpoints(self, tenant_id: str | None = None) -> list[WebhookEndpoint]:
        items = list(self.endpoints.values())
        if tenant_id:
            items = [e for e in items if e.tenant_id == tenant_id]
        return items

    def resume(self, endpoint_id: str) -> WebhookEndpoint:
        ep = self.endpoints[endpoint_id]
        ep.paused = False
        ep.consecutive_failures = 0
        ep.pause_reason = None
        return ep

    def _active_silence(self, tenant_id: str) -> Any:
        store = self.silence_store
        if store is None:
            try:
                from zzgate.services.alert_silence import get_silence_store

                store = get_silence_store()
            except Exception:  # noqa: BLE001
                return None
        return store.is_silenced(tenant_id=tenant_id)

    def enqueue(
        self,
        *,
        tenant_id: str,
        event: str,
        payload: dict[str, Any],
        endpoint_id: str | None = None,
    ) -> list[DeliveryRecord]:
        if event not in WEBHOOK_EVENTS:
            raise ValueError(f"unsupported webhook event: {event}")
        targets = self.list_endpoints(tenant_id)
        if endpoint_id:
            targets = [e for e in targets if e.endpoint_id == endpoint_id]
        targets = [e for e in targets if event in e.events]
        out: list[DeliveryRecord] = []
        for ep in targets:
            rec = DeliveryRecord(
                delivery_id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                endpoint_id=ep.endpoint_id,
                event=event,
                payload=dict(payload),
            )
            self.deliveries.append(rec)
            self._deliver(rec, ep)
            out.append(rec)
        return out

    def _deliver(self, rec: DeliveryRecord, ep: WebhookEndpoint) -> None:
        silence = self._active_silence(rec.tenant_id)
        if silence is not None:
            rec.status = DeliveryStatus.SILENCED
            rec.updated_at = utc_now_iso()
            rec.attempts.append(
                DeliveryAttempt(
                    attempt=0,
                    status_code=None,
                    error=f"silenced:{getattr(silence, 'window_id', 'unknown')}"
                    f":{getattr(silence, 'reason', 'maintenance')}",
                    at=utc_now_iso(),
                    delay_seconds=0.0,
                )
            )
            return

        if ep.paused:
            rec.status = DeliveryStatus.PAUSED
            rec.updated_at = utc_now_iso()
            return

        body = json.dumps(
            {
                "event": rec.event,
                "tenant_id": rec.tenant_id,
                "delivery_id": rec.delivery_id,
                "occurred_at": utc_now_iso(),
                "data": rec.payload,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        for attempt in range(1, self.max_attempts + 1):
            delay = 0.0 if attempt == 1 else backoff_seconds(attempt - 1, base=self.retry_base)
            if delay > 0:
                self.sleep(delay)

            headers = build_signed_headers(
                secret=ep.secret,
                event=rec.event,
                body=body,
                api_key=ep.api_key,
                delivery_id=rec.delivery_id,
            )
            status_code, text = self.transport(ep.url, body, headers)
            ok = 200 <= status_code < 300
            rec.attempts.append(
                DeliveryAttempt(
                    attempt=attempt,
                    status_code=status_code or None,
                    error=None if ok else (text[:500] or f"http_{status_code}"),
                    at=utc_now_iso(),
                    delay_seconds=delay,
                )
            )
            rec.updated_at = utc_now_iso()
            if ok:
                rec.status = DeliveryStatus.SUCCESS
                ep.consecutive_failures = 0
                ep.pause_reason = None
                return

            # 失败路径
            if attempt >= self.max_attempts:
                rec.status = DeliveryStatus.DEAD
                ep.consecutive_failures += 1
                if ep.consecutive_failures >= self.pause_after:
                    ep.paused = True
                    ep.pause_reason = (
                        f"paused after {ep.consecutive_failures} consecutive delivery failures"
                    )
                return

        rec.status = DeliveryStatus.FAILED
        rec.updated_at = utc_now_iso()

    def list_failures(
        self,
        *,
        tenant_id: str | None = None,
        statuses: frozenset[DeliveryStatus] | None = None,
        limit: int = 100,
    ) -> list[DeliveryRecord]:
        """失败回放队列：列出 failed / dead / paused 投递。"""
        want = statuses or frozenset(
            {DeliveryStatus.FAILED, DeliveryStatus.DEAD, DeliveryStatus.PAUSED}
        )
        items = [
            d
            for d in self.deliveries
            if d.status in want and (tenant_id is None or d.tenant_id == tenant_id)
        ]
        # 最新失败优先
        items.sort(key=lambda d: d.updated_at, reverse=True)
        return items[: max(1, min(int(limit), 500))]

    def get_delivery(self, delivery_id: str) -> DeliveryRecord | None:
        for d in self.deliveries:
            if d.delivery_id == delivery_id:
                return d
        return None

    def replay(
        self,
        delivery_id: str,
        *,
        resume_endpoint: bool = True,
    ) -> DeliveryRecord:
        """手动重放：按原 payload 新建投递并立即投递。

        若 endpoint 因连续失败暂停，默认先 resume 再投（旁路运维动作）。
        """
        src = self.get_delivery(delivery_id)
        if src is None:
            raise KeyError(f"delivery not found: {delivery_id}")
        ep = self.endpoints.get(src.endpoint_id)
        if ep is None:
            raise KeyError(f"endpoint not found: {src.endpoint_id}")
        if resume_endpoint and ep.paused:
            self.resume(ep.endpoint_id)
        created = self.enqueue(
            tenant_id=src.tenant_id,
            event=src.event,
            payload=dict(src.payload),
            endpoint_id=src.endpoint_id,
        )
        if not created:
            raise RuntimeError("replay produced no delivery")
        # 标记源记录已被回放（不改原 status，仅 meta 风格字段放 payload 旁）
        src.updated_at = utc_now_iso()
        return created[0]
