"""GET /api/v1/data-health — 租户数据健康报告（脱敏 JSON / Markdown）。

``/data-health`` 免鉴权（交付演示，内存样例包）。
``/data-health/auth`` 需 HMAC；按凭证租户返回报告。
"""

from __future__ import annotations

from fastapi import APIRouter, Query, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.demo_credentials import DEMO_TENANT_CODE
from zzgate.services.data_health import build_data_health_report, report_to_markdown
from zzgate.services.demo_tenant import DemoPack, build_demo_pack
from zzgate.services.readonly_data import get_store

router = APIRouter(tags=["data-health"])


def _snapshot_from_store() -> DemoPack:
    store = get_store()
    meta = getattr(store, "_data", {}).get("_meta") or {}
    products = store.products(limit=500)
    partners = store.partners(limit=500)
    orders = store.orders(limit=500)
    stock = store.stock()
    docs = [
        {
            "doc_no": o.get("doc_no"),
            "doc_type": o.get("doc_type"),
            "biz_date": o.get("biz_date"),
            "partner_code": o.get("partner_code"),
            "status": o.get("status"),
        }
        for o in orders
    ]
    lines = []
    for o in orders:
        for ln in o.get("lines") or []:
            lines.append(
                {
                    "doc_no": o.get("doc_no"),
                    "sku_code": ln.get("sku_code"),
                    "qty": ln.get("qty"),
                    "line_no": ln.get("line_no"),
                }
            )
    return DemoPack(
        tenant_id=str(store.tenant_id),
        tenant_code=str(meta.get("tenant_code") or DEMO_TENANT_CODE),
        tenant_name=str(meta.get("tenant_code") or DEMO_TENANT_CODE),
        products=products,
        partners=partners,
        docs=docs,
        lines=lines,
        stock=stock,
    )


def _build_payload(
    *,
    request: Request,
    format: str,
    tenant_code: str,
    snapshot: DemoPack,
) -> dict:
    report = build_data_health_report(
        tenant_code=tenant_code,
        products=snapshot.products,
        partners=snapshot.partners,
        docs=snapshot.docs,
        lines=snapshot.lines,
        stock=snapshot.stock,
        dead_letters=snapshot.dead_letters,
        quality=snapshot.quality,
    )
    if format == "markdown":
        data = {"format": "markdown", "markdown": report_to_markdown(report)}
    else:
        data = {"format": "json", "report": report.as_dict()}
    return ok_response(request_id=get_request_id(request), data=data)


@router.get("/data-health")
def data_health(
    request: Request,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    """免鉴权演示报告（内存样例包，含故意质量问题；无真实客户数据）。"""
    snapshot = build_demo_pack(include_quality_issues=True)
    return _build_payload(
        request=request,
        format=format,
        tenant_code=snapshot.tenant_code,
        snapshot=snapshot,
    )


@router.get("/data-health/auth")
def data_health_auth(
    request: Request,
    _auth: HmacAuth,
    format: str = Query(default="json", pattern="^(json|markdown)$"),
) -> dict:
    """需 HMAC；按当前租户只读 store 评分（跨租户数据不可见）。"""
    snapshot = _snapshot_from_store()
    return _build_payload(
        request=request,
        format=format,
        tenant_code=snapshot.tenant_code or _auth.tenant_code,
        snapshot=snapshot,
    )
