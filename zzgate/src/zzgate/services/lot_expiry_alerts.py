"""批次 / 效期临期预警只读（必做包 Z）。

口径：
- 有批次行时：按 ``expire_date`` 相对 ``as_of`` 的剩余天数分级
- **无批次数据时返回空列表，不报错**（``items=[]`` / ``count=0``）
- ``status``：``expired`` / ``critical`` / ``warning`` / ``ok``
  （默认只返回临期与过期；``include_ok=true`` 可含未临期）

旁路只读；演示 ``examples/lot_expiry_fixture.json``；无真实密钥。
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable, Literal

LotStatus = Literal["expired", "critical", "warning", "ok"]
VALID_LOT_STATUSES = frozenset({"expired", "critical", "warning", "ok"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "lot_expiry_fixture.json"

DEFAULT_WITHIN_DAYS = 30
DEFAULT_CRITICAL_DAYS = 7


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _fqty(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def load_lot_fixture(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else _DEFAULT_FIXTURE
    if not p.exists():
        return {"lots": [], "as_of_date": None}
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"lot fixture root must be object: {p}")
    return data


def classify_lot_status(
    days_to_expiry: int | None,
    *,
    within_days: int = DEFAULT_WITHIN_DAYS,
    critical_days: int = DEFAULT_CRITICAL_DAYS,
) -> LotStatus:
    if days_to_expiry is None:
        return "ok"
    if days_to_expiry < 0:
        return "expired"
    if days_to_expiry <= critical_days:
        return "critical"
    if days_to_expiry <= within_days:
        return "warning"
    return "ok"


def build_lot_expiry_alerts(
    lots: Iterable[dict[str, Any]] | None,
    *,
    as_of: date | None = None,
    within_days: int = DEFAULT_WITHIN_DAYS,
    critical_days: int = DEFAULT_CRITICAL_DAYS,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    include_ok: bool = False,
    status: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """无批次 / ``lots is None`` / 空列表 → 空结果，不抛错。"""
    if within_days < 0:
        raise ValueError("within_days must be >= 0")
    if critical_days < 0:
        raise ValueError("critical_days must be >= 0")
    if critical_days > within_days:
        raise ValueError("critical_days must be <= within_days")
    if status is not None and status not in VALID_LOT_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_LOT_STATUSES)}"
        )

    effective = as_of or date.today()
    raw_lots = list(lots or [])
    items: list[dict[str, Any]] = []

    for raw in raw_lots:
        if raw.get("deleted_at"):
            continue
        sku = str(raw.get("sku_code") or "").strip()
        if not sku:
            continue
        if sku_code and sku != sku_code:
            continue
        wh = str(raw.get("warehouse_code") or "").strip() or None
        if warehouse_code and wh != warehouse_code:
            continue
        expire = _as_date(raw.get("expire_date") or raw.get("expiry_date"))
        if expire is None:
            continue
        days = (expire - effective).days
        st = classify_lot_status(
            days, within_days=within_days, critical_days=critical_days
        )
        if st == "ok" and not include_ok and status != "ok":
            continue
        if status and st != status:
            continue
        batch_no = str(raw.get("batch_no") or raw.get("lot_no") or "").strip() or None
        items.append(
            {
                "sku_code": sku,
                "sku_name": raw.get("sku_name"),
                "warehouse_code": wh,
                "batch_no": batch_no,
                "expire_date": expire.isoformat(),
                "days_to_expiry": days,
                "qty_on_hand": _fqty(raw.get("qty_on_hand", raw.get("qty"))),
                "status": st,
                "alert_until": (effective + timedelta(days=within_days)).isoformat(),
            }
        )

    items.sort(
        key=lambda r: (
            int(r["days_to_expiry"]),
            str(r.get("sku_code") or ""),
            str(r.get("batch_no") or ""),
        )
    )
    clipped = items[: max(1, min(int(limit), 500))] if items else []
    return {
        "as_of_date": effective.isoformat(),
        "filters": {
            "within_days": within_days,
            "critical_days": critical_days,
            "sku_code": sku_code,
            "warehouse_code": warehouse_code,
            "include_ok": include_ok,
            "status": status,
        },
        "has_lot_data": len(raw_lots) > 0,
        "items": clipped,
        "count": len(clipped),
        "note": (
            "旁路只读；无批次时返回空列表不报错；"
            f"临期窗口 {within_days} 天、危急 {critical_days} 天"
        ),
    }


def build_lot_expiry_alerts_from_fixture(
    path: str | Path | None = None,
    *,
    as_of: date | None = None,
    within_days: int = DEFAULT_WITHIN_DAYS,
    critical_days: int = DEFAULT_CRITICAL_DAYS,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    include_ok: bool = False,
    status: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    data = load_lot_fixture(path)
    effective = as_of or _as_date(data.get("as_of_date"))
    return build_lot_expiry_alerts(
        data.get("lots") or [],
        as_of=effective,
        within_days=within_days,
        critical_days=critical_days,
        sku_code=sku_code,
        warehouse_code=warehouse_code,
        include_ok=include_ok,
        status=status,
        limit=limit,
    )


__all__ = [
    "DEFAULT_CRITICAL_DAYS",
    "DEFAULT_WITHIN_DAYS",
    "VALID_LOT_STATUSES",
    "build_lot_expiry_alerts",
    "build_lot_expiry_alerts_from_fixture",
    "classify_lot_status",
    "load_lot_fixture",
]
