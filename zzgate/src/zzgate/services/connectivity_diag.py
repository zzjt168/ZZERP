"""客户侧连通性诊断 CLI（必做包 M）：DSN / HMAC / 映射 / 水位一键体检。

旁路只读；永不打印真实密钥或 DSN 明文；进程内可测。
"""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET
from zzgate.core.config import Settings, load_settings
from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.mapping_wizard import run_mapping_wizard
from zzgate.services.sync_watermark_health import (
    SyncWatermarkHealth,
    build_sync_watermark_health,
)

__all__ = [
    "ConnectivityCheck",
    "ConnectivityDiagReport",
    "run_connectivity_diag",
    "report_to_json",
    "report_to_markdown",
    "report_to_text",
]

_ROOT = Path(__file__).resolve().parents[3]
# 与 mock probe 对齐的映射（example.yaml 故意有缺口，供向导负例）
_DEFAULT_MAPPING = _ROOT / "config" / "mapping.gjp.aligned.example.yaml"
_DEFAULT_PROBE = _ROOT / "examples" / "gjp_mock_schema.json"


@dataclass
class ConnectivityCheck:
    name: str  # dsn | hmac | mapping | watermark
    status: str  # ok | degraded | fail
    detail: str = ""
    extras: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "status": self.status,
            "detail": self.detail,
            "extras": dict(self.extras),
        }


@dataclass
class ConnectivityDiagReport:
    overall: str  # ok | degraded | fail
    tenant_id: str
    checks: list[ConnectivityCheck]
    generated_at: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "connectivity_diag",
            "overall": self.overall,
            "tenant_id": self.tenant_id,
            "checks": [c.as_dict() for c in self.checks],
            "generated_at": self.generated_at,
            "notes": list(self.notes),
            "ok_count": sum(1 for c in self.checks if c.status == "ok"),
            "degraded_count": sum(1 for c in self.checks if c.status == "degraded"),
            "fail_count": sum(1 for c in self.checks if c.status == "fail"),
        }


def _overall(statuses: list[str]) -> str:
    if any(s == "fail" for s in statuses):
        return "fail"
    if any(s == "degraded" for s in statuses):
        return "degraded"
    return "ok"


def _check_dsn(
    *,
    environ: dict[str, str],
    settings: Settings,
) -> ConnectivityCheck:
    """只看 DSN 是否配置 + mock 路径是否可用；绝不回显连接串。"""
    raw = (environ.get("ZZ_GJP_DSN") or "").strip()
    has_dsn = bool(raw)
    fixture = Path(settings.tenant.mock_fixture)
    if not fixture.is_file():
        fixture = _ROOT / settings.tenant.mock_fixture
    mock_ok = fixture.is_file()
    extras = {
        "dsn_configured": has_dsn,
        "dsn_value_redacted": True,
        "mock_fixture_present": mock_ok,
        "mock_mode": not has_dsn,
        "adapter_type": settings.tenant.adapter_type,
    }
    if has_dsn:
        # 不连真实库；仅确认环境变量存在（现场再 live 探测）
        return ConnectivityCheck(
            name="dsn",
            status="ok",
            detail="ZZ_GJP_DSN set (value redacted; live connect not attempted)",
            extras=extras,
        )
    if mock_ok:
        return ConnectivityCheck(
            name="dsn",
            status="degraded",
            detail="ZZ_GJP_DSN not set; mock fixture available for offline demo",
            extras=extras,
        )
    return ConnectivityCheck(
        name="dsn",
        status="fail",
        detail="ZZ_GJP_DSN not set and mock fixture missing",
        extras=extras,
    )


def _check_hmac(
    *,
    api_key: str = DEMO_API_KEY,
    api_secret: str = DEMO_API_SECRET,
) -> ConnectivityCheck:
    """本地签名往返：生成 → 校验；不落盘密钥。

    懒加载 ``zzgate.api.auth``，避免 services↔api 循环导入。
    """
    from zzgate.api.auth import build_canonical, sign_canonical, verify_signature

    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    path = "/api/v1/health"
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
    # 篡改应失败
    bad = verify_signature(
        secret=api_secret, canonical=canonical, signature="0" * max(len(sig), 8)
    )
    extras = {
        "api_key_present": bool(api_key),
        "api_key_is_demo_placeholder": api_key == DEMO_API_KEY
        or api_key.endswith("_not_real"),
        "sign_roundtrip_ok": ok,
        "tamper_rejected": not bad,
        "secret_redacted": True,
    }
    if ok and not bad:
        return ConnectivityCheck(
            name="hmac",
            status="ok",
            detail="HMAC-SHA256 sign/verify roundtrip ok (placeholder secret)",
            extras=extras,
        )
    return ConnectivityCheck(
        name="hmac",
        status="fail",
        detail="HMAC sign/verify failed",
        extras=extras,
    )


