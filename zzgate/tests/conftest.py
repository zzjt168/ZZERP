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
