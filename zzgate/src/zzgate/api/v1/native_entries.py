"""POST/GET /api/v1/native/attendance|payroll — 泽众自有录入（HMAC · 包 AE）。

写仅落泽众侧；禁止写原 ERP。
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.services.native_entries import (
    create_attendance,
    create_payroll,
    list_attendance,
    list_payroll,
)

router = APIRouter(prefix="/native", tags=["native-entries"])


class AttendanceBody(BaseModel):
    staff_code: str = Field(..., min_length=1, max_length=64)
    staff_name: str = Field(..., min_length=1, max_length=128)
    biz_date: str = Field(..., description="YYYY-MM-DD")
    status: str = Field(default="present")
    hours: float = Field(default=8.0, ge=0, le=24)
    note: str | None = Field(default=None, max_length=500)
    tenant_id: str | None = Field(default=None)


class PayrollBody(BaseModel):
    staff_code: str = Field(..., min_length=1, max_length=64)
    staff_name: str = Field(..., min_length=1, max_length=128)
    period: str = Field(..., description="YYYY-MM")
    amount_fen: int = Field(..., ge=0)
    currency: str = Field(default="CNY", max_length=8)
    note: str | None = Field(default=None, max_length=500)
    tenant_id: str | None = Field(default=None)


@router.get("/attendance")
def get_attendance(
    request: Request,
    auth: HmacAuth,
    biz_date: str | None = Query(default=None),
    staff_code: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
) -> dict:
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = list_attendance(
        tenant_id=tid,
        biz_date=biz_date,
        staff_code=staff_code,
    )
    payload["tenant_id"] = tid
    return ok_response(request_id=get_request_id(request), data=payload)


@router.post("/attendance")
def post_attendance(
    body: AttendanceBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    tid = (body.tenant_id or str(auth.tenant_id)).strip()
    try:
        payload = create_attendance(
            tenant_id=tid,
            staff_code=body.staff_code,
            staff_name=body.staff_name,
            biz_date=body.biz_date,
            status=body.status,
            hours=body.hours,
            note=body.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)


@router.get("/payroll")
def get_payroll(
    request: Request,
    auth: HmacAuth,
    period: str | None = Query(default=None, description="YYYY-MM"),
    staff_code: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
) -> dict:
    tid = (tenant_id or "").strip() or str(auth.tenant_id)
    payload = list_payroll(
        tenant_id=tid,
        period=period,
        staff_code=staff_code,
    )
    payload["tenant_id"] = tid
    return ok_response(request_id=get_request_id(request), data=payload)


@router.post("/payroll")
def post_payroll(
    body: PayrollBody,
    request: Request,
    auth: HmacAuth,
) -> dict:
    tid = (body.tenant_id or str(auth.tenant_id)).strip()
    try:
        payload = create_payroll(
            tenant_id=tid,
            staff_code=body.staff_code,
            staff_name=body.staff_name,
            period=body.period,
            amount_fen=body.amount_fen,
            currency=body.currency,
            note=body.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ok_response(request_id=get_request_id(request), data=payload)
