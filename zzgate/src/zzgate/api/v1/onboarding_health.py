"""GET /api/v1/ops/onboarding-health — 租户接入健康检查清单（HMAC · 包 AA）。"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET
from zzgate.services.onboarding_health import (
    build_onboarding_health,
    sync_signals_from_log,
)
from zzgate.services.tenant_provision import get_provision_store

router = APIRouter(prefix="/ops", tags=["ops-onboarding-health"])


@router.get("/onboarding-health")
def onboarding_health(
    request: Request,
    auth: HmacAuth,
    tenant_id: str | None = Query(
        None,
        description="可选；默认当前鉴权租户",
    ),
) -> dict:
    """密钥 / 同步 / webhook 三件套是否就绪。"""
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    rt = get_ops_runtime()
    success, last_ok, last_fail = sync_signals_from_log(rt.sync_log.records, tenant_id=tid)

    provisioned = False
    has_hmac_slot = False
    for tenant in get_provision_store().list_tenants():
        if str(tenant.tenant_id) == str(tid):
            provisioned = True
            has_hmac_slot = bool(tenant.hmac_ciphertext)
            break

    # 演示钥对任意租户可测；生产应只认开通槽
    has_demo = bool(DEMO_API_KEY) and bool(DEMO_API_SECRET)

    report = build_onboarding_health(
        tenant_id=tid,
        has_demo_pair=has_demo,
        provisioned=provisioned,
        has_encrypted_hmac_slot=has_hmac_slot,
        sync_success_count=success,
        last_ok_at=last_ok,
        last_fail_reason=last_fail,
        webhook_endpoints=rt.webhooks.list_endpoints(tenant_id=tid),
    )
    return ok_response(request_id=get_request_id(request), data=report.as_dict())
