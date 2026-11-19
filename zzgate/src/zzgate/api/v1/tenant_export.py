"""租户数据脱敏 CSV zip 导出 API（包 U）。"""

from __future__ import annotations

import base64

from fastapi import APIRouter, Query, Request
from fastapi.responses import Response

from zzgate.api.auth import HmacAuth
from zzgate.api.deps import get_ops_runtime
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.audit import AUDIT_EXPORT_EVENT
from zzgate.services.demo_tenant import build_demo_pack
from zzgate.services.tenant_export import (
    TENANT_EXPORT_ACTION,
    build_tenant_export_zip,
)

router = APIRouter(prefix="/ops/tenant-export", tags=["ops-tenant-export"])


@router.get("", response_model=None)
@router.post("", response_model=None)
def export_tenant_package(
    request: Request,
    _auth: HmacAuth,
    as_attachment: bool = Query(default=False),
    include_quality_issues: bool = Query(default=False),
) -> dict | Response:
    """导出当前演示租户脱敏 CSV zip（旁路只读）。"""
    rt = get_ops_runtime()
    rid = get_request_id(request)
    pack = build_demo_pack(include_quality_issues=include_quality_issues)
    blob, manifest = build_tenant_export_zip(
        pack, include_quality_issues=include_quality_issues
    )

    trail = rt.audit.append(
        event_type=AUDIT_EXPORT_EVENT,
        tenant_id=pack.tenant_id,
        actor="ops",
        request_id=rid,
        resource="tenant.export",
        detail={
            "action": TENANT_EXPORT_ACTION,
            "bytes": len(blob),
            "files": manifest.files,
            "desensitized": True,
        },
    )

    if as_attachment:
        return Response(
            content=blob,
            media_type="application/zip",
            headers={
                "X-Request-ID": rid,
                "X-Tenant-Export-Audit-Id": trail.audit_id,
                "Content-Disposition": 'attachment; filename="tenant-export-desensitized.zip"',
            },
        )

    return ok_response(
        request_id=rid,
        data={
            "manifest": manifest.as_dict(),
            "export_audit_id": trail.audit_id,
            "zip_base64": base64.b64encode(blob).decode("ascii"),
            "zip_bytes": len(blob),
        },
    )
