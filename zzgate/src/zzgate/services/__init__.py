"""Domain services (health, sync, cleanse, ar aging, readonly, webhook, audit, ops, …)."""

from zzgate.services.ar_aging import (
    PartnerArBalance,
    compare_to_expected,
    compute_ar_balances,
    load_ar_fixture,
    mask_phone,
)
from zzgate.services.ar_collection import (
    build_collection_from_ar_fixture,
    filter_collection,
)
from zzgate.services.ar_overdue_grades import (
    VALID_GRADES,
    build_overdue_grades_from_fixture,
    classify_grade,
)
from zzgate.services.credit_occupation import (
    DEFAULT_NEAR_LIMIT_BPS,
    VALID_CREDIT_STATUSES,
    build_credit_occupation_from_fixture,
    classify_credit_status,
)
from zzgate.services.doc_attachments import (
    attachments_from_order,
    list_attachment_index,
    sanitize_attachment_meta,
)
from zzgate.services.monthly_gross_profit import (
    build_monthly_gross_profit,
    build_monthly_gross_profit_from_store,
)
from zzgate.services.payment_reconcile import (
    VALID_STATUSES as PAYMENT_RECONCILE_STATUSES,
    build_payment_reconcile_from_fixture,
    classify_reconcile_status,
)
from zzgate.services.stock_turnover import build_stock_turnover
from zzgate.services.sales_rank import build_sales_rank
from zzgate.services.sales_returns import build_sales_returns, summarize_returns
from zzgate.services.partner_profile import (
    build_partner_profile,
    build_partner_profiles,
    profile_from_partner,
)
from zzgate.services.fulfillment_queue import (
    VALID_QUEUE_KINDS,
    build_fulfillment_queue,
    classify_fulfillment,
)
from zzgate.services.customer_prices import build_customer_prices
from zzgate.services.stocktake_variance import (
    VALID_STOCKTAKE_STATUSES,
    build_stocktake_variance,
    build_stocktake_variance_from_fixture,
    classify_stocktake_status,
)
from zzgate.services.lot_expiry_alerts import (
    DEFAULT_CRITICAL_DAYS,
    DEFAULT_WITHIN_DAYS,
    VALID_LOT_STATUSES,
    build_lot_expiry_alerts,
    build_lot_expiry_alerts_from_fixture,
    classify_lot_status,
)
from zzgate.services.safety_stock_gaps import (
    annotate_safety_qty,
    build_safety_stock_gaps,
)
from zzgate.services.available_stock import (
    build_available_stock_estimate,
    estimate_sellable_row,
)
from zzgate.services.ar_daycut import (
    ArDaycutFreezeResult,
    ArDaycutSnapshot,
    MemoryArDaycutStore,
    freeze_ar_daycut,
    freeze_ar_daycut_from_fixture,
    get_ar_daycut_store,
    recall_ar_daycut,
    reset_ar_daycut_store,
)
from zzgate.services.stock_summary import summarize_stock_by_sku
from zzgate.services.audit import (
    AUDIT_EVENT_TYPES,
    AuditEvent,
    MemoryAuditSink,
    MemoryAuditStore,
    emit_api_call,
    export_audit,
)
from zzgate.services.backup_drill import BackupDrillReport, run_backup_restore_drill
from zzgate.services.boss_health_daily import (
    BOSS_HEALTH_DAILY_VERSION,
    BossHealthDaily,
    build_boss_health_daily,
    render_boss_paragraph,
)
from zzgate.services.cleanse import (
    CleanseReject,
    QualityCounters,
    cleanse_batch,
    cleanse_row,
    yuan_to_fen,
)
from zzgate.services.connectivity_diag import (
    ConnectivityCheck,
    ConnectivityDiagReport,
    run_connectivity_diag,
)
from zzgate.services.readonly_cache import (
    CacheReadResult,
    CacheSnapshot,
    ReadonlySnapshotCache,
    SourceOfflineError,
    SourceTimeoutError,
    get_readonly_cache,
    reset_readonly_cache,
)
from zzgate.services.sync_window_calendar import (
    SKIP_REASONS,
    SyncWindowCalendar,
    SyncWindowDay,
    build_sync_window_calendar,
    record_skip,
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
from zzgate.services.m0_checklist import (
    M0_CHECKLIST_VERSION,
    M0_ITEMS,
    M0ChecklistReport,
    build_m0_checklist_report,
)
from zzgate.services.mapping_wizard import (
    MappingWizardReport,
    run_mapping_wizard,
    validate_mapping_against_probe,
)
from zzgate.services.l1l2_delivery import (
    L1L2_DELIVERY_VERSION,
    SEVEN_DECISIONS,
    build_l1l2_delivery,
    run_l1l2_demo,
)
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION, build_metric_schema
from zzgate.services.metrics import (
    MetricsRegistry,
    get_metrics_registry,
    reset_metrics_registry,
)
from zzgate.services.demo_playbook import (
    PLAYBOOK_STEPS,
    PLAYBOOK_VERSION,
    DemoPlaybookResult,
    run_demo_playbook,
)
from zzgate.services.request_log import (
    MemoryRequestLogStore,
    RequestLogRecord,
    export_request_logs,
    get_request_log_store,
    reset_request_log_store,
)
from zzgate.services.schema_diff import (
    SchemaDiffReport,
    diff_against_current,
    diff_metric_schemas,
)
from zzgate.services.sync_failure_ticket import (
    SyncFailureTicket,
    build_sync_failure_ticket,
)
from zzgate.services.retention_cleanup import (
    DEFAULT_AUDIT_RETENTION_DAYS,
    DEFAULT_DEAD_LETTER_RETENTION_DAYS,
    RetentionCleanupReport,
    RetentionSettings,
    run_retention_cleanup,
)
from zzgate.services.retention_report import (
    RETENTION_REPORT_VERSION,
    RetentionPolicyExecutionReport,
    build_retention_policy_report,
)
from zzgate.services.sla_board import (
    DEFAULT_API_AVAILABILITY_TARGET,
    DEFAULT_SYNC_LAG_SLA_SECONDS,
    SlaBoard,
    SlaThresholds,
    build_sla_board,
)
from zzgate.services.tenant_export import (
    TENANT_EXPORT_ACTION,
    TenantExportManifest,
    build_tenant_export_zip,
    write_tenant_export_zip,
)
from zzgate.services.biz_daily import (
    DEFAULT_BIZ_DAILY_CRON,
    BizDailyReport,
    BizDailyScheduler,
    BizDailySettings,
    build_and_push_biz_daily,
    build_biz_daily_report,
    load_biz_daily_settings,
    push_biz_daily,
)
from zzgate.services.ops_report import (
    DEFAULT_THRESHOLDS,
    DailyOpsReport,
    OpsThresholds,
    build_daily_report,
    write_report,
)
from zzgate.services.quota_board import build_quota_board
from zzgate.services.openapi_export import build_openapi_dict, export_openapi_json
from zzgate.services.release_checklist import (
    RELEASE_CHECKLIST_VERSION,
    ReleaseChecklistReport,
    run_release_checklist,
)
from zzgate.services.readonly_data import ReadonlyStore, get_store
from zzgate.services.soft_delete import (
    TombstoneReconcileResult,
    apply_row_tombstones,
    reconcile_doc_tombstones,
)
from zzgate.services.sql_guardrail import SqlGuardrailError, validate_ai_sql
from zzgate.services.daily_sync import DailyDocSyncRunner, DailySyncResult, run_daily_sync_once
from zzgate.services.stock_low import (
    DEFAULT_SAFETY_QTY,
    find_low_stock,
    scan_and_push,
    scan_low_stock,
)
from zzgate.services.sync_dry_run import SyncDryRunResult, run_sync_dry_run
from zzgate.services.sync_idempotent_lock import (
    SyncIdempotentLock,
    SyncLockAlreadyDoneError,
    SyncLockBusyError,
    SyncWindowLock,
    get_sync_idempotent_lock,
    reset_sync_idempotent_lock,
    window_id_for,
)
from zzgate.services.sync_pipeline import SyncBatchResult, SyncPipeline
from zzgate.services.sync_reconcile import (
    SyncReconcileReport,
    build_sync_reconcile_report,
)
from zzgate.services.sync_resume import (
    DEFAULT_SYNC_ENTITIES,
    SyncResumeCheckpoint,
    SyncResumeResult,
    get_resume_checkpoint,
    reset_resume_store,
    run_sync_with_resume,
)
from zzgate.services.sync_sample_compare import (
    SyncSampleCompareReport,
    build_sync_sample_compare,
)
from zzgate.services.sync_status import SyncStatusBoard, build_sync_status_board
from zzgate.services.sync_watermark_health import (
    SyncWatermarkHealth,
    build_sync_watermark_health,
    score_from_signals,
    traffic_light,
)
from zzgate.services.tenant_provision import (
    ProvisionResult,
    provision_tenant,
    reset_provision_store,
)
from zzgate.services.yesterday_doc_check import (
    YesterdayDocCheckReport,
    biz_yesterday,
    build_yesterday_doc_check,
)
from zzgate.services.webhook import (
    WEBHOOK_EVENTS,
    WEBHOOK_MAX_ATTEMPTS,
    WEBHOOK_PAUSE_AFTER_FAILURES,
    WebhookDispatcher,
    WebhookEndpoint,
    backoff_seconds,
    sign_payload,
    verify_webhook_signature,
)

__all__ = [
    "AUDIT_EVENT_TYPES",
    "ArDaycutFreezeResult",
    "ArDaycutSnapshot",
    "AuditEvent",
    "BOSS_HEALTH_DAILY_VERSION",
    "BackupDrillReport",
    "BizDailyReport",
    "BizDailyScheduler",
    "BizDailySettings",
    "BossHealthDaily",
    "CacheReadResult",
    "CacheSnapshot",
    "CleanseReject",
    "ConnectivityCheck",
    "ConnectivityDiagReport",
    "DEFAULT_BIZ_DAILY_CRON",
    "DEFAULT_NEAR_LIMIT_BPS",
    "DEFAULT_SAFETY_QTY",
    "DEFAULT_THRESHOLDS",
    "DEFAULT_SYNC_ENTITIES",
    "DailyDocSyncRunner",
    "DailyOpsReport",
    "DailySyncResult",
    "DataHealthReport",
    "DemoPack",
    "DemoPlaybookResult",
    "M0_CHECKLIST_VERSION",
    "M0_ITEMS",
    "M0ChecklistReport",
    "DEFAULT_API_AVAILABILITY_TARGET",
    "DEFAULT_AUDIT_RETENTION_DAYS",
    "DEFAULT_DEAD_LETTER_RETENTION_DAYS",
    "DEFAULT_SYNC_LAG_SLA_SECONDS",
    "L1L2_DELIVERY_VERSION",
    "METRIC_SCHEMA_VERSION",
    "RETENTION_REPORT_VERSION",
    "SEVEN_DECISIONS",
    "build_l1l2_delivery",
    "run_l1l2_demo",
    "TENANT_EXPORT_ACTION",
    "MappingWizardReport",
    "MemoryArDaycutStore",
    "MemoryAuditSink",
    "MemoryAuditStore",
    "MemoryRequestLogStore",
    "MetricsRegistry",
    "OpsThresholds",
    "PLAYBOOK_STEPS",
    "PLAYBOOK_VERSION",
    "PartnerArBalance",
    "ProvisionResult",
    "QualityCounters",
    "RELEASE_CHECKLIST_VERSION",
    "ReadonlySnapshotCache",
    "ReadonlyStore",
    "ReleaseChecklistReport",
    "RequestLogRecord",
    "RetentionCleanupReport",
    "RetentionPolicyExecutionReport",
    "RetentionSettings",
    "SKIP_REASONS",
    "SlaBoard",
    "SlaThresholds",
    "TenantExportManifest",
    "SchemaDiffReport",
    "SourceOfflineError",
    "SourceTimeoutError",
    "SqlGuardrailError",
    "SyncBatchResult",
    "SyncDryRunResult",
    "SyncFailureTicket",
    "SyncIdempotentLock",
    "SyncLockAlreadyDoneError",
    "SyncLockBusyError",
    "SyncPipeline",
    "SyncReconcileReport",
    "SyncResumeCheckpoint",
    "SyncResumeResult",
    "SyncSampleCompareReport",
    "SyncStatusBoard",
    "SyncWatermarkHealth",
    "SyncWindowCalendar",
    "SyncWindowDay",
    "SyncWindowLock",
    "TombstoneReconcileResult",
    "PAYMENT_RECONCILE_STATUSES",
    "VALID_CREDIT_STATUSES",
    "VALID_GRADES",
    "WEBHOOK_EVENTS",
    "WEBHOOK_MAX_ATTEMPTS",
    "WEBHOOK_PAUSE_AFTER_FAILURES",
    "WebhookDispatcher",
    "WebhookEndpoint",
    "YesterdayDocCheckReport",
    "apply_row_tombstones",
    "attachments_from_order",
    "backoff_seconds",
    "biz_yesterday",
    "build_and_push_biz_daily",
    "build_biz_daily_report",
    "build_boss_health_daily",
    "build_collection_from_ar_fixture",
    "build_credit_occupation_from_fixture",
    "build_daily_report",
    "build_data_health_report",
    "build_demo_pack",
    "build_m0_checklist_report",
    "build_metric_schema",
    "build_monthly_gross_profit",
    "build_monthly_gross_profit_from_store",
    "build_openapi_dict",
    "build_overdue_grades_from_fixture",
    "build_payment_reconcile_from_fixture",
    "build_quota_board",
    "build_retention_policy_report",
    "build_sla_board",
    "build_stock_turnover",
    "build_sales_rank",
    "build_sales_returns",
    "summarize_returns",
    "build_partner_profile",
    "build_partner_profiles",
    "profile_from_partner",
    "VALID_QUEUE_KINDS",
    "build_fulfillment_queue",
    "classify_fulfillment",
    "build_customer_prices",
    "VALID_STOCKTAKE_STATUSES",
    "build_stocktake_variance",
    "build_stocktake_variance_from_fixture",
    "classify_stocktake_status",
    "DEFAULT_CRITICAL_DAYS",
    "DEFAULT_WITHIN_DAYS",
    "VALID_LOT_STATUSES",
    "build_lot_expiry_alerts",
    "build_lot_expiry_alerts_from_fixture",
    "classify_lot_status",

    "build_safety_stock_gaps",
    "annotate_safety_qty",
    "build_available_stock_estimate",
    "estimate_sellable_row",
    "build_sync_failure_ticket",
    "build_tenant_export_zip",
    "build_sync_reconcile_report",
    "build_sync_sample_compare",
    "build_sync_status_board",
    "build_sync_watermark_health",
    "build_sync_window_calendar",
    "build_yesterday_doc_check",
    "classify_credit_status",
    "classify_grade",
    "classify_reconcile_status",
    "cleanse_batch",
    "cleanse_row",
    "compare_to_expected",
    "compute_ar_balances",
    "diff_against_current",
    "diff_metric_schemas",
    "emit_api_call",
    "export_audit",
    "export_openapi_json",
    "export_request_logs",
    "filter_collection",
    "find_low_stock",
    "freeze_ar_daycut",
    "freeze_ar_daycut_from_fixture",
    "get_ar_daycut_store",
    "get_metrics_registry",
    "get_readonly_cache",
    "get_request_log_store",
    "get_resume_checkpoint",
    "get_store",
    "get_sync_idempotent_lock",
    "list_attachment_index",
    "load_ar_fixture",
    "load_biz_daily_settings",
    "mask_phone",
    "provision_tenant",
    "push_biz_daily",
    "recall_ar_daycut",
    "reconcile_doc_tombstones",
    "record_skip",
    "render_boss_paragraph",
    "report_to_json",
    "report_to_markdown",
    "reset_ar_daycut_store",
    "reset_metrics_registry",
    "reset_provision_store",
    "reset_readonly_cache",
    "reset_request_log_store",
    "reset_resume_store",
    "reset_sync_idempotent_lock",
    "run_backup_restore_drill",
    "run_connectivity_diag",
    "run_daily_sync_once",
    "run_demo_playbook",
    "run_mapping_wizard",
    "run_release_checklist",
    "run_retention_cleanup",
    "run_sync_dry_run",
    "run_sync_with_resume",
    "sanitize_attachment_meta",
    "scan_and_push",
    "scan_low_stock",
    "score_from_signals",
    "sign_payload",
    "summarize_stock_by_sku",
    "traffic_light",
    "validate_ai_sql",
    "validate_mapping_against_probe",
    "verify_webhook_signature",
    "window_id_for",
    "write_demo_pack",
    "write_report",
    "write_tenant_export_zip",
    "yuan_to_fen",
]
