"""Health probes — never crash the process; never return secret values."""

from __future__ import annotations

import os
from typing import Any, Callable

from pydantic import BaseModel, Field

from zzgate import __version__
from zzgate.core.config import Settings, load_settings


class CheckResult(BaseModel):
    status: str  # ok | degraded
    detail: str = ""
    extras: dict[str, Any] = Field(default_factory=dict)

    def to_public(self) -> dict[str, Any]:
        out: dict[str, Any] = {"status": self.status}
        if self.detail:
            out["detail"] = self.detail
        out.update(self.extras)
        return out


class HealthData(BaseModel):
    status: str  # ok | degraded
    version: str
    checks: dict[str, dict[str, Any]]


def resolve_version(*, environ: dict[str, str] | None = None) -> str:
    """Package version, overridable via ZZ_VERSION (e.g. git short sha)."""
    env = environ if environ is not None else dict(os.environ)
    override = (env.get("ZZ_VERSION") or "").strip()
    return override or __version__


def check_database(db_url: str) -> CheckResult:
    """Ping Postgres when URL present; missing/unreachable → degraded (no raise)."""
    url = (db_url or "").strip()
    if not url:
        return CheckResult(status="degraded", detail="ZZ_DB_URL not set")
    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        return CheckResult(status="degraded", detail="SQLAlchemy not installed")

    engine = None
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return CheckResult(status="ok", detail="reachable")
    except Exception:  # noqa: BLE001 — health must not leak connection errors/secrets
        return CheckResult(status="degraded", detail="unreachable")
    finally:
        if engine is not None:
            engine.dispose()


def check_config(settings: Settings) -> CheckResult:
    """Report whether master key is configured — never the key value."""
    configured = bool(settings.has_master_key)
    return CheckResult(
        status="ok" if configured else "degraded",
        detail="master_key configured" if configured else "ZZ_MASTER_KEY not set",
        extras={"master_key_configured": configured},
    )


def build_health(
    *,
    settings: Settings | None = None,
    environ: dict[str, str] | None = None,
    database_checker: Callable[[str], CheckResult] | None = None,
) -> HealthData:
    """Assemble health payload. Inject ``database_checker`` in unit tests."""
    env = environ if environ is not None else dict(os.environ)
    cfg = settings if settings is not None else load_settings(environ=env)
    db_fn = database_checker or check_database

    db_check = db_fn(cfg.db_url)
    cfg_check = check_config(cfg)
    checks = {
        "database": db_check.to_public(),
        "config": cfg_check.to_public(),
    }
    overall = (
        "ok"
        if db_check.status == "ok" and cfg_check.status == "ok"
        else "degraded"
    )
    return HealthData(
        status=overall,
        version=resolve_version(environ=env),
        checks=checks,
    )
