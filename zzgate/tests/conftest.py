from __future__ import annotations

import os
from pathlib import Path

import pytest

ZZGATE_ROOT = Path(__file__).resolve().parents[1]
SQL_DIR = ZZGATE_ROOT / "db" / "sql"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "postgres: requires live PostgreSQL via ZZ_DB_URL",
    )


@pytest.fixture(autouse=True)
def _reset_credential_revocations() -> None:
    """包 F：避免吊销态泄漏到其它用例。"""
    from zzgate.core.credential_revoke import reset_revocation_store

    reset_revocation_store()
    yield
    reset_revocation_store()


@pytest.fixture(autouse=True)
def _reset_tenant_provision() -> None:
    """包 G：避免一键开通租户泄漏到其它用例。"""
    from zzgate.api.v1.sync_ops import reset_demo_udm_store
    from zzgate.services.tenant_provision import reset_provision_store

    reset_provision_store()
    reset_demo_udm_store()
    yield
    reset_provision_store()
    reset_demo_udm_store()


@pytest.fixture(autouse=True)
def _reset_package_h_runtime() -> None:
    """包 H：熔断器 / 指标注册表隔离。"""
    from zzgate.adapters.circuit_breaker import reset_circuit_breakers
    from zzgate.services.metrics import reset_metrics_registry

    reset_circuit_breakers()
    reset_metrics_registry()
    yield
    reset_circuit_breakers()
    reset_metrics_registry()


@pytest.fixture(autouse=True)
def _reset_package_k_runtime() -> None:
    """包 K：密钥轮换 / 限流计数隔离。"""
    from zzgate.api.rate_limit import reset_rate_limiter
    from zzgate.core.key_rotation import reset_rotation_store

    reset_rotation_store()
    reset_rate_limiter()
    yield
    reset_rotation_store()
    reset_rate_limiter()


@pytest.fixture(scope="session")
def sql_dir() -> Path:
    return SQL_DIR


@pytest.fixture(scope="session")
def db_url() -> str | None:
    url = os.environ.get("ZZ_DB_URL", "").strip()
    return url or None


@pytest.fixture(scope="session")
def pg_engine(db_url: str | None):
    if not db_url:
        pytest.skip("ZZ_DB_URL not set; skipping postgres tests")
    try:
        from sqlalchemy import create_engine, text
    except ImportError as exc:
        pytest.skip(f"SQLAlchemy missing: {exc}")

    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 — surface skip reason
        pytest.skip(f"Postgres unreachable: {exc}")
    yield engine
    engine.dispose()
