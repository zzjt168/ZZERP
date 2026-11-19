"""经营日报骨架：确定性汇总 + 推送钩子 + 可配置 cron。"""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.deps import get_ops_runtime, reset_ops_runtime, set_ops_runtime
from zzgate.core.config import parse_cron_expression
from zzgate.services.biz_daily import (
    BIZ_DAILY_SELECT_SQL,
    DEFAULT_BIZ_DAILY_CRON,
    ArDaySample,
    BizDailyScheduler,
    MemoryBizDailySource,
    SalesDaySample,
    build_and_push_biz_daily,
    build_biz_daily_report,
    load_biz_daily_settings,
)
from zzgate.services.webhook import DeliveryStatus, WebhookDispatcher, WebhookEndpoint
from tests.unit.ops_hmac import reset_auth, signed_headers, signed_json_post


def test_biz_daily_cron_configurable() -> None:
    assert DEFAULT_BIZ_DAILY_CRON == "0 8 * * *"
    parse_cron_expression(DEFAULT_BIZ_DAILY_CRON)
    cfg = load_biz_daily_settings(
        {"schedule_cron": "15 9 * * 1-5", "timezone": "Asia/Shanghai"}
    )
    assert cfg.schedule_cron == "15 9 * * 1-5"
    assert "v_ai_biz_daily" in BIZ_DAILY_SELECT_SQL


def test_build_biz_daily_deterministic_and_push() -> None:
    src = MemoryBizDailySource(
        sales=[
            SalesDaySample(
                tenant_id="t1",
                biz_date=date(2026, 11, 18),
                sales_fen=12800,
                doc_count=3,
                qty_sum=12.5,
            )
        ],
        ar=[
            ArDaySample(
                tenant_id="t1",
                as_of_date=date(2026, 11, 18),
                closing_fen=50000,
                overdue_fen=8000,
            )
        ],
        low_stock_by_tenant={"t1": 2},
    )
    report = build_biz_daily_report(
        tenant_id="t1",
        source=src,
        report_date="2026-11-18",
        settings=load_biz_daily_settings({"schedule_cron": "0 8 * * *"}),
    )
    assert report.sales_fen == 12800
    assert report.ar_overdue_fen == 8000
    assert report.low_stock_count == 2
    assert report.schedule["schedule_cron"] == "0 8 * * *"

    captured: list[bytes] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        captured.append(body)
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=lambda s: None)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep-biz",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="demo",
            events=frozenset({"ai.alert"}),
        )
    )
    report2, deliveries = build_and_push_biz_daily(
        tenant_id="t1",
        source=src,
        dispatcher=disp,
        report_date="2026-11-18",
        push=True,
    )
    assert report2.sales_fen == 12800
    assert len(deliveries) == 1
    assert deliveries[0].status is DeliveryStatus.SUCCESS
    assert deliveries[0].event == "ai.alert"
    assert b"biz.daily" in captured[0]
    assert b"12800" in captured[0]


def test_biz_daily_scheduler_tick_respects_enabled() -> None:
    calls: list[str] = []

    def job(tid: str) -> dict:
        calls.append(tid)
        return {"tenant_id": tid}

    sched = BizDailyScheduler(
        settings=load_biz_daily_settings({"enabled": False}),
        job=job,
        tenant_ids=["t1"],
    )
    assert sched.tick()[0][1] == "skipped_disabled"
    assert calls == []
    assert sched.tick(force=True)[0][1] == "ok"
    assert calls == ["t1"]


def test_biz_daily_api() -> None:
    reset_auth()
    reset_ops_runtime()
    client = TestClient(create_app())
    rt = get_ops_runtime()
    rt.webhooks.transport = lambda *a: (200, "ok")
    rt.webhooks.sleep = lambda s: None
    rt.webhooks.register(
        WebhookEndpoint(
            endpoint_id="ep1",
            tenant_id="t1",
            url="https://example.invalid/hook",
            secret="demo",
            events=frozenset({"ai.alert"}),
        )
    )

    path = "/api/v1/ops/biz-daily/build"
    body, headers = signed_json_post(
        path,
        {
            "tenant_id": "t1",
            "report_date": "2026-11-18",
            "sales_fen": 9900,
            "sales_doc_count": 2,
            "ar_closing_fen": 1000,
            "ar_overdue_fen": 100,
            "low_stock_count": 1,
            "push": True,
            "schedule_cron": "30 7 * * *",
        },
        request_id="biz-1",
    )
    r = client.post(path, content=body, headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["code"] == 0
    assert data["request_id"] == "biz-1"
    assert data["data"]["report"]["sales_fen"] == 9900
    assert data["data"]["report"]["schedule"]["schedule_cron"] == "30 7 * * *"
    assert data["data"]["pushed"] is True
    assert data["data"]["deliveries"][0]["event"] == "ai.alert"

    sched_path = "/api/v1/ops/biz-daily/schedule"
    s = client.get(sched_path, headers=signed_headers("GET", sched_path))
    assert s.json()["data"]["schedule_cron"] == "30 7 * * *"

    get_path = "/api/v1/ops/biz-daily?tenant_id=t1&report_date=2026-11-18"
    g = client.get(get_path, headers=signed_headers("GET", get_path))
    assert g.json()["data"]["sales_fen"] == 9900
    set_ops_runtime(None)
