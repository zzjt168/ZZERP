"""Health API — ok / degraded paths + unified envelope."""

from __future__ import annotations

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.core.config import Settings, SyncSettings
from zzgate.services import health as health_svc
from zzgate.services.health import CheckResult


def _settings(*, db_url: str = "", master_key: str = "") -> Settings:
    return Settings(
        env="test",
        db_url=db_url,
        redis_url="redis://127.0.0.1:6379/0",
        master_key=master_key,
        sync=SyncSettings(),
    )


def test_build_health_ok_path(monkeypatch) -> None:
    monkeypatch.setenv("ZZ_VERSION", "test-sha")
    secret = "super-secret-master-key-value"
    settings = _settings(
        db_url="postgresql+psycopg://u:p@127.0.0.1:5432/zzgate",
        master_key=secret,
    )

    def fake_db(_url: str) -> CheckResult:
        return CheckResult(status="ok", detail="reachable")

    data = health_svc.build_health(
        settings=settings,
        environ={"ZZ_VERSION": "test-sha"},
        database_checker=fake_db,
    )
    assert data.status == "ok"
    assert data.version == "test-sha"
    assert data.checks["database"]["status"] == "ok"
    assert data.checks["config"]["status"] == "ok"
    assert data.checks["config"]["master_key_configured"] is True
    assert "master_key" not in data.checks["config"]
    assert secret not in str(data.model_dump())


def test_build_health_degraded_path() -> None:
    settings = _settings(db_url="", master_key="")

    def fake_db(_url: str) -> CheckResult:
        return CheckResult(status="degraded", detail="ZZ_DB_URL not set")

    data = health_svc.build_health(settings=settings, database_checker=fake_db)
    assert data.status == "degraded"
    assert data.checks["database"]["status"] == "degraded"
    assert data.checks["config"]["status"] == "degraded"
    assert data.checks["config"]["master_key_configured"] is False


def test_check_database_no_url() -> None:
    result = health_svc.check_database("")
    assert result.status == "degraded"
    assert "ZZ_DB_URL" in result.detail


def test_health_endpoint_ok(monkeypatch) -> None:
    monkeypatch.setenv("ZZ_MASTER_KEY", "unit-test-key-not-real")
    monkeypatch.setenv("ZZ_DB_URL", "postgresql+psycopg://u:p@127.0.0.1:5432/zzgate")
    monkeypatch.setenv("ZZ_VERSION", "0.1.0-test")

    def fake_db(_url: str) -> CheckResult:
        return CheckResult(status="ok", detail="reachable")

    monkeypatch.setattr(health_svc, "check_database", fake_db)

    client = TestClient(create_app())
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "req-ok-1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"] == "req-ok-1"
    assert resp.headers.get("X-Request-ID") == "req-ok-1"
    assert body["data"]["status"] == "ok"
    assert body["data"]["version"] == "0.1.0-test"
    assert body["data"]["checks"]["config"]["master_key_configured"] is True
    assert "unit-test-key" not in resp.text


def test_health_endpoint_degraded(monkeypatch) -> None:
    # Clear secrets / db so config + database checks degrade without crashing
    monkeypatch.delenv("ZZ_MASTER_KEY", raising=False)
    monkeypatch.delenv("ZZ_DB_URL", raising=False)
    monkeypatch.delenv("ZZ_CONFIG_YAML", raising=False)

    client = TestClient(create_app())
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["request_id"]
    assert body["data"]["status"] == "degraded"
    assert body["data"]["checks"]["database"]["status"] == "degraded"
    assert body["data"]["checks"]["config"]["master_key_configured"] is False
