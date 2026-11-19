"""Domain services (health, sync, cleanse, ar aging, audit, data health, …)."""

from zzgate.services.ar_aging import (
    PartnerArBalance,
    compare_to_expected,
    compute_ar_balances,
    load_ar_fixture,
    mask_phone,
)
from zzgate.services.audit import AuditEvent, MemoryAuditSink, emit_api_call
from zzgate.services.cleanse import (
    CleanseReject,
    QualityCounters,
    cleanse_batch,
    cleanse_row,
    yuan_to_fen,
)
from zzgate.services.data_health import (
    DataHealthReport,
    build_data_health_report,
    report_to_json,
    report_to_markdown,
)
from zzgate.services.demo_tenant import (
    DemoPack,
    build_demo_pack,
    write_demo_pack,
)
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION, build_metric_schema
from zzgate.services.readonly_data import ReadonlyStore, get_store
from zzgate.services.sql_guardrail import SqlGuardrailError, validate_ai_sql
from zzgate.services.sync_pipeline import SyncBatchResult, SyncPipeline

__all__ = [
    "AuditEvent",
    "METRIC_SCHEMA_VERSION",
    "MemoryAuditSink",
    "ReadonlyStore",
    "build_metric_schema",
    "emit_api_call",
    "get_store",
    "CleanseReject",
    "DataHealthReport",
    "DemoPack",
    "PartnerArBalance",
    "QualityCounters",
    "SqlGuardrailError",
    "SyncBatchResult",
    "SyncPipeline",
    "build_data_health_report",
    "build_demo_pack",
    "cleanse_batch",
    "cleanse_row",
    "compare_to_expected",
    "compute_ar_balances",
    "load_ar_fixture",
    "mask_phone",
    "report_to_json",
    "report_to_markdown",
    "validate_ai_sql",
    "write_demo_pack",
    "yuan_to_fen",
]
