"""工厂工序卡只读清单（必做包 AD）：现场工序状态。

旁路只读；数据来自 fixture / 复制库扩展表，不写原 ERP。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, Mapping

__all__ = [
    "VALID_WO_STATUSES",
    "VALID_STEP_STATUSES",
    "build_work_orders",
    "build_work_orders_from_store",
]

VALID_WO_STATUSES = frozenset({"planned", "in_progress", "done", "hold"})
VALID_STEP_STATUSES = frozenset({"pending", "in_progress", "done", "skip"})


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_step(raw: Mapping[str, Any], *, default_no: int) -> dict[str, Any]:
    status = str(raw.get("status") or "pending")
    if status not in VALID_STEP_STATUSES:
        status = "pending"
    return {
        "step_no": int(raw.get("step_no") or default_no),
        "name": str(raw.get("name") or f"工序{default_no}"),
        "status": status,
        "started_at": raw.get("started_at"),
        "finished_at": raw.get("finished_at"),
        "operator_name": raw.get("operator_name"),
    }


def _normalize_wo(raw: Mapping[str, Any]) -> dict[str, Any] | None:
    wo_no = str(raw.get("wo_no") or "").strip()
    if not wo_no:
        return None
    status = str(raw.get("status") or "planned")
    if status not in VALID_WO_STATUSES:
        status = "planned"
    steps_raw = list(raw.get("steps") or [])
    steps = [_normalize_step(s, default_no=i + 1) for i, s in enumerate(steps_raw)]
    steps.sort(key=lambda s: int(s["step_no"]))
    current = str(raw.get("current_step") or "")
    if not current:
        for s in steps:
            if s["status"] == "in_progress":
                current = s["name"]
                break
        if not current and steps:
            pending = next((s for s in steps if s["status"] == "pending"), None)
            current = (pending or steps[-1])["name"]
    qty_plan = float(raw.get("qty_plan") or 0)
    qty_done = float(raw.get("qty_done") or 0)
    return {
        "wo_id": str(raw.get("wo_id") or wo_no),
        "wo_no": wo_no,
        "product_sku": str(raw.get("product_sku") or ""),
        "product_name": raw.get("product_name"),
        "qty_plan": qty_plan,
        "qty_done": qty_done,
        "qty_remaining": max(0.0, qty_plan - qty_done),
        "status": status,
        "current_step": current,
        "workshop": raw.get("workshop"),
        "biz_date": raw.get("biz_date"),
        "steps": steps,
        "step_count": len(steps),
        "steps_done": sum(1 for s in steps if s["status"] == "done"),
    }


def build_work_orders(
    rows: Iterable[Mapping[str, Any]],
    *,
    status: str | None = None,
    workshop: str | None = None,
    product_sku: str | None = None,
    limit: int = 100,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return factory work-order process cards (read-only)."""
    if status is not None and status not in VALID_WO_STATUSES:
        raise ValueError(
            f"status must be one of {sorted(VALID_WO_STATUSES)}; got {status!r}"
        )
    items: list[dict[str, Any]] = []
    for raw in rows:
        item = _normalize_wo(raw)
        if item is None:
            continue
        if status and item["status"] != status:
            continue
        if workshop and str(item.get("workshop") or "") != workshop:
            continue
        if product_sku and item["product_sku"] != product_sku:
            continue
        items.append(item)
    # in_progress first, then planned, hold, done
    order = {"in_progress": 0, "planned": 1, "hold": 2, "done": 3}
    items.sort(key=lambda i: (order.get(i["status"], 9), i["wo_no"]))
    capped = items[: max(1, min(int(limit), 500))]
    by_status: dict[str, int] = {}
    for i in capped:
        by_status[i["status"]] = by_status.get(i["status"], 0) + 1
    return {
        "report": "factory_work_orders",
        "items": capped,
        "count": len(capped),
        "total_matched": len(items),
        "by_status": by_status,
        "filters": {
            "status": status,
            "workshop": workshop,
            "product_sku": product_sku,
        },
        "generated_at": utc_now_iso(now),
        "note": "工厂工序卡只读清单；旁路只读，不写原 ERP",
        "readonly": True,
    }


def build_work_orders_from_store(
    store: Any,
    *,
    status: str | None = None,
    workshop: str | None = None,
    product_sku: str | None = None,
    limit: int = 100,
    now: datetime | None = None,
) -> dict[str, Any]:
    rows = store.work_orders() if hasattr(store, "work_orders") else []
    payload = build_work_orders(
        rows,
        status=status,
        workshop=workshop,
        product_sku=product_sku,
        limit=limit,
        now=now,
    )
    payload["tenant_id"] = str(getattr(store, "tenant_id", "") or "")
    return payload
