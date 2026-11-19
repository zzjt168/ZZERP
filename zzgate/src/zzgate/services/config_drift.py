"""配置漂移检测（必做包 R）：本地档案 vs 运行时。

对比已提交/本地 YAML 档案与 ``load_settings`` 运行时快照的非密钥字段。
永不回显 master_key / DSN / 密码。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zzgate.core.config import Settings, load_settings, load_yaml_file

__all__ = [
    "DriftItem",
    "ConfigDriftReport",
    "settings_fingerprint",
    "detect_config_drift",
    "report_to_json",
    "report_to_markdown",
]

_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARCHIVE = _ROOT / "config" / "settings.example.yaml"

# 参与对比的非密钥路径（点分）
COMPARE_KEYS: tuple[str, ...] = (
    "env",
    "mapping_path",
    "crypto_backend",
    "sync.enabled",
    "sync.timezone",
    "sync.schedule_cron",
    "sync.per_tenant_concurrency",
    "sync.global_concurrency",
    "sync.batch_size",
    "sync.timeout_seconds",
    "sync.window_start_hour",
    "sync.window_end_hour",
    "sync.overlap_minutes",
    "sync.doc_types",
    "tenant.tenant_id",
    "tenant.tenant_code",
    "tenant.timezone",
    "tenant.adapter_type",
    "tenant.mock_fixture",
    "tenant.mapping_path",
    "biz_daily.enabled",
    "biz_daily.timezone",
    "biz_daily.schedule_cron",
    "stock_low.default_safety_qty",
    "circuit_breaker.enabled",
    "circuit_breaker.failure_threshold",
    "circuit_breaker.recovery_timeout_seconds",
    "retention.audit_days",
    "retention.dead_letter_days",
    "retention.dry_run",
    # 仅标记是否配置，不比明文
    "has_master_key",
    "db_url_configured",
)


@dataclass
class DriftItem:
    key: str
    archive: Any
    runtime: Any
    status: str  # match | drift | archive_only | runtime_only

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "archive": self.archive,
            "runtime": self.runtime,
            "status": self.status,
        }


@dataclass
class ConfigDriftReport:
    identical: bool
    archive_path: str
    drift_count: int
    match_count: int
    items: list[DriftItem]
    generated_at: str = ""
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "config_drift",
            "identical": self.identical,
            "archive_path": self.archive_path,
            "drift_count": self.drift_count,
            "match_count": self.match_count,
            "items": [i.as_dict() for i in self.items],
            "generated_at": self.generated_at,
            "notes": list(self.notes),
            "secrets_redacted": True,
        }


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_nested(data: dict[str, Any], dotted: str) -> Any:
    cur: Any = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def settings_fingerprint(settings: Settings) -> dict[str, Any]:
    """运行时非密钥指纹。"""
    return {
        "env": settings.env,
        "mapping_path": settings.mapping_path,
        "crypto_backend": settings.crypto_backend.value
        if hasattr(settings.crypto_backend, "value")
        else str(settings.crypto_backend),
        "sync": {
            "enabled": settings.sync.enabled,
            "timezone": settings.sync.timezone,
            "schedule_cron": settings.sync.schedule_cron,
            "per_tenant_concurrency": settings.sync.per_tenant_concurrency,
            "global_concurrency": settings.sync.global_concurrency,
            "batch_size": settings.sync.batch_size,
            "timeout_seconds": settings.sync.timeout_seconds,
            "window_start_hour": settings.sync.window_start_hour,
            "window_end_hour": settings.sync.window_end_hour,
            "overlap_minutes": settings.sync.overlap_minutes,
            "doc_types": list(settings.sync.doc_types),
        },
        "tenant": {
            "tenant_id": settings.tenant.tenant_id,
            "tenant_code": settings.tenant.tenant_code,
            "timezone": settings.tenant.timezone,
            "adapter_type": settings.tenant.adapter_type,
            "mock_fixture": settings.tenant.mock_fixture,
            "mapping_path": settings.tenant.mapping_path,
        },
        "biz_daily": {
            "enabled": settings.biz_daily.enabled,
            "timezone": settings.biz_daily.timezone,
            "schedule_cron": settings.biz_daily.schedule_cron,
        },
        "stock_low": {
            "default_safety_qty": settings.stock_low.default_safety_qty,
        },
        "circuit_breaker": {
            "enabled": settings.circuit_breaker.enabled,
            "failure_threshold": settings.circuit_breaker.failure_threshold,
            "recovery_timeout_seconds": settings.circuit_breaker.recovery_timeout_seconds,
        },
        "retention": {
            "audit_days": settings.retention.audit_days,
            "dead_letter_days": settings.retention.dead_letter_days,
            "dry_run": settings.retention.dry_run,
        },
        "has_master_key": bool(settings.master_key),
        "db_url_configured": bool(settings.db_url),
    }


def _archive_fingerprint(raw: dict[str, Any]) -> dict[str, Any]:
    """从 YAML 字典抽出可对比字段（不含密钥明文）。"""
    sync = raw.get("sync") or {}
    tenant = raw.get("tenant") or {}
    biz = raw.get("biz_daily") or {}
    stock = raw.get("stock_low") or {}
    cb = raw.get("circuit_breaker") or {}
    ret = raw.get("retention") or {}
    sec = raw.get("security") or {}
    db = raw.get("database") or {}
    doc_types = sync.get("doc_types")
    if isinstance(doc_types, str):
        doc_types = [x.strip() for x in doc_types.split(",") if x.strip()]
    mapping = str(
        raw.get("mapping_path")
        or tenant.get("mapping_path")
        or "config/mapping.gjp.example.yaml"
    )
    return {
        "env": str(raw.get("env") or "dev"),
        "mapping_path": mapping,
        "crypto_backend": str(sec.get("crypto_backend") or "fernet"),
        "sync": {
            "enabled": bool(sync.get("enabled", True))
            if not isinstance(sync.get("enabled"), str)
            else sync.get("enabled", "true").strip().lower() in {"1", "true", "yes", "on"},
            "timezone": str(sync.get("timezone") or "Asia/Shanghai"),
            "schedule_cron": str(sync.get("schedule_cron") or "30 17 * * *"),
            "per_tenant_concurrency": int(sync.get("per_tenant_concurrency", 1)),
            "global_concurrency": int(sync.get("global_concurrency", 3)),
            "batch_size": int(sync.get("batch_size", 5000)),
            "timeout_seconds": int(sync.get("timeout_seconds", 120)),
            "window_start_hour": int(sync.get("window_start_hour", 0)),
            "window_end_hour": int(sync.get("window_end_hour", 24)),
            "overlap_minutes": int(sync.get("overlap_minutes", 5)),
            "doc_types": list(doc_types)
            if doc_types
            else ["sale_out", "sale_return", "purchase_in", "purchase_return"],
        },
        "tenant": {
            "tenant_id": str(
                tenant.get("tenant_id") or "00000000-0000-4000-8000-000000000001"
            ),
            "tenant_code": str(tenant.get("tenant_code") or "demo"),
            "timezone": str(tenant.get("timezone") or sync.get("timezone") or "Asia/Shanghai"),
            "adapter_type": str(tenant.get("adapter_type") or "gjp"),
            "mock_fixture": str(tenant.get("mock_fixture") or "examples/gjp_mock_rows.json"),
            "mapping_path": str(tenant.get("mapping_path") or mapping),
        },
        "biz_daily": {
            "enabled": bool(biz.get("enabled", True))
            if not isinstance(biz.get("enabled"), str)
            else biz.get("enabled", "true").strip().lower() in {"1", "true", "yes", "on"},
            "timezone": str(biz.get("timezone") or "Asia/Shanghai"),
            "schedule_cron": str(biz.get("schedule_cron") or "0 8 * * *"),
        },
        "stock_low": {
            "default_safety_qty": float(stock.get("default_safety_qty", 50.0)),
        },
        "circuit_breaker": {
            "enabled": bool(cb.get("enabled", True))
            if not isinstance(cb.get("enabled"), str)
            else cb.get("enabled", "true").strip().lower() in {"1", "true", "yes", "on"},
            "failure_threshold": int(cb.get("failure_threshold", 5)),
            "recovery_timeout_seconds": float(cb.get("recovery_timeout_seconds", 60.0)),
        },
        "retention": {
            "audit_days": int(ret.get("audit_days", 180)),
            "dead_letter_days": int(ret.get("dead_letter_days", 90)),
            "dry_run": bool(ret.get("dry_run", True))
            if not isinstance(ret.get("dry_run"), str)
            else ret.get("dry_run", "true").strip().lower() in {"1", "true", "yes", "on"},
        },
        # 档案侧通常无主密钥；db url 仅标记是否写了占位
        "has_master_key": False,
        "db_url_configured": bool(str(db.get("url") or "").strip()),
    }


def _norm(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, list):
        return list(value)
    if isinstance(value, tuple):
        return list(value)
    return value


def detect_config_drift(
    *,
    archive_path: Path | str | None = None,
    settings: Settings | None = None,
    yaml_path: Path | str | None = None,
    environ: dict[str, str] | None = None,
    keys: tuple[str, ...] | None = None,
) -> ConfigDriftReport:
    """档案 YAML vs 运行时 Settings。"""
    archive = Path(archive_path) if archive_path else DEFAULT_ARCHIVE
    raw = load_yaml_file(archive)
    left = _archive_fingerprint(raw)
    rt = settings or load_settings(yaml_path=yaml_path, environ=environ)
    right = settings_fingerprint(rt)

    items: list[DriftItem] = []
    for key in keys or COMPARE_KEYS:
        a = _norm(_get_nested(left, key) if "." in key else left.get(key))
        b = _norm(_get_nested(right, key) if "." in key else right.get(key))
        # has_master_key / db_url_configured：档案常为 False/True 占位，仅当显式漂移键时报告
        if key in {"has_master_key", "db_url_configured"}:
            # 这两项信息性：档案无密钥属正常；runtime 有/无都记 match（不造噪音）
            # 但仍列入报告便于运维看见状态差
            status = "match" if a == b else "drift"
            # 对 has_master_key：archive False + runtime False = match；runtime True 标为 drift 提示
            items.append(DriftItem(key=key, archive=a, runtime=b, status=status))
            continue
        if a == b:
            items.append(DriftItem(key=key, archive=a, runtime=b, status="match"))
        else:
            items.append(DriftItem(key=key, archive=a, runtime=b, status="drift"))

    drift_items = [i for i in items if i.status == "drift"]
    # 业务字段漂移：忽略纯密钥存在性噪音时仍可有 identical 语义
    business_drift = [
        i
        for i in drift_items
        if i.key not in {"has_master_key", "db_url_configured"}
    ]
    return ConfigDriftReport(
        identical=len(business_drift) == 0,
        archive_path=str(archive),
        drift_count=len(business_drift),
        match_count=sum(1 for i in items if i.status == "match"),
        items=items,
        generated_at=_utc_now(),
        notes=[
            "仅对比非密钥字段；master_key / DSN / 密码永不回显",
            "档案默认 config/settings.example.yaml",
            "旁路只读",
        ],
    )


def report_to_json(report: ConfigDriftReport) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2)


def report_to_markdown(report: ConfigDriftReport) -> str:
    lines = [
        "# ZZGate 配置漂移检测",
        "",
        f"- identical: **{report.identical}**",
        f"- archive: `{report.archive_path}`",
        f"- drift/match: **{report.drift_count}** / **{report.match_count}**",
        f"- generated_at: {report.generated_at}",
        "",
    ]
    drifts = [i for i in report.items if i.status == "drift"]
    if not drifts:
        lines.append("_无业务字段漂移。_")
        lines.append("")
    else:
        lines.append("| key | archive | runtime |")
        lines.append("|-----|---------|---------|")
        for i in drifts:
            lines.append(f"| `{i.key}` | `{i.archive}` | `{i.runtime}` |")
        lines.append("")
    for n in report.notes:
        lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)
