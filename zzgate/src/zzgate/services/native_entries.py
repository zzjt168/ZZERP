"""泽众自有录入：考勤 · 薪资（必做包 AE · 精髓 #2）。

非 ERP 业务直接写入泽众侧进程内存；**禁止写原 ERP**。
金额以分为单位；时间为 UTC ISO8601。无真实密钥。
"""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from threading import Lock
from typing import Any

__all__ = [
    "ATTENDANCE_STATUSES",
    "AttendanceEntry",
    "NativeEntryStore",
    "PayrollEntry",
    "create_attendance",
    "create_payroll",
    "get_native_store",
    "list_attendance",
    "list_payroll",
    "reset_native_store",
    "set_native_store",
]

ATTENDANCE_STATUSES: frozenset[str] = frozenset(
    {"present", "absent", "leave", "late", "half_day"}
)

_STAFF_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")


def _utc_iso(ts: float | None = None) -> str:
    when = datetime.fromtimestamp(ts or time.time(), tz=timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_biz_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "").strip()
    if not text:
        raise ValueError("biz_date is required (YYYY-MM-DD)")
    return date.fromisoformat(text[:10]).isoformat()


@dataclass
class AttendanceEntry:
    entry_id: str
    tenant_id: str
    staff_code: str
    staff_name: str
    biz_date: str
    status: str
    hours: float = 8.0
    note: str = ""
    source: str = "zezong_native"
    created_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "tenant_id": self.tenant_id,
            "kind": "attendance",
            "staff_code": self.staff_code,
            "staff_name": self.staff_name,
            "biz_date": self.biz_date,
            "status": self.status,
            "hours": self.hours,
            "note": self.note,
            "source": self.source,
            "writes_source_erp": False,
            "created_at": _utc_iso(self.created_at),
        }


@dataclass
class PayrollEntry:
    entry_id: str
    tenant_id: str
    staff_code: str
    staff_name: str
    period: str  # YYYY-MM
    amount_fen: int
    currency: str = "CNY"
    note: str = ""
    source: str = "zezong_native"
    created_at: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "tenant_id": self.tenant_id,
            "kind": "payroll",
            "staff_code": self.staff_code,
            "staff_name": self.staff_name,
            "period": self.period,
            "biz_date": f"{self.period}-01",
            "amount_fen": self.amount_fen,
            "currency": self.currency,
            "note": self.note,
            "source": self.source,
            "writes_source_erp": False,
            "created_at": _utc_iso(self.created_at),
        }


@dataclass
class NativeEntryStore:
    """进程内泽众自有录入库（考勤 / 薪资）。"""

    attendance: list[AttendanceEntry] = field(default_factory=list)
    payroll: list[PayrollEntry] = field(default_factory=list)
    _lock: Lock = field(default_factory=Lock, repr=False)

    def add_attendance(self, entry: AttendanceEntry) -> AttendanceEntry:
        with self._lock:
            self.attendance.append(entry)
            return entry

    def add_payroll(self, entry: PayrollEntry) -> PayrollEntry:
        with self._lock:
            self.payroll.append(entry)
            return entry

    def list_attendance(
        self,
        *,
        tenant_id: str | None = None,
        biz_date: str | None = None,
        staff_code: str | None = None,
    ) -> list[AttendanceEntry]:
        with self._lock:
            rows = list(self.attendance)
        if tenant_id:
            tid = str(tenant_id)
            rows = [r for r in rows if r.tenant_id == tid]
        if biz_date:
            d = _as_biz_date(biz_date)
            rows = [r for r in rows if r.biz_date == d]
        if staff_code:
            code = staff_code.strip()
            rows = [r for r in rows if r.staff_code == code]
        rows.sort(key=lambda r: (r.biz_date, r.staff_code, r.entry_id))
        return rows

    def list_payroll(
        self,
        *,
        tenant_id: str | None = None,
        period: str | None = None,
        staff_code: str | None = None,
    ) -> list[PayrollEntry]:
        with self._lock:
            rows = list(self.payroll)
        if tenant_id:
            tid = str(tenant_id)
            rows = [r for r in rows if r.tenant_id == tid]
        if period:
            p = str(period).strip()[:7]
            rows = [r for r in rows if r.period == p]
        if staff_code:
            code = staff_code.strip()
            rows = [r for r in rows if r.staff_code == code]
        rows.sort(key=lambda r: (r.period, r.staff_code, r.entry_id))
        return rows

    def clear(self) -> None:
        with self._lock:
            self.attendance.clear()
            self.payroll.clear()


_STORE: NativeEntryStore | None = None
_STORE_LOCK = Lock()


