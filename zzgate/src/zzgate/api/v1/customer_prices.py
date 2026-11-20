"""GET /api/v1/partners/price-list — 客户价目/最近成交价只读（HMAC · 包 Z）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.customer_prices import build_customer_prices
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["customer-prices"])


@router.get("/partners/price-list")
def list_customer_prices(
    request: Request,
    _auth: HmacAuth,
    partner_code: str | None = Query(None),
    sku_code: str | None = Query(None),
    only_with_deal: bool = Query(
        False,
        description="仅返回有最近成交价的客户×SKU",
    ),
    limit: int = Query(200, ge=1, le=500),
    include_deleted: bool = Query(False),
) -> dict:
    store = get_store()
    payload = build_customer_prices(
        products=store.products(limit=500),
        orders=store.orders(limit=500, include_deleted=include_deleted),
        price_lists=store.price_lists(),
        partners=store.partners(limit=500),
        partner_code=partner_code,
        sku_code=sku_code,
        only_with_deal=only_with_deal,
        limit=limit,
    )
    payload["tenant_id"] = str(store.tenant_id)
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/partners/{partner_ref}/price-list")
def get_partner_price_list(
    request: Request,
    _auth: HmacAuth,
    partner_ref: str,
    sku_code: str | None = Query(None),
    only_with_deal: bool = Query(False),
    limit: int = Query(200, ge=1, le=500),
    include_deleted: bool = Query(False),
) -> dict:
    store = get_store()
    partners = store.partners(limit=500)
    hit = next(
        (
            p
            for p in partners
            if str(p.get("partner_code") or "") == partner_ref
            or str(p.get("partner_id") or "") == partner_ref
        ),
        None,
    )
    if hit is None:
        raise HTTPException(status_code=404, detail=f"partner not found: {partner_ref}")
    code = str(hit.get("partner_code") or partner_ref)
    payload = build_customer_prices(
        products=store.products(limit=500),
        orders=store.orders(limit=500, include_deleted=include_deleted),
        price_lists=store.price_lists(),
        partners=partners,
        partner_code=code,
        sku_code=sku_code,
        only_with_deal=only_with_deal,
        limit=limit,
    )
    payload["tenant_id"] = str(store.tenant_id)
    payload["partner"] = {
        "partner_code": code,
        "name": hit.get("name"),
        "partner_role": hit.get("partner_role"),
    }
    return ok_response(request_id=get_request_id(request), data=payload)
