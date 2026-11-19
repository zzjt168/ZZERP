"""每日 17:30 管家婆→泽众单据同步编排（旁路只读）。

取数 → 清洗 → upsert；写 sync_log / 死信；失败触发日志 + Webhook ``sync.failed``（#10）。
禁止写管家婆库。
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from zzgate.adapters.base import BaseAdapter
from zzgate.adapters.circuit_breaker import (
    AdapterCircuitBreaker,
    CircuitGuardedAdapter,
    CircuitOpenError,
    get_circuit_breaker,
    make_sync_failed_hook,
)
from zzgate.core.config import (
    CORE_DOC_TYPES,
    DEFAULT_SYNC_TIMEZONE,
    Settings,
    load_settings,
)
from zzgate.repo.sync_log import MemorySyncLogStore, SyncLogRecord
from zzgate.repo.udm_store import (
    MemoryDeadLetterStore,
    MemorySyncStateStore,
    MemoryUdmStore,
    SyncStateRecord,
    UdmStore,
)
from zzgate.services.audit import AuditEvent, MemoryAuditSink, get_audit_sink
from zzgate.services.sync_idempotent_lock import (
    SyncIdempotentLock,
    SyncLockAlreadyDoneError,
    SyncLockBusyError,
    get_sync_idempotent_lock,
)
from zzgate.services.sync_pipeline import SyncBatchResult, SyncPipeline
from zzgate.services.webhook import WebhookDispatcher

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[3]  # zzgate/


@dataclass
class DailySyncResult:
    tenant_id: str
    status: str
    sync_id: str | None = None
    batch: SyncBatchResult | None = None
    error: str | None = None
    skipped: bool = False
    reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "tenant_id": self.tenant_id,
            "status": self.status,
            "sync_id": self.sync_id,
            "skipped": self.skipped,
            "reason": self.reason,
            "error": self.error,
        }
        if self.batch is not None:
            out["batch"] = {
                "entity": self.batch.entity,
                "rows_read": self.batch.rows_read,
                "rows_upserted": self.batch.rows_upserted,
                "rows_inserted": self.batch.rows_inserted,
                "rows_updated": self.batch.rows_updated,
                "rows_unchanged": self.batch.rows_unchanged,
                "rows_dead_letter": self.batch.rows_dead_letter,
                "status": self.batch.status,
            }
        return out


def local_day_start(
    *,
    timezone_name: str = DEFAULT_SYNC_TIMEZONE,
    now: datetime | None = None,
) -> datetime:
    """业务时区当日 00:00，返回 naive UTC（供水位/过滤）。"""
    tz = ZoneInfo(timezone_name)
    if now is None:
        local_now = datetime.now(tz)
    elif now.tzinfo is None:
        local_now = now.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        local_now = now.astimezone(tz)
    start_local = datetime.combine(local_now.date(), time.min, tzinfo=tz)
    return start_local.astimezone(timezone.utc).replace(tzinfo=None)


@dataclass
class DailyDocSyncRunner:
    """单租户演示：当日/增量核心单据同步。"""

    settings: Settings
    pipeline: SyncPipeline
    sync_log: MemorySyncLogStore = field(default_factory=MemorySyncLogStore)
    audit: MemoryAuditSink | None = None
    webhooks: WebhookDispatcher | None = None
    doc_types: Sequence[str] = CORE_DOC_TYPES
    circuit: AdapterCircuitBreaker | None = None

    @classmethod
    def from_settings(
        cls,
        settings: Settings | None = None,
        *,
        adapter: BaseAdapter | None = None,
        store: UdmStore | None = None,
        sync_state: MemorySyncStateStore | None = None,
        dead_letters: MemoryDeadLetterStore | None = None,
        sync_log: MemorySyncLogStore | None = None,
        webhooks: WebhookDispatcher | None = None,
        circuit: AdapterCircuitBreaker | None = None,
        use_mock: bool = True,
    ) -> DailyDocSyncRunner:
        settings = settings or load_settings()
        tid = settings.tenant.tenant_id
        cb_cfg = settings.circuit_breaker
        if circuit is None and cb_cfg.enabled:
            circuit = get_circuit_breaker(
                "gjp",
                failure_threshold=cb_cfg.failure_threshold,
                recovery_timeout_seconds=cb_cfg.recovery_timeout_seconds,
                create=True,
            )
            assert circuit is not None
            circuit.failure_threshold = cb_cfg.failure_threshold
            circuit.recovery_timeout_seconds = cb_cfg.recovery_timeout_seconds
            circuit.on_open = make_sync_failed_hook(
                tenant_id=tid,
                webhooks=webhooks,
                alert_fn=lambda payload: logger.error(
                    "ALERT sync.failed circuit_open %s", payload
                ),
            )
        if adapter is None:
            adapter = build_gjp_adapter(settings, use_mock=use_mock)
        if circuit is not None and not isinstance(adapter, CircuitGuardedAdapter):
            adapter = CircuitGuardedAdapter(adapter=adapter, breaker=circuit)
        pipe = SyncPipeline(
            adapter=adapter,
            store=store or MemoryUdmStore(),
            sync_state=sync_state or MemorySyncStateStore(),
            dead_letters=dead_letters or MemoryDeadLetterStore(),
        )
        return cls(
            settings=settings,
            pipeline=pipe,
            sync_log=sync_log or MemorySyncLogStore(),
            audit=get_audit_sink(),
            webhooks=webhooks,
            doc_types=settings.sync.doc_types,
            circuit=circuit,
        )

    def run(
        self,
        tenant_id: str | None = None,
        *,
        now: datetime | None = None,
        force: bool = False,
        idempotent_lock: SyncIdempotentLock | None = None,
        use_idempotent_lock: bool = True,
    ) -> DailySyncResult:
        cfg = self.settings
        if not cfg.sync.enabled and not force:
            return DailySyncResult(
                tenant_id=tenant_id or cfg.tenant.tenant_id,
                status="skipped",
                skipped=True,
                reason="sync.disabled",
            )

        tid = tenant_id or cfg.tenant.tenant_id
        tz_name = cfg.sync.timezone or cfg.tenant.timezone
        day_floor = local_day_start(timezone_name=tz_name, now=now)
        adapter_type = getattr(self.pipeline.adapter, "adapter_type", "gjp")

        # 包 P：同租户同窗口幂等锁（force 可强跑）
        lock_svc: SyncIdempotentLock | None = None
        window_id: str | None = None
        if use_idempotent_lock:
            lock_svc = idempotent_lock or get_sync_idempotent_lock(
                timezone_name=tz_name,
                schedule_cron=cfg.sync.schedule_cron,
            )
            # 对齐 cron 时区
            lock_svc.timezone_name = tz_name
            lock_svc.schedule_cron = cfg.sync.schedule_cron
            window_id = lock_svc.window_id(now=now)
            try:
                lock_svc.try_acquire(
                    tid,
                    window_id=window_id,
                    now=now,
                    force=force,
                    holder="zzgate.daily_sync",
                    meta={"mode": "daily_incremental"},
                )
            except SyncLockAlreadyDoneError:
                return DailySyncResult(
                    tenant_id=tid,
                    status="skipped",
                    skipped=True,
                    reason="sync.window_done",
                )
            except SyncLockBusyError:
                return DailySyncResult(
                    tenant_id=tid,
                    status="skipped",
                    skipped=True,
                    reason="sync.window_busy",
                )

        log = self.sync_log.start(
            tenant_id=tid,
            adapter_type=str(adapter_type),
            entity="doc_header",
            meta={
                "timezone": tz_name,
                "doc_types": list(self.doc_types),
                "day_floor_utc": day_floor.isoformat(),
                "mode": "daily_incremental",
                "window_id": window_id,
            },
        )
        self._audit(
            "sync.start",
            tid,
            resource="doc_header",
            detail={"sync_id": log.sync_id, "timezone": tz_name, "window_id": window_id},
        )

        try:
            # 无检查点时从当日零点起；有水位则用水位（pipeline/adapter 内再 −overlap）
            prior = self.pipeline.sync_state.get(tid, "doc_header")
            if prior is None or prior.watermark is None:
                self.pipeline.sync_state.save(
                    SyncStateRecord(
                        tenant_id=tid,
                        entity="doc_header",
                        watermark=day_floor
                        - timedelta(minutes=cfg.sync.overlap_minutes),
                    )
                )

            batch = self.pipeline.run_entity(
                tid,
                "doc_header",
                doc_types=set(self.doc_types),
            )
            status = batch.status
            self.sync_log.finish(
                log.sync_id,
                status=status,
                rows_read=batch.rows_read,
                rows_upserted=batch.rows_upserted,
                watermark=batch.watermark,
                meta_update={"dead_letter": batch.rows_dead_letter},
            )
            self._audit(
                "sync.end",
                tid,
                resource="doc_header",
                detail={
                    "sync_id": log.sync_id,
                    "status": status,
                    "rows_upserted": batch.rows_upserted,
                },
            )
            if status == "failed":
                self._alert_failed(tid, log, error="batch failed", batch=batch)
                if lock_svc is not None and window_id is not None:
                    lock_svc.mark_failed(tid, window_id)
            elif lock_svc is not None and window_id is not None:
                lock_svc.mark_done(tid, window_id, result_sync_id=log.sync_id)
            return DailySyncResult(
                tenant_id=tid,
                status=status,
                sync_id=log.sync_id,
                batch=batch,
            )
        except CircuitOpenError as exc:
            logger.error("daily sync blocked by circuit tenant=%s: %s", tid, exc)
            self.sync_log.finish(
                log.sync_id,
                status="failed",
                error_summary=str(exc)[:500],
                meta_update={"circuit": "open"},
            )
            self._audit(
                "sync.fail",
                tid,
                resource="doc_header",
                detail={
                    "sync_id": log.sync_id,
                    "error": str(exc)[:300],
                    "circuit": "open",
                },
            )
            # 开闸告警已由 breaker.on_open 投递；此处补一条日志级 ALERT
            self._alert_failed(tid, log, error=str(exc))
            if lock_svc is not None and window_id is not None:
                lock_svc.mark_failed(tid, window_id)
            return DailySyncResult(
                tenant_id=tid,
                status="failed",
                sync_id=log.sync_id,
                error=str(exc),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception("daily sync failed tenant=%s", tid)
            # 适配器失败已由 CircuitGuardedAdapter 计入熔断；此处不重复 record
            self.sync_log.finish(
                log.sync_id,
                status="failed",
                error_summary=str(exc)[:500],
            )
            self._audit(
                "sync.fail",
                tid,
                resource="doc_header",
                detail={"sync_id": log.sync_id, "error": str(exc)[:300]},
            )
            self._alert_failed(tid, log, error=str(exc))
            if lock_svc is not None and window_id is not None:
                lock_svc.mark_failed(tid, window_id)
            return DailySyncResult(
                tenant_id=tid,
                status="failed",
                sync_id=log.sync_id,
                error=str(exc),
            )

    def status_today(
        self,
        tenant_id: str | None = None,
        *,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        tid = tenant_id or self.settings.tenant.tenant_id
        tz_name = self.settings.sync.timezone
        ok = self.sync_log.today_ok(tid, timezone_name=tz_name, now=now)
        latest = self.sync_log.latest(tid, "doc_header")
        return {
            "tenant_id": tid,
            "timezone": tz_name,
            "today_ok": ok,
            "latest": None
            if latest is None
            else {
                "sync_id": latest.sync_id,
                "status": latest.status,
                "started_at": latest.started_at.isoformat(),
                "finished_at": None
                if latest.finished_at is None
                else latest.finished_at.isoformat(),
                "rows_read": latest.rows_read,
                "rows_upserted": latest.rows_upserted,
                "error_summary": latest.error_summary,
            },
        }

    def _audit(
        self,
        event_type: str,
        tenant_id: str,
        *,
        resource: str,
        detail: dict[str, Any],
    ) -> None:
        sink = self.audit or get_audit_sink()
        try:
            sink.emit(
                AuditEvent(
                    event_type=event_type,
                    tenant_id=tenant_id,
                    actor="zzgate.daily_sync",
                    resource=resource,
                    detail=detail,
                )
            )
        except Exception:  # noqa: BLE001
            logger.exception("audit emit failed")

    def _alert_failed(
        self,
        tenant_id: str,
        log: SyncLogRecord,
        *,
        error: str,
        batch: SyncBatchResult | None = None,
    ) -> None:
        logger.error(
            "ALERT sync.failed tenant=%s sync_id=%s error=%s",
            tenant_id,
            log.sync_id,
            error,
        )
        if self.webhooks is None:
            return
        payload: dict[str, Any] = {
            "sync_id": log.sync_id,
            "entity": "doc_header",
            "error": error[:500],
        }
        if batch is not None:
            payload["rows_dead_letter"] = batch.rows_dead_letter
        try:
            self.webhooks.enqueue(
                tenant_id=tenant_id,
                event="sync.failed",
                payload=payload,
            )
        except Exception:  # noqa: BLE001
            logger.exception("webhook sync.failed enqueue failed")


def build_gjp_adapter(settings: Settings, *, use_mock: bool = True) -> BaseAdapter:
    """构建只读管家婆适配器；默认 mock，真实 DSN 仅环境变量。"""
    # Lazy import：避免 services↔adapters 循环导入
    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter

    mapping = settings.mapping_path or settings.tenant.mapping_path
    mapping_path = Path(mapping)
    if not mapping_path.is_file():
        mapping_path = ROOT / mapping
    dsn = (os.environ.get("ZZ_GJP_DSN") or "").strip()
    if use_mock or not dsn:
        fixture = Path(settings.tenant.mock_fixture)
        if not fixture.is_file():
            fixture = ROOT / settings.tenant.mock_fixture
        return GjpSqlServerAdapter(mapping_path, mock_fixture=fixture)
    # 真实连接：只读 DSN；禁止把 DSN 写进仓库
    return GjpSqlServerAdapter(mapping_path, dsn=dsn)


def run_daily_sync_once(
    *,
    config_path: str | None = None,
    tenant_id: str | None = None,
    force: bool = False,
    use_mock: bool = True,
) -> DailySyncResult:
    settings = load_settings(yaml_path=config_path)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=use_mock)
    return runner.run(tenant_id, force=force)
