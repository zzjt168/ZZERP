"""必做包 R · 运维体验：登录探针 / 配置漂移 / 静默窗口 / 回滚手册。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import reset_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.services.alert_silence import MemorySilenceStore, reset_silence_store
from zzgate.services.config_drift import detect_config_drift
from zzgate.services.login_probe import run_login_probe
from zzgate.services.rollback_handbook import build_rollback_handbook, handbook_to_markdown
from zzgate.services.webhook import DeliveryStatus, WebhookDispatcher, WebhookEndpoint
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "config" / "settings.example.yaml"


def setup_function() -> None:
    reset_auth()
    reset_ops_runtime()
    reset_silence_store()


def test_login_probe_auth_chain_ok() -> None:
    report = run_login_probe()
    assert report.overall == "ok"
    names = [s.name for s in report.steps]
    assert names == ["credential", "hmac", "health", "protected_readonly"]
    assert all(s.status == "ok" for s in report.steps)
    assert "旁路只读" in " ".join(report.notes)


def test_login_probe_api_hmac() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/login-probe?format=json"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="r-lp-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["overall"] == "ok"
    assert body["data"]["fail_count"] == 0


def test_config_drift_archive_vs_runtime() -> None:
    assert ARCHIVE.is_file()
    report = detect_config_drift(archive_path=ARCHIVE, environ={})
    assert report.identical is True
    assert report.drift_count == 0
    data = report.as_dict()
    assert data["secrets_redacted"] is True
    # 注入漂移：改运行时 cron
    from zzgate.core.config import load_settings

    settings = load_settings(yaml_path=ARCHIVE, environ={"ZZ_ENV": "staging-drift"})
    drifted = detect_config_drift(archive_path=ARCHIVE, settings=settings)
    assert drifted.identical is False
    keys = {i.key for i in drifted.items if i.status == "drift"}
    assert "env" in keys


def test_config_drift_api() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/config-drift?format=json"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    assert resp.json()["code"] == 0
    assert "identical" in resp.json()["data"]


def test_alert_silence_suppresses_webhook() -> None:
    store = MemorySilenceStore()
    now = datetime.now(timezone.utc)
    store.add(
        starts_at=now - timedelta(minutes=5),
        ends_at=now + timedelta(hours=1),
        reason="maintenance",
        tenant_id="t1",
    )
    calls: list[str] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        calls.append(url)
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=lambda _s: None, silence_store=store)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep-r",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="demo-webhook-secret",
        )
    )
    recs = disp.enqueue(tenant_id="t1", event="sync.failed", payload={"x": 1})
    assert len(recs) == 1
    assert recs[0].status is DeliveryStatus.SILENCED
    assert calls == []

    # 窗口外应投递
    store.clear_all()
    recs2 = disp.enqueue(tenant_id="t1", event="doc.created", payload={"y": 2})
    assert recs2[0].status is DeliveryStatus.SUCCESS
    assert len(calls) == 1


def test_alert_silence_api_set_check_clear() -> None:
    client = TestClient(create_app())
    now = datetime.now(timezone.utc)
    body, headers = signed_json_post(
        "/api/v1/ops/alert-silence/set",
        {
            "starts_at": (now - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ends_at": (now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "reason": "maintenance",
            "tenant_id": "t-demo",
        },
        request_id="sil-set-1",
    )
    resp = client.post("/api/v1/ops/alert-silence/set", content=body, headers=headers)
    assert resp.status_code == 200
    wid = resp.json()["data"]["window_id"]

    chk = "/api/v1/ops/alert-silence/check?tenant_id=t-demo"
    c = client.get(chk, headers=signed_headers("GET", chk))
    assert c.status_code == 200
    assert c.json()["data"]["silenced"] is True

    clr_body, clr_hdrs = signed_json_post(
        "/api/v1/ops/alert-silence/clear",
        {"window_id": wid},
        request_id="sil-clr-1",
    )
    clr = client.post("/api/v1/ops/alert-silence/clear", content=clr_body, headers=clr_hdrs)
    assert clr.status_code == 200
    assert clr.json()["data"]["active"] is False


def test_rollback_handbook_markdown() -> None:
    book = build_rollback_handbook(migration_limit=3)
    assert book.head_revision
    assert len(book.migrations) >= 1
    md = handbook_to_markdown(book)
    assert "# ZZGate 变更回滚手册" in md
    assert "alembic downgrade" in md
    assert "旁路只读" in md


def test_rollback_handbook_api() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/rollback-handbook?format=markdown"
    resp = client.get(path, headers=signed_headers("GET", path))
    assert resp.status_code == 200
    assert "变更回滚手册" in resp.text


def test_package_r_cli(tmp_path: Path) -> None:
    assert cli_main(["login-probe", "--format", "text"]) == 0
    out = tmp_path / "drift.md"
    assert cli_main(["config-drift", "--format", "markdown", "--out", str(out)]) == 0
    assert out.is_file()
    assert "配置漂移" in out.read_text(encoding="utf-8")

    now = datetime.now(timezone.utc)
    starts = (now - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ends = (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert (
        cli_main(
            [
                "silence-window",
                "set",
                "--starts",
                starts,
                "--ends",
                ends,
                "--reason",
                "maintenance",
            ]
        )
        == 0
    )
    # silenced → exit 2
    assert cli_main(["silence-window", "check"]) == 2
    assert cli_main(["silence-window", "clear", "--clear-all"]) == 0

    hb = tmp_path / "rollback.md"
    assert cli_main(["rollback-handbook", "--format", "markdown", "--out", str(hb)]) == 0
    assert "回滚" in hb.read_text(encoding="utf-8")
