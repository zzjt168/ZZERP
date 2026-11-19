"""进程内运维依赖（单测可替换）。无真实密钥。

审计默认与网关 ``get_audit_sink()`` 共用，便于 ops 查询到 ``api.call``。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from zzgate.repo.sync_log import MemorySyncLogStore
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.alert_silence import (
    MemorySilenceStore,
    get_silence_store,
    reset_silence_store,
)
from zzgate.services.audit import MemoryAuditSink, get_audit_sink, reset_audit_sink
from zzgate.services.biz_daily import BizDailySettings, MemoryBizDailySource
from zzgate.services.ops_report import MemorySyncStatStore
from zzgate.services.request_log import (
    MemoryRequestLogStore,
    get_request_log_store,
    reset_request_log_store,
)
from zzgate.services.webhook import WebhookDispatcher


@dataclass
class OpsRuntime:
    dead_letters: MemoryDeadLetterStore = field(default_factory=MemoryDeadLetterStore)
    audit: MemoryAuditSink = field(default_factory=get_audit_sink)
    webhooks: WebhookDispatcher = field(default_factory=WebhookDispatcher)
    sync_stats: MemorySyncStatStore = field(default_factory=MemorySyncStatStore)
    sync_log: MemorySyncLogStore = field(default_factory=MemorySyncLogStore)
    biz_daily_source: MemoryBizDailySource = field(default_factory=MemoryBizDailySource)
    biz_daily_settings: BizDailySettings = field(default_factory=BizDailySettings)
    request_logs: MemoryRequestLogStore = field(default_factory=get_request_log_store)
    silence: MemorySilenceStore = field(default_factory=get_silence_store)


_RUNTIME: OpsRuntime | None = None


def get_ops_runtime() -> OpsRuntime:
    global _RUNTIME
    if _RUNTIME is None:
        silence = get_silence_store()
        _RUNTIME = OpsRuntime(
            audit=get_audit_sink(),
            request_logs=get_request_log_store(),
            silence=silence,
            webhooks=WebhookDispatcher(silence_store=silence),
        )
    return _RUNTIME


def set_ops_runtime(runtime: OpsRuntime | None) -> None:
    """测试用：注入或清空。"""
    global _RUNTIME
    _RUNTIME = runtime


def reset_ops_runtime() -> OpsRuntime:
    sink = reset_audit_sink()
    logs = reset_request_log_store()
    silence = reset_silence_store()
    rt = OpsRuntime(
        audit=sink,
        request_logs=logs,
        silence=silence,
        webhooks=WebhookDispatcher(silence_store=silence),
    )
    set_ops_runtime(rt)
    return rt
