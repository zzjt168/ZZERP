"""租户只读模拟登录探针（必做包 R）：鉴权链路冒烟。

用演示占位凭证走：凭证存在 → HMAC 往返 → 免鉴权 health → 受保护只读 API。
旁路只读；永不打印真实密钥。
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from zzgate.core.demo_credentials import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    DEMO_TENANT_ID,
)

__all__ = [
    "LoginProbeStep",
    "LoginProbeReport",
    "run_login_probe",
    "report_to_json",
    "report_to_markdown",
    "report_to_text",
]

# 默认冒烟的只读受保护路径（不写库）
DEFAULT_PROTECTED_PATH = "/api/v1/meta"


@dataclass
class LoginProbeStep:
    name: str  # credential | hmac | health | protected_readonly
    status: str  # ok | fail | skip
    detail: str = ""
    http_status: int | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "detail": self.detail,
            "http_status": self.http_status,
            "extras": dict(self.extras),
        }


@dataclass
class LoginProbeReport:
    overall: str  # ok | fail
    tenant_id: str
    api_key_hint: str
    steps: list[LoginProbeStep]
    generated_at: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "login_probe",
            "overall": self.overall,
            "tenant_id": self.tenant_id,
            "api_key_hint": self.api_key_hint,
            "steps": [s.as_dict() for s in self.steps],
            "generated_at": self.generated_at,
            "notes": list(self.notes),
            "ok_count": sum(1 for s in self.steps if s.status == "ok"),
            "fail_count": sum(1 for s in self.steps if s.status == "fail"),
            "read_only": True,
        }


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _key_hint(api_key: str) -> str:
    if not api_key:
        return "(empty)"
    if len(api_key) <= 8:
        return api_key[:2] + "***"
    return api_key[:4] + "…" + api_key[-4:]


def _step_credential(*, api_key: str, api_secret: str, tenant_id: str) -> LoginProbeStep:
    extras = {
        "api_key_present": bool(api_key),
        "api_secret_present": bool(api_secret),
        "api_key_is_demo_placeholder": api_key == DEMO_API_KEY
        or api_key.endswith("_not_real"),
        "secret_redacted": True,
        "tenant_id": tenant_id,
    }
    if api_key and api_secret:
        return LoginProbeStep(
            name="credential",
            status="ok",
            detail="placeholder credential present (secret redacted)",
            extras=extras,
        )
    return LoginProbeStep(
        name="credential",
        status="fail",
        detail="api_key or api_secret missing",
        extras=extras,
    )


def _step_hmac(*, api_key: str, api_secret: str) -> LoginProbeStep:
    from zzgate.api.auth import build_canonical, sign_canonical, verify_signature

    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    path = DEFAULT_PROTECTED_PATH
    body = b""
    canonical = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method="GET",
        path_with_query=path,
        body=body,
    )
    sig = sign_canonical(api_secret, canonical)
    ok = verify_signature(secret=api_secret, canonical=canonical, signature=sig)
    bad = verify_signature(
        secret=api_secret, canonical=canonical, signature="0" * max(len(sig), 8)
    )
    extras = {
        "api_key_hint": _key_hint(api_key),
        "sign_roundtrip_ok": ok,
        "tamper_rejected": not bad,
        "secret_redacted": True,
    }
    if ok and not bad:
        return LoginProbeStep(
            name="hmac",
            status="ok",
            detail="HMAC-SHA256 sign/verify roundtrip ok",
            extras=extras,
        )
    return LoginProbeStep(
        name="hmac",
        status="fail",
        detail="HMAC sign/verify failed",
        extras=extras,
    )


def _signed_headers(
    method: str,
    path_with_query: str,
    *,
    api_key: str,
    api_secret: str,
    body: bytes = b"",
) -> dict[str, str]:
    from zzgate.api.auth import build_canonical, sign_canonical

    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method=method,
        path_with_query=path_with_query,
        body=body,
    )
    return {
        "Api-Key": api_key,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(api_secret, canonical),
        "X-Request-ID": f"login-probe-{nonce[:8]}",
    }


def _step_http_get(
    *,
    name: str,
    path: str,
    client: Any,
    headers: dict[str, str] | None = None,
    expect_auth: bool = False,
) -> LoginProbeStep:
    try:
        resp = client.get(path, headers=headers or {})
    except Exception as exc:  # noqa: BLE001
        return LoginProbeStep(
            name=name,
            status="fail",
            detail=f"request error: {type(exc).__name__}: {exc}",
            extras={"path": path},
        )
    code = int(resp.status_code)
    extras: dict[str, Any] = {"path": path}
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            extras["business_code"] = payload.get("code")
            extras["request_id"] = payload.get("request_id") or resp.headers.get(
                "X-Request-ID"
            )
    except Exception:  # noqa: BLE001
        extras["body_preview"] = (resp.text or "")[:120]

    if expect_auth:
        ok = code == 200 and extras.get("business_code", 0) == 0
        detail = (
            "protected readonly API accepted HMAC"
            if ok
            else f"protected API failed http={code}"
        )
    else:
        ok = code == 200
        detail = "health ok (auth exempt)" if ok else f"health failed http={code}"

    return LoginProbeStep(
        name=name,
        status="ok" if ok else "fail",
        detail=detail,
        http_status=code,
        extras=extras,
    )


def run_login_probe(
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    tenant_id: str | None = None,
    protected_path: str = DEFAULT_PROTECTED_PATH,
    client_factory: Callable[[], Any] | None = None,
) -> LoginProbeReport:
    """跑鉴权链路冒烟；默认用演示占位钥 + 进程内 TestClient。"""
    key = api_key if api_key is not None else DEMO_API_KEY
    secret = api_secret if api_secret is not None else DEMO_API_SECRET
    tid = tenant_id or str(DEMO_TENANT_ID)
    notes = [
        "旁路只读；不写源 ERP / UDM",
        "演示占位密钥，禁止生产凭证入仓",
    ]
    steps: list[LoginProbeStep] = [
        _step_credential(api_key=key, api_secret=secret, tenant_id=tid),
        _step_hmac(api_key=key, api_secret=secret),
    ]

    if client_factory is None:
        from fastapi.testclient import TestClient

        from zzgate.api.app import create_app
        from zzgate.api.auth import clear_nonce_cache
        from zzgate.api.deps import reset_ops_runtime

        def _factory() -> Any:
            clear_nonce_cache()
            reset_ops_runtime()
            return TestClient(create_app())

        client_factory = _factory

    client = client_factory()
    steps.append(
        _step_http_get(
            name="health",
            path="/api/v1/health",
            client=client,
            expect_auth=False,
        )
    )
    hdrs = _signed_headers("GET", protected_path, api_key=key, api_secret=secret)
    steps.append(
        _step_http_get(
            name="protected_readonly",
            path=protected_path,
            client=client,
            headers=hdrs,
            expect_auth=True,
        )
    )

    overall = "ok" if all(s.status == "ok" for s in steps) else "fail"
    return LoginProbeReport(
        overall=overall,
        tenant_id=tid,
        api_key_hint=_key_hint(key),
        steps=steps,
        generated_at=_utc_now(),
        notes=notes,
    )


def report_to_json(report: LoginProbeReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: LoginProbeReport) -> str:
    lines = [
        "# ZZGate 租户只读模拟登录探针",
        "",
        f"- overall: **{report.overall}**",
        f"- tenant_id: `{report.tenant_id}`",
        f"- api_key: `{report.api_key_hint}`",
        f"- generated_at: {report.generated_at}",
        "",
        "| step | status | http | detail |",
        "|------|--------|------|--------|",
    ]
    for s in report.steps:
        http = "" if s.http_status is None else str(s.http_status)
        lines.append(f"| `{s.name}` | {s.status} | {http} | {s.detail} |")
    lines.append("")
    for n in report.notes:
        lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)


def report_to_text(report: LoginProbeReport) -> str:
    status = "PASS" if report.overall == "ok" else "FAIL"
    lines = [
        f"Login probe · {status}",
        f"tenant={report.tenant_id} key={report.api_key_hint}",
        f"generated={report.generated_at}",
        "",
    ]
    for s in report.steps:
        http = f" http={s.http_status}" if s.http_status is not None else ""
        lines.append(f"- [{s.status}] {s.name}{http}: {s.detail}")
    return "\n".join(lines) + "\n"
