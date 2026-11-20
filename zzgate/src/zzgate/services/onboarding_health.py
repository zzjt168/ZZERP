"""租户接入健康检查清单（必做包 AA）：密钥 / 同步 / webhook 是否就绪。

与包 F M0（现场勘查勾选）和包 M 连通性诊断区分：本清单只回答
「接入三件套是否就绪」，进程内可测，不回显真实密钥。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Sequence

from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET

__all__ = [
    "OnboardingCheck",
    "OnboardingHealthReport",
    "build_onboarding_health",
    "sync_signals_from_log",
]


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class OnboardingCheck:
    id: str  # credentials | sync | webhook
    title: str
    ready: bool
    status: str  # ok | missing | degraded
    detail: str = ""
    extras: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "ready": self.ready,
            "status": self.status,
            "detail": self.detail,
            "extras": dict(self.extras),
            "checkbox": "[x]" if self.ready else "[ ]",
        }


@dataclass
class OnboardingHealthReport:
    tenant_id: str
    overall_ready: bool
    checks: list[OnboardingCheck]
    generated_at: str
    note: str = "密钥/同步/webhook 三件套就绪检查；旁路只读；无真实密钥明文"

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "onboarding_health",
            "tenant_id": self.tenant_id,
            "overall_ready": self.overall_ready,
            "ready_count": sum(1 for c in self.checks if c.ready),
            "check_count": len(self.checks),
            "checks": [c.as_dict() for c in self.checks],
            "generated_at": self.generated_at,
            "note": self.note,
            "readonly": True,
        }


def _fmt_finished(finished_at: datetime | None) -> str | None:
    if finished_at is None:
        return None
    if finished_at.tzinfo is None:
        return finished_at.strftime("%Y-%m-%dT%H:%M:%SZ")
    return finished_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sync_signals_from_log(
    records: Iterable[Any],
    *,
    tenant_id: str,
) -> tuple[int, str | None, str | None]:
    """Derive (success_count, last_ok_at, last_fail_reason) from sync_log rows."""
    success = 0
    last_ok: datetime | None = None
    last_fail_at: datetime | None = None
    last_fail_reason: str | None = None
    for rec in records:
        if str(getattr(rec, "tenant_id", "")) != str(tenant_id):
            continue
        status = str(getattr(rec, "status", "") or "")
        finished = getattr(rec, "finished_at", None)
        if status == "success":
            success += 1
            if finished is not None and (last_ok is None or finished > last_ok):
                last_ok = finished
        elif status in {"failed", "partial"}:
            if finished is not None and (
                last_fail_at is None or finished > last_fail_at
            ):
                last_fail_at = finished
                last_fail_reason = getattr(rec, "error_summary", None) or status
    return success, _fmt_finished(last_ok), last_fail_reason


def _ep_tenant(ep: Any) -> str:
    if isinstance(ep, dict):
        return str(ep.get("tenant_id") or "")
    return str(getattr(ep, "tenant_id", "") or "")


def _ep_paused(ep: Any) -> bool:
    if isinstance(ep, dict):
        return bool(ep.get("paused", False))
    return bool(getattr(ep, "paused", False))


def _ep_events(ep: Any) -> Sequence[str]:
    raw = ep.get("events") if isinstance(ep, dict) else getattr(ep, "events", ())
    return [str(x) for x in (raw or ())]


def _check_credentials(
    *,
    has_demo_pair: bool,
    provisioned: bool,
    has_encrypted_hmac_slot: bool,
) -> OnboardingCheck:
    extras = {
        "demo_credentials_present": has_demo_pair,
        "provisioned": provisioned,
        "has_encrypted_hmac_slot": has_encrypted_hmac_slot,
        "secret_value_redacted": True,
    }
    if has_demo_pair or (provisioned and has_encrypted_hmac_slot):
        return OnboardingCheck(
            id="credentials",
            title="API 密钥就绪",
            ready=True,
            status="ok",
            detail="演示钥或开通槽（HMAC 密文）已就绪；明文不落盘",
            extras=extras,
        )
    if provisioned and not has_encrypted_hmac_slot:
        return OnboardingCheck(
            id="credentials",
            title="API 密钥就绪",
            ready=False,
            status="degraded",
            detail="租户已开通但缺少 HMAC 密文槽",
            extras=extras,
        )
    return OnboardingCheck(
        id="credentials",
        title="API 密钥就绪",
        ready=False,
        status="missing",
        detail="未发现演示钥或开通密钥槽",
        extras=extras,
    )


def _check_sync(
    *,
    sync_success_count: int,
    last_ok_at: str | None,
    last_fail_reason: str | None,
) -> OnboardingCheck:
    extras = {
        "sync_success_count": int(sync_success_count),
        "last_ok_at": last_ok_at,
        "last_fail_reason": last_fail_reason,
    }
    if sync_success_count > 0:
        return OnboardingCheck(
            id="sync",
            title="同步就绪",
            ready=True,
            status="ok",
            detail=f"至少一次成功同步（last_ok={last_ok_at or 'unknown'}）",
            extras=extras,
        )
    if last_fail_reason:
        return OnboardingCheck(
            id="sync",
            title="同步就绪",
            ready=False,
            status="degraded",
            detail=f"尚无成功同步；最近失败：{last_fail_reason}",
            extras=extras,
        )
    return OnboardingCheck(
        id="sync",
        title="同步就绪",
        ready=False,
        status="missing",
        detail="尚无同步记录",
        extras=extras,
    )


def _check_webhook(
    *,
    endpoint_count: int,
    active_count: int,
    event_coverage: Sequence[str],
) -> OnboardingCheck:
    extras = {
        "endpoint_count": int(endpoint_count),
        "active_count": int(active_count),
        "event_coverage": list(event_coverage),
    }
    if active_count > 0:
        return OnboardingCheck(
            id="webhook",
            title="Webhook 就绪",
            ready=True,
            status="ok",
            detail=f"已注册 {active_count} 个未暂停端点",
            extras=extras,
        )
    if endpoint_count > 0:
        return OnboardingCheck(
            id="webhook",
            title="Webhook 就绪",
            ready=False,
            status="degraded",
            detail="有端点但均已暂停",
            extras=extras,
        )
    return OnboardingCheck(
        id="webhook",
        title="Webhook 就绪",
        ready=False,
        status="missing",
        detail="未注册 Webhook 端点",
        extras=extras,
    )


def build_onboarding_health(
    *,
    tenant_id: str,
    has_demo_pair: bool | None = None,
    provisioned: bool = False,
    has_encrypted_hmac_slot: bool = False,
    sync_success_count: int = 0,
    last_ok_at: str | None = None,
    last_fail_reason: str | None = None,
    webhook_endpoints: Iterable[Any] | None = None,
    now: datetime | None = None,
) -> OnboardingHealthReport:
    """Assemble three-check onboarding readiness report."""
    if has_demo_pair is None:
        has_demo_pair = bool(DEMO_API_KEY) and bool(DEMO_API_SECRET)

    tenant_eps = [
        ep for ep in list(webhook_endpoints or []) if _ep_tenant(ep) == str(tenant_id)
    ]
    active = [ep for ep in tenant_eps if not _ep_paused(ep)]
    events: list[str] = []
    for ep in active:
        for ev in _ep_events(ep):
            if ev not in events:
                events.append(ev)

    checks = [
        _check_credentials(
            has_demo_pair=bool(has_demo_pair),
            provisioned=provisioned,
            has_encrypted_hmac_slot=has_encrypted_hmac_slot,
        ),
        _check_sync(
            sync_success_count=sync_success_count,
            last_ok_at=last_ok_at,
            last_fail_reason=last_fail_reason,
        ),
        _check_webhook(
            endpoint_count=len(tenant_eps),
            active_count=len(active),
            event_coverage=events,
        ),
    ]
    return OnboardingHealthReport(
        tenant_id=str(tenant_id),
        overall_ready=all(c.ready for c in checks),
        checks=checks,
        generated_at=utc_now_iso(now),
    )
