"""必做包 X · 日同步与经营简报底座：水位看板 / 日报包 / webhook 回放 / 演示种子。"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import get_ops_runtime, reset_ops_runtime
from zzgate.cli import main as cli_main
from zzgate.core.demo_credentials import DEMO_TENANT_ID
from zzgate.services.biz_daily_pack import (
    MemoryBizDailyPackSource,
    PaymentDaySample,
    SalesDaySample,
    StockAlertSample,
    build_biz_daily_pack,
    demo_pack_source,
)
from zzgate.services.demo_seed_refresh import (
    DemoSeedGuardError,
    assert_demo_write_allowed,
    refresh_demo_seed,
)
from zzgate.services.readonly_data import get_store, set_store
from zzgate.services.sync_daily_board import build_sync_daily_board
from zzgate.services.webhook import (
    DeliveryStatus,
    WebhookDispatcher,
    WebhookEndpoint,
)
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


@pytest.fixture(autouse=True)
def _reset() -> None:
    reset_auth()
    reset_ops_runtime()
    set_store(None)
    yield
    set_store(None)
    reset_ops_runtime()


# ── 7. 17:30 日同步水位看板 ──────────────────────────────────


def test_sync_daily_board_per_entity() -> None:
    now = datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc)
    rt = reset_ops_runtime()
    # md_product 成功 1h 前
    r1 = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="md_product")
    rt.sync_log.finish(r1.sync_id, status="success", rows_read=5, rows_upserted=5)
    for r in rt.sync_log.records:
        if r.sync_id == r1.sync_id:
            r.finished_at = (now - timedelta(hours=1)).replace(tzinfo=None)
    # doc_header 失败
    r2 = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="doc_header")
    rt.sync_log.finish(
        r2.sync_id,
        status="failed",
        rows_read=0,
        rows_upserted=0,
        error_summary="timeout connecting source",
    )
    for r in rt.sync_log.records:
        if r.sync_id == r2.sync_id:
            r.finished_at = (now - timedelta(minutes=10)).replace(tzinfo=None)

    board = build_sync_daily_board(
        tenant_id="t1",
        sync_log=rt.sync_log,
        entities=["md_product", "doc_header", "md_partner"],
        now=now,
        lag_threshold_seconds=7200,
    )
    d = board.as_dict()
    assert d["report"] == "sync_daily_board"
    by = {e["entity"]: e for e in d["entities"]}
    assert by["md_product"]["last_ok"] == "2026-11-19T11:00:00Z"
    assert by["md_product"]["lag_seconds"] == 3600.0
    assert by["md_product"]["fail_reason"] is None
    assert by["md_product"]["healthy"] is True
    assert by["doc_header"]["last_ok"] is None
    assert "timeout" in (by["doc_header"]["fail_reason"] or "")
    assert by["doc_header"]["healthy"] is False
    assert by["md_partner"]["fail_reason"] == "never_synced"
    assert d["overall_healthy"] is False
    assert "17" in d["schedule_cron"] or d["schedule_cron"].startswith("30")


def test_sync_daily_board_api() -> None:
    rt = reset_ops_runtime()
    client = TestClient(create_app())
    now = datetime.now(timezone.utc)
    rec = rt.sync_log.start(tenant_id="t1", adapter_type="gjp", entity="md_product")
    rt.sync_log.finish(rec.sync_id, status="success", rows_read=1, rows_upserted=1)
    for r in rt.sync_log.records:
        if r.sync_id == rec.sync_id:
            r.finished_at = now.replace(tzinfo=None)

    path = "/api/v1/ops/sync/daily-board?tenant_id=t1"
    resp = client.get(path, headers=signed_headers("GET", path, request_id="x-board-1"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["report"] == "sync_daily_board"
    assert any(e["entity"] == "md_product" for e in body["data"]["entities"])


# ── 8. 经营日报数据包 ───────────────────────────────────────


def test_biz_daily_pack_aggregates() -> None:
    day = date(2026, 11, 18)
    src = MemoryBizDailyPackSource(
        sales=[
            SalesDaySample(
                tenant_id="t1", biz_date=day, sales_fen=10000, doc_count=2, qty_sum=5
            )
        ],
        payments=[
            PaymentDaySample(
                tenant_id="t1", biz_date=day, receipts_fen=4000, receipt_count=1
            )
        ],
        stock_alerts=[
            StockAlertSample(
                tenant_id="t1",
                sku_code="A",
                qty_on_hand=1,
                safety_qty=10,
                qty_short=9,
            )
        ],
    )
    pack = build_biz_daily_pack(tenant_id="t1", source=src, report_date=day)
    d = pack.as_dict()
    assert d["pack_kind"] == "biz_daily_pack"
    assert d["sales_fen"] == 10000
    assert d["receipts_fen"] == 4000
    assert d["stock_alert_count"] == 1
    assert d["stock_alerts"][0]["sku_code"] == "A"
    assert "L3" in d["consumers"]


def test_biz_daily_pack_api() -> None:
    client = TestClient(create_app())
    path = (
        "/api/v1/ops/biz-daily-pack?tenant_id=t1&report_date=2026-11-18&seed_demo=true"
    )
    resp = client.get(path, headers=signed_headers("GET", path, request_id="x-pack-1"))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["sales_fen"] == 25600
    assert data["receipts_fen"] == 12000
    assert data["stock_alert_count"] == 2


# ── 9. Webhook 失败回放队列 ─────────────────────────────────


def test_webhook_failure_list_and_replay() -> None:
    calls = {"n": 0}

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        calls["n"] += 1
        if calls["n"] <= 5:
            return 500, "boom"
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=lambda s: None, max_attempts=2)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep-x",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="demo-secret-not-real",
            events=frozenset({"stock.low"}),
        )
    )
    deliveries = disp.enqueue(
        tenant_id="t1", event="stock.low", payload={"sku": "A1"}
    )
    assert deliveries[0].status == DeliveryStatus.DEAD
    failed = disp.list_failures(tenant_id="t1")
    assert len(failed) == 1
    assert failed[0].delivery_id == deliveries[0].delivery_id

    # 重放应成功（第 6 次 transport 起返回 200；前 2 次死信已用）
    # reset counter so replay's attempts succeed
    calls["n"] = 10
    replayed = disp.replay(deliveries[0].delivery_id)
    assert replayed.status == DeliveryStatus.SUCCESS
    assert replayed.delivery_id != deliveries[0].delivery_id


def test_webhook_failures_api() -> None:
    rt = reset_ops_runtime()
    client = TestClient(create_app())

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        return 503, "down"

    rt.webhooks.transport = transport
    rt.webhooks.sleep = lambda s: None
    rt.webhooks.max_attempts = 1
    rt.webhooks.register(
        WebhookEndpoint(
            endpoint_id="ep-fail",
            tenant_id="t1",
            url="https://example.invalid/x",
            secret="demo-secret-not-real",
        )
    )
    enq_path = "/api/v1/ops/webhooks/enqueue"
    body, headers = signed_json_post(
        enq_path,
        {"tenant_id": "t1", "event": "sync.failed", "payload": {"reason": "x"}},
        request_id="x-wh-1",
    )
    enq = client.post(enq_path, content=body, headers=headers)
    assert enq.status_code == 200
    dead_id = enq.json()["data"]["deliveries"][0]["delivery_id"]

    list_path = "/api/v1/ops/webhooks/failures?tenant_id=t1"
    listed = client.get(
        list_path, headers=signed_headers("GET", list_path, request_id="x-wh-2")
    )
    assert listed.status_code == 200
    assert listed.json()["data"]["count"] >= 1

    # make transport succeed for replay
    rt.webhooks.transport = lambda u, b, h: (200, "ok")
    replay_path = f"/api/v1/ops/webhooks/deliveries/{dead_id}/replay"
    replayed = client.post(
        replay_path, headers=signed_headers("POST", replay_path, request_id="x-wh-3")
    )
    assert replayed.status_code == 200
    assert replayed.json()["data"]["delivery"]["status"] == "success"
    assert replayed.json()["data"]["replayed_from"] == dead_id


# ── 10. 演示租户一键刷新种子 ─────────────────────────────────


def test_demo_seed_guard_blocks_prod() -> None:
    with pytest.raises(DemoSeedGuardError):
        assert_demo_write_allowed(environ={"ZZ_ENV": "prod"})
    with pytest.raises(DemoSeedGuardError):
        assert_demo_write_allowed(
            environ={
                "ZZ_ENV": "demo",
                "ZZ_DB_URL": "postgresql://u:p@127.0.0.1:5432/zzgate_prod",
            },
            require_db_url=True,
        )
    env = assert_demo_write_allowed(
        environ={
            "ZZ_ENV": "demo",
            "ZZ_DB_URL": "postgresql://u:p@127.0.0.1:5432/zzgate_demo",
        }
    )
    assert env == "demo"


def test_refresh_demo_seed_readonly_only(tmp_path: Path) -> None:
    out = tmp_path / "pack.json"
    result = refresh_demo_seed(
        out_path=out,
        refresh_readonly=True,
        write_postgres=False,
        environ={"ZZ_ENV": "demo"},
    )
    d = result.as_dict()
    assert d["fictional"] is True
    assert d["wrote_postgres"] is False
    assert d["refreshed_readonly_store"] is True
    assert out.is_file()
    store = get_store()
    products = store.products(limit=50)
    assert any(p.get("sku_code") == "DEMO-SKU-001" for p in products)
    assert str(store.tenant_id) == str(DEMO_TENANT_ID)


def test_refresh_demo_seed_api(tmp_path: Path) -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/demo/refresh-seed"
    out = tmp_path / "api-pack.json"
    body, headers = signed_json_post(
        path,
        {
            "out_path": str(out),
            "include_quality_issues": True,
            "refresh_readonly": True,
            "write_postgres": False,
        },
        request_id="x-seed-1",
    )
    resp = client.post(path, content=body, headers=headers)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["action"] == "demo_seed_refresh"
    assert data["refreshed_readonly_store"] is True
    assert out.is_file()


def test_cli_refresh_demo_seed(tmp_path: Path) -> None:
    out = tmp_path / "cli-pack.json"
    assert (
        cli_main(
            [
                "refresh-demo-seed",
                "--out",
                str(out),
                "--env",
                "demo",
            ]
        )
        == 0
    )
    assert out.is_file()


def test_demo_pack_source_helper() -> None:
    src = demo_pack_source(tenant_id="demo", report_date=date(2026, 11, 18))
    pack = build_biz_daily_pack(
        tenant_id="demo", source=src, report_date=date(2026, 11, 18)
    )
    assert pack.receipts_fen > 0
