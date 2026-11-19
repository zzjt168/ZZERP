"""GET /api/v1/partners/profiles · /partners/{ref}/profile — 联系人/收货地址（HMAC · 包 W）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.partner_profile import (
    build_partner_profile,
    build_partner_profiles,
)
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["partner-profile"])


@router.get("/partners/profiles")
def list_partner_profiles(
    request: Request,
    _auth: HmacAuth,
    partner_code: str | None = Query(None),
    role: str = Query("customer", description="customer|supplier|both"),
    include_suppliers: bool = Query(False, description="为 true 时含供应商"),
    q: str | None = Query(None, description="按编码/名称模糊"),
    limit: int = Query(100, ge=1, le=500),
) -> dict:
    store = get_store()
    payload = build_partner_profiles(
        store.partners(limit=500),
        partner_code=partner_code,
        role=role,
        include_suppliers=include_suppliers,
        q=q,
        limit=limit,
    )
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/partners/{partner_ref}/profile")
def get_partner_profile(
    request: Request,
    _auth: HmacAuth,
    partner_ref: str,
) -> dict:
    """客户档案详情：联系人 + 收货地址（``partner_ref`` = code 或 id）。"""
    store = get_store()
    profile = build_partner_profile(store.partners(limit=500), partner_ref)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"partner not found: {partner_ref}")
    return ok_response(
        request_id=get_request_id(request),
        data={"profile": profile, "tenant_id": str(store.tenant_id)},
    )
