"""API v1 routers."""

from fastapi import APIRouter
from zzgate.api.v1.business import router as business_router
from zzgate.api.v1.alert_silence import router as alert_silence_router
from zzgate.api.v1.ai_guardrails import router as ai_guardrails_router
from zzgate.api.v1.zzworld import router as zzworld_router
from zzgate.api.v1.direct import router as direct_router
from zzgate.api.v1.auto_gate import router as auto_gate_router
from zzgate.api.v1.ap_balance_summary import router as ap_balance_summary_router
from zzgate.api.v1.ar_collection import router as ar_collection_router
from zzgate.api.v1.ar_daycut import router as ar_daycut_router
from zzgate.api.v1.ar_overdue_grades import router as ar_overdue_grades_router
from zzgate.api.v1.audit import router as audit_router
from zzgate.api.v1.balance import router as balance_router
from zzgate.api.v1.biz_daily import router as biz_daily_router
from zzgate.api.v1.biz_daily_pack import router as biz_daily_pack_router
from zzgate.api.v1.boss_daily import router as boss_daily_router
from zzgate.api.v1.boss_health_daily import router as boss_health_daily_router
from zzgate.api.v1.cash_accounts import router as cash_accounts_router
from zzgate.api.v1.kitting_gaps import router as kitting_gaps_router
from zzgate.api.v1.config_drift import router as config_drift_router
from zzgate.api.v1.connectivity_diag import router as connectivity_diag_router
from zzgate.api.v1.copy_coverage import router as copy_coverage_router
from zzgate.api.v1.copy_sample_reconcile import router as copy_sample_reconcile_router
from zzgate.api.v1.credentials import router as credentials_router
from zzgate.api.v1.customer_prices import router as customer_prices_router
from zzgate.api.v1.data_health import router as data_health_router
from zzgate.api.v1.data_quality import router as data_quality_router
from zzgate.api.v1.dead_letters import router as dead_letters_router
from zzgate.api.v1.demo_seed import router as demo_seed_router
from zzgate.api.v1.deprecations import router as deprecations_router
from zzgate.api.v1.env_profiles import router as env_profiles_router
from zzgate.api.v1.error_codes import router as error_codes_router
from zzgate.api.v1.credit_occupation import router as credit_occupation_router
from zzgate.api.v1.finance import router as finance_router
from zzgate.api.v1.fulfillment_queue import router as fulfillment_queue_router
from zzgate.api.v1.health import router as health_router
from zzgate.api.v1.zzcore import router as zzcore_router
from zzgate.api.v1.issue_miner import router as issue_miner_router
from zzgate.api.v1.l1l2_delivery import router as l1l2_delivery_router
from zzgate.api.v1.legacy import router as legacy_router
from zzgate.api.v1.login_probe import router as login_probe_router
from zzgate.api.v1.lot_expiry_alerts import router as lot_expiry_alerts_router
from zzgate.api.v1.m0_checklist import router as m0_checklist_router
from zzgate.api.v1.mapping_wizard import router as mapping_wizard_router
from zzgate.api.v1.meta import router as meta_router
from zzgate.api.v1.metrics import router as metrics_router
from zzgate.api.v1.mobile_home_card import router as mobile_home_card_router
from zzgate.api.v1.monthly_gross_profit import router as monthly_gross_profit_router
from zzgate.api.v1.movements import router as movements_router
from zzgate.api.v1.native_entries import router as native_entries_router
from zzgate.api.v1.nl_query_demo import router as nl_query_demo_router
from zzgate.api.v1.onboarding_health import router as onboarding_health_router
from zzgate.api.v1.ops_report import router as ops_report_router
from zzgate.api.v1.orders import router as orders_router
from zzgate.api.v1.order_linkage import router as order_linkage_router
from zzgate.api.v1.partner_profile import router as partner_profile_router
from zzgate.api.v1.partners import router as partners_router
from zzgate.api.v1.payment_reconcile import router as payment_reconcile_router
from zzgate.api.v1.products import router as products_router
from zzgate.api.v1.purchase_undelivered import router as purchase_undelivered_router
from zzgate.api.v1.quota import router as quota_router
from zzgate.api.v1.readonly_cache import router as readonly_cache_router
from zzgate.api.v1.receipt_variance import router as receipt_variance_router
from zzgate.api.v1.release_checklist import router as release_checklist_router
from zzgate.api.v1.remediation_plan import router as remediation_plan_router
from zzgate.api.v1.remediation_status import router as remediation_status_router
from zzgate.api.v1.request_logs import router as request_logs_router
from zzgate.api.v1.retention_report import router as retention_report_router
from zzgate.api.v1.rollback_handbook import router as rollback_handbook_router
from zzgate.api.v1.sale_preview import router as sale_preview_router
from zzgate.api.v1.sales_rank import router as sales_rank_router
from zzgate.api.v1.sales_returns import router as sales_returns_router
from zzgate.api.v1.schema_diff import router as schema_diff_router
from zzgate.api.v1.scopes import router as scopes_router
from zzgate.api.v1.seat_savings import router as seat_savings_router
from zzgate.api.v1.sla_board import router as sla_board_router
from zzgate.api.v1.staff_sales_rank import router as staff_sales_rank_router
from zzgate.api.v1.stock import router as stock_router
from zzgate.api.v1.stock_low import router as stock_low_router
from zzgate.api.v1.stocktake_variance import router as stocktake_variance_router
from zzgate.api.v1.summary import router as summary_router
from zzgate.api.v1.supervise_accounts import router as supervise_accounts_router
from zzgate.api.v1.supervise_templates import router as supervise_templates_router
from zzgate.api.v1.sync_calendar import router as sync_calendar_router
from zzgate.api.v1.sync_failure_ticket import router as sync_failure_ticket_router
from zzgate.api.v1.sync_ops import router as sync_ops_router
from zzgate.api.v1.sync_status import router as sync_status_router
from zzgate.api.v1.sync_health_daily import router as sync_health_daily_router
from zzgate.api.v1.sync_resume_api import router as sync_resume_api_router
from zzgate.api.v1.sync_watermark import router as sync_watermark_router
from zzgate.api.v1.tenant_export import router as tenant_export_router
from zzgate.api.v1.tenants import router as tenants_router
from zzgate.api.v1.top_selling import router as top_selling_router
from zzgate.api.v1.transfer_in_transit import router as transfer_in_transit_router
from zzgate.api.v1.unified_ops_view import router as unified_ops_view_router
from zzgate.api.v1.usage_daily import router as usage_daily_router
from zzgate.api.v1.webhooks import router as webhooks_router
from zzgate.api.v1.work_orders import router as work_orders_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(business_router)
api_v1_router.include_router(health_router)
# ZZCore router should not have prefix since it defines /api/zzcore/v1/health
# But api_v1_router has prefix /api/v1, so ZZCore routes become /api/v1/zzcore/v1/health
# To fix this, we need to register ZZCore router without prefix
api_v1_router.include_router(zzcore_router)
api_v1_router.include_router(direct_router)
api_v1_router.include_router(legacy_router)
api_v1_router.include_router(metrics_router)
api_v1_router.include_router(data_health_router)
api_v1_router.include_router(data_quality_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(stock_router)
api_v1_router.include_router(transfer_in_transit_router)
api_v1_router.include_router(stocktake_variance_router)
api_v1_router.include_router(lot_expiry_alerts_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(order_linkage_router)
api_v1_router.include_router(partner_profile_router)
api_v1_router.include_router(customer_prices_router)
api_v1_router.include_router(partners_router)
api_v1_router.include_router(balance_router)
api_v1_router.include_router(ap_balance_summary_router)
api_v1_router.include_router(ar_collection_router)
api_v1_router.include_router(ar_overdue_grades_router)
api_v1_router.include_router(ar_daycut_router)
api_v1_router.include_router(finance_router)
api_v1_router.include_router(cash_accounts_router)
api_v1_router.include_router(payment_reconcile_router)
api_v1_router.include_router(credit_occupation_router)
api_v1_router.include_router(monthly_gross_profit_router)
api_v1_router.include_router(purchase_undelivered_router)
api_v1_router.include_router(receipt_variance_router)
api_v1_router.include_router(summary_router)
api_v1_router.include_router(top_selling_router)
api_v1_router.include_router(sales_rank_router)
api_v1_router.include_router(staff_sales_rank_router)
api_v1_router.include_router(sales_returns_router)
api_v1_router.include_router(fulfillment_queue_router)
api_v1_router.include_router(work_orders_router)
api_v1_router.include_router(kitting_gaps_router)
api_v1_router.include_router(mobile_home_card_router)
api_v1_router.include_router(boss_daily_router)
api_v1_router.include_router(supervise_templates_router)
api_v1_router.include_router(movements_router)
api_v1_router.include_router(sale_preview_router)
api_v1_router.include_router(meta_router)
api_v1_router.include_router(deprecations_router)
api_v1_router.include_router(schema_diff_router)
api_v1_router.include_router(error_codes_router)
api_v1_router.include_router(dead_letters_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(request_logs_router)
api_v1_router.include_router(sync_failure_ticket_router)
api_v1_router.include_router(ops_report_router)
api_v1_router.include_router(webhooks_router)
api_v1_router.include_router(stock_low_router)
api_v1_router.include_router(biz_daily_router)
api_v1_router.include_router(biz_daily_pack_router)
api_v1_router.include_router(demo_seed_router)
api_v1_router.include_router(sync_status_router)
api_v1_router.include_router(credentials_router)
api_v1_router.include_router(quota_router)
api_v1_router.include_router(usage_daily_router)
api_v1_router.include_router(onboarding_health_router)
api_v1_router.include_router(seat_savings_router)
api_v1_router.include_router(copy_coverage_router)
api_v1_router.include_router(sync_watermark_router)
api_v1_router.include_router(sync_health_daily_router)
api_v1_router.include_router(sync_resume_api_router)
api_v1_router.include_router(copy_sample_reconcile_router)
api_v1_router.include_router(native_entries_router)
api_v1_router.include_router(unified_ops_view_router)
api_v1_router.include_router(scopes_router)
api_v1_router.include_router(mapping_wizard_router)
api_v1_router.include_router(m0_checklist_router)
api_v1_router.include_router(tenants_router)
api_v1_router.include_router(sync_ops_router)
api_v1_router.include_router(sync_calendar_router)
api_v1_router.include_router(readonly_cache_router)
api_v1_router.include_router(connectivity_diag_router)
api_v1_router.include_router(env_profiles_router)
api_v1_router.include_router(release_checklist_router)
api_v1_router.include_router(boss_health_daily_router)
api_v1_router.include_router(login_probe_router)
api_v1_router.include_router(config_drift_router)
api_v1_router.include_router(alert_silence_router)
api_v1_router.include_router(rollback_handbook_router)
api_v1_router.include_router(tenant_export_router)
api_v1_router.include_router(sla_board_router)
api_v1_router.include_router(retention_report_router)
api_v1_router.include_router(supervise_accounts_router)
api_v1_router.include_router(ai_guardrails_router)
api_v1_router.include_router(zzworld_router)
api_v1_router.include_router(nl_query_demo_router)
api_v1_router.include_router(issue_miner_router)
api_v1_router.include_router(remediation_plan_router)
api_v1_router.include_router(remediation_status_router)
api_v1_router.include_router(auto_gate_router)
api_v1_router.include_router(l1l2_delivery_router)

__all__ = ["api_v1_router"]
