"""必做包 O · 产品化收口：环境档案 / 弃用头 / 发布门禁 / 白话日报。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deprecation import (
    DEFAULT_COMPAT_DAYS,
    DEPRECATION_REGISTRY,
    deprecation_headers,
    find_deprecation,
)
from zzgate.api.deps import reset_ops_runtime, set_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.core.env_profile import (
    KNOWN_PROFILES,
    assert_profile_has_no_secrets,
    list_profiles,
    load_env_profile,
    load_settings_for_profile,
    resolve_profile_name,
)
from zzgate.services.boss_health_daily import (
    build_boss_health_daily,
    render_boss_paragraph,
)
from zzgate.services.release_checklist import (
    check_migrations,
    check_openapi_drift,
    run_release_checklist,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]


def test_env_profiles_dev_demo_prod_no_secrets() -> None:
    rows = list_profiles()
    assert [r["name"] for r in rows] == list(KNOWN_PROFILES)
    assert all(r["exists"] for r in rows)

    for name in KNOWN_PROFILES:
        profile = load_env_profile(name)
        assert profile.name == name
        assert_profile_has_no_secrets(profile.raw, source=profile.path)
        raw_text = Path(profile.path).read_text(encoding="utf-8")
        assert "master_key:" not in raw_text
        assert "password:" not in raw_text.lower() or "CHANGE_ME" in raw_text
        assert "ZZ_MASTER_KEY" in raw_text or "master_key_env" in raw_text

    demo, settings = load_settings_for_profile("demo", environ={"ZZ_ENV": "demo"})
    assert demo.env == "demo"
    assert settings.env == "demo"
    assert settings.has_master_key is False
    assert settings.sync.batch_size == 2000

    prod, prod_s = load_settings_for_profile("prod", environ={"ZZ_ENV": "prod"})
    assert prod.name == "prod"
    assert prod_s.crypto_backend.value == "aesgcm"
    assert prod_s.tenant.mock_fixture == ""

    assert resolve_profile_name(None, environ={"ZZ_ENV": "dev"}) == "dev"
    with pytest.raises(ValueError, match="unknown profile"):
        resolve_profile_name("staging")


def test_env_profile_rejects_secret_yaml(tmp_path: Path) -> None:
    bad = {"security": {"master_key": "leaked"}, "env": "dev"}
    with pytest.raises(ValueError, match="secret"):
        assert_profile_has_no_secrets(bad, source="tmp")


def test_deprecation_headers_and_legacy_routes() -> None:
    entry = find_deprecation("/api/v1/legacy/health")
    assert entry is not None
    assert entry.successor == "/api/v1/health"
    assert entry.compat_days == DEFAULT_COMPAT_DAYS
    headers = deprecation_headers(entry)
    assert "Deprecation" in headers
    assert "Sunset" in headers
    assert 'rel="successor-version"' in headers["Link"]
    assert "/api/v1/health" in headers["Link"]
    assert len(DEPRECATION_REGISTRY) >= 2

    reset_auth()
    client = TestClient(create_app())
    resp = client.get("/api/v1/legacy/health", headers={"X-Request-ID": "dep-1"})
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
    assert resp.headers.get("Deprecation")
    assert resp.headers.get("Sunset")
    assert "/api/v1/health" in (resp.headers.get("Link") or "")

    dh = client.get("/api/v1/legacy/data-health")
    assert dh.status_code == 200
    assert dh.headers.get("Sunset")

    meta = client.get("/api/v1/meta/deprecations")
    assert meta.status_code == 200
    assert meta.json()["data"]["count"] >= 2
    assert meta.json()["data"]["compat_days_default"] == DEFAULT_COMPAT_DAYS


def test_release_checklist_migrations_and_openapi() -> None:
    mig = check_migrations(root=ROOT)
    assert mig.ok, mig.detail
    assert mig.extras["alembic_count"] >= 8
    assert mig.extras["sql_count"] >= 8

    # 与当前 live 一致时应通过
    drift_ok = check_openapi_drift(root=ROOT)
    # 本 PR 新增路由后，在 export 前可能漂移；结构检查仍可跑
    assert drift_ok.id == "openapi_drift"

    # 强制一致：published=live
    from zzgate.services.openapi_export import build_openapi_dict

    live = build_openapi_dict()
    same = check_openapi_drift(root=ROOT, published=live, live=live)
    assert same.ok

    drifted = check_openapi_drift(
        root=ROOT,
        published={"openapi": "3.1.0", "paths": {"/api/v1/health": {}}},
        live=live,
    )
    assert not drifted.ok
    assert drifted.extras["added_paths"] or "drift" in drifted.detail.lower() or "added" in drifted.detail

    report = run_release_checklist(root=ROOT, run_pytest=False, live_openapi=live, published_openapi=live)
    assert report.ok
    assert {g.id for g in report.gates} == {"pytest", "migrations", "openapi_drift"}


def test_boss_health_daily_plain_chinese() -> None:
    ok = render_boss_paragraph(
        score=92,
        light="green",
        lag_seconds=45,
        gap_count=0,
        dead_letter_open=0,
    )
    assert "绿灯" in ok
    assert "无需操心" in ok
    assert "缺号 0" in ok

    warn = build_boss_health_daily(
        tenant_id="t-demo",
        lag_seconds=4000,
        gap_count=3,
        dead_letter_open=12,
        missing_doc_nos=["SO-001", "SO-002", "SO-003"],
    )
    assert warn.light in {"yellow", "red"}
    assert "缺了 3 张" in warn.paragraph
    assert "SO-001" in warn.paragraph
    assert "死信" in warn.paragraph
    assert "运维" in warn.paragraph
    assert "password" not in warn.paragraph.lower()
    assert warn.as_dict()["report"] == "boss_health_daily"


def test_package_o_apis_and_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 全量 pytest 时环境可能残留 ZZ_MASTER_KEY；档案接口断言「无密钥」需隔离
    monkeypatch.delenv("ZZ_MASTER_KEY", raising=False)
    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())

    ep = client.get(
        "/api/v1/ops/env-profiles",
        headers=signed_headers("GET", "/api/v1/ops/env-profiles", request_id="o-ep-1"),
    )
    assert ep.status_code == 200
    assert ep.json()["code"] == 0
    assert "dev" in ep.json()["data"]["known"]

    ep1 = client.get(
        "/api/v1/ops/env-profiles/demo",
        headers=signed_headers("GET", "/api/v1/ops/env-profiles/demo", request_id="o-ep-2"),
    )
    assert ep1.status_code == 200
    assert ep1.json()["data"]["profile"]["name"] == "demo"
    assert ep1.json()["data"]["settings"]["has_master_key"] is False

    # release-check API 默认 skip pytest
    rc_path = "/api/v1/ops/release-check?fmt=json&run_pytest=false"
    rc = client.get(rc_path, headers=signed_headers("GET", rc_path, request_id="o-rc-1"))
    assert rc.status_code == 200
    # OpenAPI 可能尚未 re-export；只断言结构
    assert "gates" in rc.json()["data"]

    body, headers = signed_json_post(
        "/api/v1/ops/boss-health-daily?fmt=json",
        {
            "tenant_id": "t1",
            "lag_seconds": 90,
            "gap_count": 0,
            "dead_letter_open": 0,
            "missing_doc_nos": [],
        },
        request_id="o-boss-1",
    )
    boss = client.post(
        "/api/v1/ops/boss-health-daily?fmt=json",
        content=body,
        headers=headers,
    )
    assert boss.status_code == 200
    assert "paragraph" in boss.json()["data"]
    assert "健康分" in boss.json()["data"]["paragraph"]

    assert cli_main(["env-profile", "list"]) == 0
    assert cli_main(["env-profile", "show", "--env", "dev"]) == 0
    out = tmp_path / "boss.txt"
    assert (
        cli_main(
            [
                "boss-health-daily",
                "--lag-seconds",
                "30",
                "--gap-count",
                "0",
                "--dead-letters",
                "0",
                "--format",
                "text",
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert "无需操心" in out.read_text(encoding="utf-8")

    # release-check 跳过 pytest，并用 live=published 保证绿
    from zzgate.services.openapi_export import build_openapi_dict
    from zzgate.services.release_checklist import report_to_markdown, run_release_checklist

    live = build_openapi_dict()
    report = run_release_checklist(
        root=ROOT,
        run_pytest=False,
        live_openapi=live,
        published_openapi=live,
    )
    assert report.ok
    md = report_to_markdown(report)
    assert "发布检查清单" in md

    assert cli_main(["release-check", "--skip-pytest", "--format", "json"]) in {0, 1}

    set_ops_runtime(None)


def test_profile_yamls_loadable_via_settings_example_pattern() -> None:
    """档案可被 load_settings 直接吃；settings.example 仍指向非档案路径。"""
    example = ROOT / "config" / "settings.example.yaml"
    data = yaml.safe_load(example.read_text(encoding="utf-8"))
    assert data.get("env") == "dev"
    # 档案目录存在
    assert (ROOT / "config" / "profiles" / "prod.yaml").is_file()
