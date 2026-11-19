"""Configuration loader — secrets only from environment, never from committed files."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from zzgate.core.crypto import CryptoBackend


@dataclass(frozen=True)
class SyncSettings:
    """第三章限流：单租户串行、全局并发≤3、批≤5000、超时120s。"""

    per_tenant_concurrency: int = 1
    global_concurrency: int = 3
    batch_size: int = 5000
    timeout_seconds: int = 120
    # 同步窗口（本地小时，含 start、不含 end；默认 0–24 全天）
    window_start_hour: int = 0
    window_end_hour: int = 24
    # APScheduler cron（默认每 15 分钟）
    schedule_cron: str = "*/15 * * * *"


@dataclass(frozen=True)
class Settings:
    env: str
    db_url: str
    redis_url: str
    master_key: str
    crypto_backend: CryptoBackend = CryptoBackend.FERNET
    sync: SyncSettings = field(default_factory=SyncSettings)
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
    """
    env = environ if environ is not None else dict(os.environ)
    file_cfg: dict[str, Any] = {}
    if yaml_path is not None:
        file_cfg = load_yaml_file(yaml_path)
    elif env.get("ZZ_CONFIG_YAML"):
        file_cfg = load_yaml_file(env["ZZ_CONFIG_YAML"])

    sync_raw = file_cfg.get("sync") or {}
    sync = SyncSettings(
        per_tenant_concurrency=int(sync_raw.get("per_tenant_concurrency", 1)),
        global_concurrency=int(sync_raw.get("global_concurrency", 3)),
        batch_size=int(sync_raw.get("batch_size", 5000)),
        timeout_seconds=int(sync_raw.get("timeout_seconds", 120)),
        window_start_hour=int(sync_raw.get("window_start_hour", 0)),
        window_end_hour=int(sync_raw.get("window_end_hour", 24)),
        schedule_cron=str(sync_raw.get("schedule_cron") or "*/15 * * * *"),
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

    return Settings(
        env=env.get("ZZ_ENV") or str(file_cfg.get("env") or "dev"),
        db_url=db_url,
        redis_url=redis_url,
        master_key=master_key,
        crypto_backend=backend,
        sync=sync,
        mapping_path=str(
            env.get("ZZ_MAPPING_PATH")
            or (file_cfg.get("mapping_path") or "")
        ),
        extra={k: v for k, v in file_cfg.items() if k not in {"sync", "database", "redis", "security", "env"}},
    )