def get_native_store() -> NativeEntryStore:
    global _STORE
    with _STORE_LOCK:
        if _STORE is None:
            _STORE = NativeEntryStore()
        return _STORE


def set_native_store(store: NativeEntryStore | None) -> None:
    global _STORE
    with _STORE_LOCK:
        _STORE = store


def reset_native_store() -> NativeEntryStore:
    store = NativeEntryStore()
    set_native_store(store)
    return store


def _validate_staff(staff_code: str, staff_name: str) -> tuple[str, str]:
    code = (staff_code or "").strip()
    if not _STAFF_RE.match(code):
        raise ValueError("staff_code must be 1..64 chars [A-Za-z0-9_.-]")
    name = (staff_name or code).strip() or code
    if len(name) > 128:
        raise ValueError("staff_name too long")
    return code, name


def create_attendance(
    *,
    tenant_id: str,
    staff_code: str,
    staff_name: str,
    biz_date: str | date,
    status: str = "present",
    hours: float = 8.0,
    note: str | None = None,
    entry_id: str | None = None,
    store: NativeEntryStore | None = None,
) -> dict[str, Any]:
    tid = str(tenant_id or "").strip()
    if not tid:
        raise ValueError("tenant_id is required")
    code, name = _validate_staff(staff_code, staff_name)
    st = (status or "present").strip().lower()
    if st not in ATTENDANCE_STATUSES:
        raise ValueError(
            f"status must be one of {sorted(ATTENDANCE_STATUSES)}; got {status!r}"
        )
    hrs = float(hours)
    if hrs < 0 or hrs > 24:
        raise ValueError("hours must be between 0 and 24")
    entry = AttendanceEntry(
        entry_id=entry_id or f"att_{uuid.uuid4().hex[:12]}",
        tenant_id=tid,
        staff_code=code,
        staff_name=name,
        biz_date=_as_biz_date(biz_date),
        status=st,
        hours=hrs,
        note=(note or "").strip(),
    )
    (store or get_native_store()).add_attendance(entry)
    return {
        "entry": entry.as_dict(),
        "writes_source_erp": False,
        "source": "zezong_native",
        "note": "泽众自有考勤录入；不写原 ERP",
    }


def list_attendance(
    *,
    tenant_id: str | None = None,
    biz_date: str | None = None,
    staff_code: str | None = None,
    store: NativeEntryStore | None = None,
) -> dict[str, Any]:
    rows = (store or get_native_store()).list_attendance(
        tenant_id=tenant_id,
        biz_date=biz_date,
        staff_code=staff_code,
    )
    return {
        "report": "native_attendance",
        "count": len(rows),
        "items": [r.as_dict() for r in rows],
        "writes_source_erp": False,
        "source": "zezong_native",
    }


def create_payroll(
    *,
    tenant_id: str,
    staff_code: str,
    staff_name: str,
    period: str,
    amount_fen: int,
    currency: str = "CNY",
    note: str | None = None,
    entry_id: str | None = None,
    store: NativeEntryStore | None = None,
) -> dict[str, Any]:
    tid = str(tenant_id or "").strip()
    if not tid:
        raise ValueError("tenant_id is required")
    code, name = _validate_staff(staff_code, staff_name)
    per = str(period or "").strip()
    if len(per) < 7:
        raise ValueError("period must be YYYY-MM")
    per = per[:7]
    # validate month
    date.fromisoformat(f"{per}-01")
    amt = int(amount_fen)
    if amt < 0:
        raise ValueError("amount_fen must be >= 0")
    entry = PayrollEntry(
        entry_id=entry_id or f"pay_{uuid.uuid4().hex[:12]}",
        tenant_id=tid,
        staff_code=code,
        staff_name=name,
        period=per,
        amount_fen=amt,
        currency=(currency or "CNY").strip().upper()[:8] or "CNY",
        note=(note or "").strip(),
    )
    (store or get_native_store()).add_payroll(entry)
    return {
        "entry": entry.as_dict(),
        "writes_source_erp": False,
        "source": "zezong_native",
        "note": "泽众自有薪资录入；不写原 ERP",
    }


def list_payroll(
    *,
    tenant_id: str | None = None,
    period: str | None = None,
    staff_code: str | None = None,
    store: NativeEntryStore | None = None,
) -> dict[str, Any]:
    rows = (store or get_native_store()).list_payroll(
        tenant_id=tenant_id,
        period=period,
        staff_code=staff_code,
    )
    return {
        "report": "native_payroll",
        "count": len(rows),
        "items": [r.as_dict() for r in rows],
        "writes_source_erp": False,
        "source": "zezong_native",
        "total_amount_fen": sum(r.amount_fen for r in rows),
    }