def _check_mapping(
    *,
    mapping_path: Path | str | None = None,
    probe_path: Path | str | None = None,
) -> ConnectivityCheck:
    mapping = Path(mapping_path) if mapping_path else _DEFAULT_MAPPING
    probe = Path(probe_path) if probe_path else _DEFAULT_PROBE
    if not mapping.is_file():
        return ConnectivityCheck(
            name="mapping",
            status="fail",
            detail=f"mapping file missing: {mapping}",
            extras={"mapping_path": str(mapping)},
        )
    if not probe.is_file():
        return ConnectivityCheck(
            name="mapping",
            status="degraded",
            detail=f"probe schema missing: {probe}; skip field check",
            extras={"mapping_path": str(mapping), "probe_path": str(probe)},
        )
    report = run_mapping_wizard(probe_path=probe, mapping_path=mapping)
    extras = {
        "mapping_path": str(mapping),
        "probe_path": str(probe),
        "ok": report.ok,
        "entity_count": report.entity_count,
        "checked_fields": report.checked_fields,
        "error_count": sum(1 for i in report.issues if i.level == "error"),
        "warning_count": sum(1 for i in report.issues if i.level == "warning"),
    }
    if report.ok:
        return ConnectivityCheck(
            name="mapping",
            status="ok",
            detail="mapping validates against probe schema",
            extras=extras,
        )
    return ConnectivityCheck(
        name="mapping",
        status="fail",
        detail="mapping validation failed against probe",
        extras=extras,
    )


def _check_watermark(
    *,
    tenant_id: str,
    sync_log: MemorySyncLogStore | None = None,
    dead_letters: MemoryDeadLetterStore | None = None,
    lag_seconds: float | None = None,
    gap_count: int | None = None,
) -> tuple[ConnectivityCheck, SyncWatermarkHealth | None]:
    log = sync_log or MemorySyncLogStore()
    dl = dead_letters or MemoryDeadLetterStore()
    health = build_sync_watermark_health(
        tenant_id=tenant_id,
        sync_log=log,
        dead_letters=dl,
        lag_seconds=lag_seconds,
        gap_count=gap_count if gap_count is not None else 0,
    )
    extras = {
        "score": health.score,
        "light": health.light,
        "lag_seconds": health.lag_seconds,
        "gap_count": health.gap_count,
        "dead_letter_open": health.dead_letter_open,
    }
    if health.light == "green":
        status = "ok"
        detail = f"watermark health green score={health.score}"
    elif health.light == "yellow":
        status = "degraded"
        detail = f"watermark health yellow score={health.score}"
    else:
        status = "fail" if health.score == 0 else "degraded"
        detail = f"watermark health {health.light} score={health.score}"
    return (
        ConnectivityCheck(name="watermark", status=status, detail=detail, extras=extras),
        health,
    )


def run_connectivity_diag(
    *,
    tenant_id: str | None = None,
    settings: Settings | None = None,
    environ: dict[str, str] | None = None,
    mapping_path: str | Path | None = None,
    probe_path: str | Path | None = None,
    sync_log: MemorySyncLogStore | None = None,
    dead_letters: MemoryDeadLetterStore | None = None,
    lag_seconds: float | None = None,
    gap_count: int | None = None,
    api_key: str | None = None,
    api_secret: str | None = None,
) -> ConnectivityDiagReport:
    env = environ if environ is not None else dict(os.environ)
    cfg = settings or load_settings()
    tid = tenant_id or cfg.tenant.tenant_id
    # 未显式指定时用与 mock probe 对齐的映射；settings 里 example.yaml 常有故意缺口
    if mapping_path:
        mapping = mapping_path
    elif probe_path is None:
        mapping = _DEFAULT_MAPPING
    else:
        mapping = cfg.mapping_path or cfg.tenant.mapping_path or _DEFAULT_MAPPING

    checks: list[ConnectivityCheck] = []
    notes: list[str] = [
        "readonly bypass only — no write to source ERP",
        "secrets and DSN values never printed",
    ]

    checks.append(_check_dsn(environ=env, settings=cfg))
    checks.append(
        _check_hmac(
            api_key=api_key or DEMO_API_KEY,
            api_secret=api_secret or DEMO_API_SECRET,
        )
    )
    checks.append(_check_mapping(mapping_path=mapping, probe_path=probe_path))
    wm_check, _ = _check_watermark(
        tenant_id=tid,
        sync_log=sync_log,
        dead_letters=dead_letters,
        lag_seconds=lag_seconds,
        gap_count=gap_count,
    )
    checks.append(wm_check)

    from datetime import datetime, timezone

    return ConnectivityDiagReport(
        overall=_overall([c.status for c in checks]),
        tenant_id=tid,
        checks=checks,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        notes=notes,
    )


def report_to_json(report: ConnectivityDiagReport, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_markdown(report: ConnectivityDiagReport) -> str:
    lines = [
        f"# 客户侧连通性诊断 · {report.overall.upper()}",
        "",
        f"- 租户：`{report.tenant_id}`",
        f"- 生成：{report.generated_at}",
        "",
        "| 检查项 | 状态 | 说明 |",
        "|--------|------|------|",
    ]
    for c in report.checks:
        lines.append(f"| {c.name} | {c.status} | {c.detail} |")
    lines.append("")
    for n in report.notes:
        lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)


def report_to_text(report: ConnectivityDiagReport) -> str:
    lines = [
        f"connectivity_diag overall={report.overall} tenant={report.tenant_id}",
    ]
    for c in report.checks:
        lines.append(f"  [{c.status}] {c.name}: {c.detail}")
    return "\n".join(lines) + "\n"
