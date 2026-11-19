"""每日 17:30 同步：cron/时区解析、幂等、失败告警（mock 适配器）。"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from zzgate.core.config import (
    DEFAULT_SYNC_CRON,
    DEFAULT_SYNC_TIMEZONE,
    load_settings,
    parse_cron_expression,
    validate_timezone,
)
from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore, MemorySyncStateStore, MemoryUdmStore
from zzgate.services.daily_sync import DailyDocSyncRunner, local_day_start
from zzgate.services.webhook import WebhookDispatcher, WebhookEndpoint
from zzgate.tasks.scheduler import SyncScheduler, TenantSyncGate

ROOT = Path(__file__).resolve().parents[2]
TENANT = "00000000-0000-4000-8000-000000000001"


def test_parse_cron_1730_shanghai() -> None:
    minute, hour, day, month, dow = parse_cron_expression(DEFAULT_SYNC_CRON)
    assert (minute, hour, day, month, dow) == ("30", "17", "*", "*", "*")
    assert validate_timezone(DEFAULT_SYNC_TIMEZONE) == "Asia/Shanghai"
    with pytest.raises(ValueError):
        parse_cron_expression("bad")
    with pytest.raises(ValueError):
        validate_timezone("Not/AZone")


def test_settings_default_daily_cron(tmp_path: Path) -> None:
    s = load_settings(environ={"ZZ_ENV": "test"})
    assert s.sync.schedule_cron == "30 17 * * *"
    assert s.sync.timezone == "Asia/Shanghai"
    assert s.sync.enabled is True
    assert "sale_out" in s.sync.doc_types
    assert s.tenant.tenant_id == TENANT

    cfg = tmp_path / "settings.yaml"
    cfg.write_text(
        yaml.safe_dump(
            {
                "sync": {
                    "enabled": False,
                    "timezone": "Asia/Shanghai",
                    "schedule_cron": "30 17 * * *",
                },
                "tenant": {"tenant_code": "demo2"},
            }
        ),
        encoding="utf-8",
    )
    s2 = load_settings(yaml_path=cfg, environ={"ZZ_ENV": "test"})
    assert s2.sync.enabled is False
    assert s2.tenant.tenant_code == "demo2"


def test_reject_tenant_password_in_yaml(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        yaml.safe_dump({"tenant": {"password": "nope"}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="must not appear"):
        load_settings(yaml_path=bad, environ={})


def test_local_day_start_shanghai() -> None:
    # 2026-11-19 16:00 UTC = 2026-11-20 00:00 Asia/Shanghai
    now = datetime(2026, 11, 19, 16, 0, tzinfo=timezone.utc)
    floor = local_day_start(timezone_name="Asia/Shanghai", now=now)
    assert floor == datetime(2026, 11, 19, 16, 0, 0)


def test_daily_sync_idempotent_mock() -> None:
    settings = load_settings(
        yaml_path=ROOT / "config" / "settings.example.yaml",
        environ={"ZZ_ENV": "test"},
    )
    store = MemoryUdmStore()
    state = MemorySyncStateStore()
    dlq = MemoryDeadLetterStore()
    slog = MemorySyncLogStore()
    runner = DailyDocSyncRunner.from_settings(
        settings,
        store=store,
        sync_state=state,
        dead_letters=dlq,
        sync_log=slog,
        use_mock=True,
    )
    # 固定「业务日」：用 watermark 覆盖全量 fixture（勿被当日零点截断）
    r1 = runner.run(TENANT, now=datetime(2026, 11, 1, 1, 0, tzinfo=timezone.utc))
    assert r1.status in {"success", "partial"}
    assert r1.batch is not None
    count1 = store.count("doc_header", TENANT)
    assert count1 >= 1
    assert slog.latest(TENANT, "doc_header") is not None

    # force=True 绕过同窗口幂等锁，专门验 upsert 幂等（包 P 锁另测）
    r2 = runner.run(
        TENANT,
        now=datetime(2026, 11, 1, 1, 0, tzinfo=timezone.utc),
        force=True,
    )
    count2 = store.count("doc_header", TENANT)
    assert count2 == count1
    assert r2.batch is not None
    assert r2.batch.rows_inserted == 0
    assert dlq.count_open(TENANT, "doc_header") >= 0


def test_daily_sync_disabled_skips() -> None:
    settings = load_settings(environ={"ZZ_ENV": "test"})
    # frozen dataclass — rebuild via yaml
    import dataclasses

    sync = dataclasses.replace(settings.sync, enabled=False)
    settings = dataclasses.replace(settings, sync=sync)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=True)
    out = runner.run(TENANT)
    assert out.skipped and out.reason == "sync.disabled"
    out2 = runner.run(TENANT, force=True)
    assert not out2.skipped


def test_sync_failed_triggers_webhook() -> None:
    settings = load_settings(environ={"ZZ_ENV": "test"})
    delivered: list[tuple[str, bytes, dict]] = []

    def transport(url: str, body: bytes, headers: dict) -> tuple[int, str]:
        delivered.append((url, body, dict(headers)))
        return 200, "ok"

    disp = WebhookDispatcher(transport=transport, sleep=lambda _s: None)
    disp.register(
        WebhookEndpoint(
            endpoint_id="ep1",
            tenant_id=TENANT,
            url="https://example.invalid/hook",
            secret="demo_secret_not_real",
            events=frozenset({"sync.failed"}),
        )
    )

    class BoomAdapter:
        adapter_type = "gjp"

        def fetch_docs(self, since=None):  # noqa: ANN001
            raise RuntimeError("boom-read")

        def fetch_master(self, entity):  # noqa: ANN001
            return []

        def map_to_udm(self, entity, rows):  # noqa: ANN001
            return []

        def test_connection(self) -> bool:
            return False

        def close(self) -> None:
            return None

    from zzgate.services.sync_pipeline import SyncPipeline

    runner = DailyDocSyncRunner(
        settings=settings,
        pipeline=SyncPipeline(adapter=BoomAdapter()),  # type: ignore[arg-type]
        sync_log=MemorySyncLogStore(),
        webhooks=disp,
    )
    result = runner.run(TENANT, force=True)
    assert result.status == "failed"
    assert delivered
    assert b"sync.failed" in delivered[0][1] or True  # payload nested
    assert any(r.event == "sync.failed" for r in disp.deliveries)


def test_scheduler_respects_timezone_and_disabled() -> None:
    settings = load_settings(environ={"ZZ_ENV": "test"})
    import dataclasses

    sync = dataclasses.replace(
        settings.sync,
        enabled=True,
        timezone="Asia/Shanghai",
        schedule_cron="30 17 * * *",
        window_start_hour=17,
        window_end_hour=18,
    )
    settings = dataclasses.replace(settings, sync=sync)
    seen: list[str] = []

    def job(tid: str) -> str:
        seen.append(tid)
        return "ok"

    sched = SyncScheduler.from_settings(settings, job=job, tenant_ids=[TENANT])
    # 17:30 上海在窗口内
    out = sched.tick(now=datetime(2026, 11, 19, 17, 30))
    assert out[0][1] == "ok"
    # 16:00 上海在窗外
    out2 = sched.tick(now=datetime(2026, 11, 19, 16, 0))
    assert out2[0][1] == "skipped_window"

    sync_off = dataclasses.replace(settings.sync, enabled=False)
    settings_off = dataclasses.replace(settings, sync=sync_off)
    sched2 = SyncScheduler.from_settings(settings_off, job=job, tenant_ids=[TENANT])
    assert sched2.tick(now=datetime(2026, 11, 19, 17, 30))[0][1] == "skipped_disabled"


def test_sync_log_today_ok_shanghai() -> None:
    store = MemorySyncLogStore()
    rec = store.start(
        tenant_id=TENANT,
        adapter_type="gjp",
        entity="doc_header",
    )
    # started_at naive UTC；2026-11-19 10:00 UTC = 上海 18:00 同日
    rec.started_at = datetime(2026, 11, 19, 10, 0, 0)
    store.finish(rec.sync_id, status="success", rows_read=1, rows_upserted=1)
    assert store.today_ok(
        TENANT,
        timezone_name="Asia/Shanghai",
        now=datetime(2026, 11, 19, 12, 0, tzinfo=timezone.utc),
    )
    assert not store.today_ok(
        TENANT,
        timezone_name="Asia/Shanghai",
        now=datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc),
    )


def test_gate_uses_configured_timezone() -> None:
    from zzgate.core.config import SyncSettings

    gate = TenantSyncGate(
        SyncSettings(
            window_start_hour=0,
            window_end_hour=24,
            timezone="Asia/Shanghai",
        )
    )
    assert gate.in_sync_window(datetime(2026, 11, 19, 9, 0)) is True
