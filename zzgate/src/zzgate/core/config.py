"""Configuration loader — secrets only from environment, never from committed files."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

from zzgate.core.crypto import CryptoBackend

# 郑总定案：每日北京时间 17:30 从管家婆只读补齐单据
DEFAULT_SYNC_CRON = "30 17 * * *"
DEFAULT_SYNC_TIMEZONE = "Asia/Shanghai"
CORE_DOC_TYPES = (
    "sale_out",
    "sale_return",
    "purchase_in",
    "purchase_return",
)
DEMO_TENANT_ID = "00000000-0000-4000-8000-000000000001"
_CRON_RE = re.compile(r"^(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)$")


def parse_cron_expression(cron: str) -> tuple[str, str, str, str, str]:
    """解析 5 段 cron：minute hour day month day_of_week。"""
    text = (cron or "").strip()
    m = _CRON_RE.match(text)
    if not m:
        raise ValueError(f"schedule_cron must have 5 fields, got {cron!r}")
    return m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)


def validate_timezone(name: str) -> str:
    """校验 IANA 时区名；默认 Asia/Shanghai。"""
    tz = (name or DEFAULT_SYNC_TIMEZONE).strip() or DEFAULT_SYNC_TIMEZONE
    try:
        ZoneInfo(tz)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"invalid timezone: {name!r}") from exc
    return tz


@dataclass(frozen=True)
class SyncSettings:
    """第三章限流 + 每日 17:30（Asia/Shanghai）调度配置。

    单租户串行、全局并发≤3、批≤5000、超时120s。
    无真实密码；DSN/密钥仅环境变量。
    """

    per_tenant_concurrency: int = 1
    global_concurrency: int = 3
    batch_size: int = 5000
    timeout_seconds: int = 120
    # 同步窗口（按时区本地小时，含 start、不含 end；默认 0–24 全天）
    window_start_hour: int = 0
    window_end_hour: int = 24
    # 启用开关：false 时调度 tick 直接跳过
    enabled: bool = True
    # IANA 时区（展示与 cron 解释）
    timezone: str = DEFAULT_SYNC_TIMEZONE
    # APScheduler cron（默认每天 17:30）
    schedule_cron: str = DEFAULT_SYNC_CRON
    # 核心单据类型（只读拉取）
    doc_types: tuple[str, ...] = CORE_DOC_TYPES
    # 增量水位重叠（分钟）
    overlap_minutes: int = 5


@dataclass(frozen=True)
class DemoTenantSettings:
    """单租户演示配置（无密码字段）。"""

    tenant_id: str = DEMO_TENANT_ID
    tenant_code: str = "demo"
    timezone: str = DEFAULT_SYNC_TIMEZONE
    adapter_type: str = "gjp"
    # mock 路径仅用于演示/单测；真实 DSN 走环境变量 ZZ_GJP_DSN
    mock_fixture: str = "examples/gjp_mock_rows.json"
    mapping_path: str = "config/mapping.gjp.example.yaml"


@dataclass(frozen=True)
class BizDailyConfig:
    """经营日报定时推送（可配置 cron；无密钥）。"""

    enabled: bool = True
    timezone: str = DEFAULT_SYNC_TIMEZONE
    schedule_cron: str = "0 8 * * *"


@dataclass(frozen=True)
class StockLowConfig:
    """库存安全线扫描默认值。"""

    default_safety_qty: float = 50.0


@dataclass(frozen=True)
class CircuitBreakerConfig:
    """管家婆适配器熔断（包 H）。"""

    failure_threshold: int = 5
    recovery_timeout_seconds: float = 60.0
    enabled: bool = True


@dataclass(frozen=True)
class RetentionConfig:
    """审计 / 明细 / 死信保留期（包 H；清理默认 dry-run）。

    七项确认：明细与 AI 相关留存 ≥180 天（``detail_days``）。
    """

    audit_days: int = 180
    detail_days: int = 180
    dead_letter_days: int = 90
    dry_run: bool = True


@dataclass(frozen=True)
class Settings:
    env: str
    db_url: str
    redis_url: str
    master_key: str
    crypto_backend: CryptoBackend = CryptoBackend.FERNET
    sync: SyncSettings = field(default_factory=SyncSettings)
    tenant: DemoTenantSettings = field(default_factory=DemoTenantSettings)
    biz_daily: BizDailyConfig = field(default_factory=BizDailyConfig)
    stock_low: StockLowConfig = field(default_factory=StockLowConfig)
    circuit_breaker: CircuitBreakerConfig = field(default_factory=CircuitBreakerConfig)
    retention: RetentionConfig = field(default_factory=RetentionConfig)
    mapping_path: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def has_master_key(self) -> bool:
        return bool(self.master_key)


def _parse_backend(raw: str | None) -> CryptoBackend:
    value = (raw or "fernet").strip().lower()
    try:
        return CryptoBackend(value)
    except ValueError as exc:
        raise ValueError(f"unsupported ZZ_CRYPTO_BACKEND={raw!r}; use fernet|aesgcm") from exc


def load_yaml_file(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"config file not found: {p}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"config root must be a mapping: {p}")
    return data


def load_settings(
    *,
    yaml_path: Path | str | None = None,
    environ: dict[str, str] | None = None,
) -> Settings:
    """Merge optional non-secret YAML with environment.

    Master key / DB password never read from YAML secret fields — only env:
    ZZ_MASTER_KEY, ZZ_DB_URL, ZZ_REDIS_URL, ZZ_CRYPTO_BACKEND, ZZ_ENV.
    管家婆 DSN 仅 ``ZZ_GJP_DSN``（禁止写入 YAML）。
    """
    env = environ if environ is not None else dict(os.environ)
    file_cfg: dict[str, Any] = {}
    if yaml_path is not None:
        file_cfg = load_yaml_file(yaml_path)
    elif env.get("ZZ_CONFIG_YAML"):
        file_cfg = load_yaml_file(env["ZZ_CONFIG_YAML"])

    sync_raw = file_cfg.get("sync") or {}
    cron = str(sync_raw.get("schedule_cron") or DEFAULT_SYNC_CRON)
    parse_cron_expression(cron)  # fail fast
    tz = validate_timezone(str(sync_raw.get("timezone") or DEFAULT_SYNC_TIMEZONE))
    doc_types_raw = sync_raw.get("doc_types") or list(CORE_DOC_TYPES)
    if isinstance(doc_types_raw, str):
        doc_types = tuple(x.strip() for x in doc_types_raw.split(",") if x.strip())
    else:
        doc_types = tuple(str(x) for x in doc_types_raw)
    if not doc_types:
        raise ValueError("sync.doc_types must not be empty")

    enabled_raw = sync_raw.get("enabled", True)
    if isinstance(enabled_raw, str):
        enabled = enabled_raw.strip().lower() in {"1", "true", "yes", "on"}
    else:
        enabled = bool(enabled_raw)

    sync = SyncSettings(
        per_tenant_concurrency=int(sync_raw.get("per_tenant_concurrency", 1)),
        global_concurrency=int(sync_raw.get("global_concurrency", 3)),
        batch_size=int(sync_raw.get("batch_size", 5000)),
        timeout_seconds=int(sync_raw.get("timeout_seconds", 120)),
        window_start_hour=int(sync_raw.get("window_start_hour", 0)),
        window_end_hour=int(sync_raw.get("window_end_hour", 24)),
        enabled=enabled,
        timezone=tz,
        schedule_cron=cron,
        doc_types=doc_types,
        overlap_minutes=int(sync_raw.get("overlap_minutes", 5)),
    )

    tenant_raw = file_cfg.get("tenant") or {}
    # mock_fixture：键存在且为空串表示禁用（prod 档案）；缺省才回落到演示 fixture
    if "mock_fixture" in tenant_raw:
        mock_fixture = str(tenant_raw.get("mock_fixture") or "")
    else:
        mock_fixture = "examples/gjp_mock_rows.json"
    tenant = DemoTenantSettings(
        tenant_id=str(tenant_raw.get("tenant_id") or DEMO_TENANT_ID),
        tenant_code=str(tenant_raw.get("tenant_code") or "demo"),
        timezone=validate_timezone(str(tenant_raw.get("timezone") or sync.timezone)),
        adapter_type=str(tenant_raw.get("adapter_type") or "gjp"),
        mock_fixture=mock_fixture,
        mapping_path=str(
            tenant_raw.get("mapping_path")
            or file_cfg.get("mapping_path")
            or "config/mapping.gjp.example.yaml"
        ),
    )
    # 拒绝 YAML 里出现密码/DSN 明文键
    banned_keys = {k.lower() for k in tenant_raw}
    for banned in ("password", "pwd", "dsn", "connection_string", "sa_password"):
        if banned in banned_keys:
            raise ValueError(
                f"tenant.{banned} must not appear in YAML; use env ZZ_GJP_DSN / secrets only"
            )

    db_url = env.get("ZZ_DB_URL") or ""
    # YAML may carry a placeholder url only when env empty — still must be placeholder
    if not db_url:
        db_block = file_cfg.get("database") or {}
        db_url = str(db_block.get("url") or "")

    redis_url = env.get("ZZ_REDIS_URL") or str(
        (file_cfg.get("redis") or {}).get("url") or "redis://127.0.0.1:6379/0"
    )

    master_key = (env.get("ZZ_MASTER_KEY") or "").strip()
    # Refuse loading master_key from YAML even if present
    if not master_key and (file_cfg.get("security") or {}).get("master_key"):
        raise ValueError(
            "master_key must not be set in YAML; use environment ZZ_MASTER_KEY only"
        )

    backend = _parse_backend(
        env.get("ZZ_CRYPTO_BACKEND")
        or str((file_cfg.get("security") or {}).get("crypto_backend") or "fernet")
    )

    mapping_path = str(
        env.get("ZZ_MAPPING_PATH")
        or (file_cfg.get("mapping_path") or tenant.mapping_path or "")
    )

    biz_raw = file_cfg.get("biz_daily") or {}
    biz_cron = str(biz_raw.get("schedule_cron") or "0 8 * * *")
    parse_cron_expression(biz_cron)
    biz_enabled_raw = biz_raw.get("enabled", True)
    if isinstance(biz_enabled_raw, str):
        biz_enabled = biz_enabled_raw.strip().lower() in {"1", "true", "yes", "on"}
    else:
        biz_enabled = bool(biz_enabled_raw)
    biz_daily = BizDailyConfig(
        enabled=biz_enabled,
        timezone=validate_timezone(
            str(biz_raw.get("timezone") or DEFAULT_SYNC_TIMEZONE)
        ),
        schedule_cron=biz_cron,
    )

    stock_raw = file_cfg.get("stock_low") or {}
    stock_low = StockLowConfig(
        default_safety_qty=float(stock_raw.get("default_safety_qty", 50.0)),
    )

    cb_raw = file_cfg.get("circuit_breaker") or {}
    cb_enabled_raw = cb_raw.get("enabled", True)
    if isinstance(cb_enabled_raw, str):
        cb_enabled = cb_enabled_raw.strip().lower() in {"1", "true", "yes", "on"}
    else:
        cb_enabled = bool(cb_enabled_raw)
    circuit_breaker = CircuitBreakerConfig(
        failure_threshold=int(cb_raw.get("failure_threshold", 5)),
        recovery_timeout_seconds=float(cb_raw.get("recovery_timeout_seconds", 60.0)),
        enabled=cb_enabled,
    )
    if circuit_breaker.failure_threshold < 1:
        raise ValueError("circuit_breaker.failure_threshold must be >= 1")
    if circuit_breaker.recovery_timeout_seconds < 0:
        raise ValueError("circuit_breaker.recovery_timeout_seconds must be >= 0")

    ret_raw = file_cfg.get("retention") or {}
    ret_dry_raw = ret_raw.get("dry_run", True)
    if isinstance(ret_dry_raw, str):
        ret_dry = ret_dry_raw.strip().lower() in {"1", "true", "yes", "on"}
    else:
        ret_dry = bool(ret_dry_raw)
    retention = RetentionConfig(
        audit_days=int(ret_raw.get("audit_days", 180)),
        detail_days=int(ret_raw.get("detail_days", 180)),
        dead_letter_days=int(ret_raw.get("dead_letter_days", 90)),
        dry_run=ret_dry,
    )
    if (
        retention.audit_days < 1
        or retention.detail_days < 1
        or retention.dead_letter_days < 1
    ):
        raise ValueError("retention.*_days must be >= 1")

    return Settings(
        env=env.get("ZZ_ENV") or str(file_cfg.get("env") or "dev"),
        db_url=db_url,
        redis_url=redis_url,
        master_key=master_key,
        crypto_backend=backend,
        sync=sync,
        tenant=tenant,
        biz_daily=biz_daily,
        stock_low=stock_low,
        circuit_breaker=circuit_breaker,
        retention=retention,
        mapping_path=mapping_path,
        extra={
            k: v
            for k, v in file_cfg.items()
            if k
            not in {
                "sync",
                "database",
                "redis",
                "security",
                "env",
                "tenant",
                "biz_daily",
                "stock_low",
                "circuit_breaker",
                "retention",
            }
        },
    )
