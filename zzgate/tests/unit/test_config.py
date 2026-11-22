"""Config loading — master key only from env."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from zzgate.core.config import load_settings
from zzgate.core.crypto import CryptoBackend

ROOT = Path(__file__).resolve().parents[2]


def test_load_from_env_only() -> None:
    s = load_settings(
        environ={
            "ZZ_ENV": "test",
            "ZZ_DB_URL": "postgresql+psycopg://u:p@127.0.0.1:5432/zzgate",
            "ZZ_MASTER_KEY": "env-only-key",
            "ZZ_CRYPTO_BACKEND": "aesgcm",
        }
    )
    assert s.env == "test"
    assert s.master_key == "env-only-key"
    assert s.crypto_backend is CryptoBackend.AESGCM
    assert s.db_url.endswith("/zzgate")


def test_yaml_placeholder_ok() -> None:
    path = ROOT / "config" / "settings.example.yaml"
    s = load_settings(yaml_path=path, environ={"ZZ_ENV": "dev"})
    assert s.has_master_key is False
    assert "CHANGE_ME" in s.db_url
    assert s.sync.batch_size == 5000
    assert s.biz_daily.schedule_cron == "0 8 * * *"
    assert s.biz_daily.timezone == "Asia/Shanghai"
    assert s.stock_low.default_safety_qty == 50.0
    assert s.circuit_breaker.failure_threshold == 5
    assert s.circuit_breaker.recovery_timeout_seconds == 60.0
    assert s.retention.audit_days == 180
    assert s.retention.detail_days == 180
    assert s.retention.dead_letter_days == 90
    assert s.retention.dry_run is True


def test_reject_master_key_in_yaml(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        yaml.safe_dump({"security": {"master_key": "leaked-in-file"}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="ZZ_MASTER_KEY"):
        load_settings(yaml_path=bad, environ={})
