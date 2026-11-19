"""库存低于安全线 → 触发 Webhook ``stock.low``（可测、无真实密钥）。

确定性口径与 ``zz.v_ai_stock_low`` / ``STOCK_LOW_SELECT_SQL`` 一致：
``qty_on_hand < safety_qty``。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence

from zzgate.services.webhook import DeliveryRecord, WebhookDispatcher

# 与 db/sql/008_alerts_biz_daily.sql 视图同源（可审、可单测）
STOCK_LOW_SELECT_SQL = """
SELECT
    tenant_id,
    sku_code,
    warehouse_code,
    qty_on_hand,
    qty_available,
    safety_qty,
    (safety_qty - qty_on_hand) AS qty_short,
    unit_cost_fen,
    as_of_ts
FROM zz.v_ai_stock_low
WHERE tenant_id = :tenant_id
ORDER BY qty_short DESC, sku_code, warehouse_code
""".strip()

DEFAULT_SAFETY_QTY = 50.0


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class StockSafetyRow:
    sku_code: str
    warehouse_code: str
    qty_on_hand: float
    safety_qty: float
    qty_available: float | None = None
    unit_cost_fen: int = 0
    product_id: str | None = None

    @property
    def qty_short(self) -> float:
        return float(self.safety_qty) - float(self.qty_on_hand)

    @property
    def is_low(self) -> bool:
        return float(self.qty_on_hand) < float(self.safety_qty)

    def as_payload(self) -> dict[str, Any]:
        return {
            "sku_code": self.sku_code,
            "warehouse_code": self.warehouse_code,
            "qty_on_hand": float(self.qty_on_hand),
            "qty_available": (
                None if self.qty_available is None else float(self.qty_available)
            ),
            "safety_qty": float(self.safety_qty),
            "qty_short": float(self.qty_short),
            "unit_cost_fen": int(self.unit_cost_fen),
            "product_id": self.product_id,
        }


def row_from_mapping(
    raw: Mapping[str, Any],
    *,
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
) -> StockSafetyRow:
    safety = raw.get("safety_qty")
    if safety is None:
        safety = default_safety_qty
    return StockSafetyRow(
        sku_code=str(raw.get("sku_code") or ""),
        warehouse_code=str(raw.get("warehouse_code") or "DEFAULT"),
        qty_on_hand=float(raw.get("qty_on_hand") or 0),
        safety_qty=float(safety),
        qty_available=(
            None
            if raw.get("qty_available") is None
            else float(raw["qty_available"])
        ),
        unit_cost_fen=int(raw.get("unit_cost_fen") or 0),
        product_id=(
            None if raw.get("product_id") is None else str(raw.get("product_id"))
        ),
    )


def find_low_stock(
    rows: Iterable[Mapping[str, Any] | StockSafetyRow],
    *,
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
) -> list[StockSafetyRow]:
    """筛选低于安全线的行；确定性、无 IO。"""
    out: list[StockSafetyRow] = []
    for item in rows:
        row = item if isinstance(item, StockSafetyRow) else row_from_mapping(
            item, default_safety_qty=default_safety_qty
        )
        if row.sku_code and row.is_low:
            out.append(row)
    out.sort(key=lambda r: (-r.qty_short, r.sku_code, r.warehouse_code))
    return out


@dataclass
class StockLowScanResult:
    tenant_id: str
    low_items: list[StockSafetyRow]
    deliveries: list[DeliveryRecord] = field(default_factory=list)
    scanned_at: str = field(default_factory=utc_now_iso)
    pushed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "scanned_at": self.scanned_at,
            "low_count": len(self.low_items),
            "low_items": [r.as_payload() for r in self.low_items],
            "pushed": self.pushed,
            "deliveries": [d.as_dict() for d in self.deliveries],
            "sql_ref": "zz.v_ai_stock_low",
        }


def scan_low_stock(
    *,
    tenant_id: str,
    rows: Sequence[Mapping[str, Any] | StockSafetyRow],
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
) -> StockLowScanResult:
    low = find_low_stock(rows, default_safety_qty=default_safety_qty)
    return StockLowScanResult(tenant_id=tenant_id, low_items=low)


def push_stock_low(
    *,
    tenant_id: str,
    low_items: Sequence[StockSafetyRow],
    dispatcher: WebhookDispatcher,
    endpoint_id: str | None = None,
    batch: bool = True,
) -> list[DeliveryRecord]:
    """触发 ``stock.low``。默认一条批量 payload；也可逐 SKU。"""
    if not low_items:
        return []
    if batch:
        payload = {
            "count": len(low_items),
            "items": [r.as_payload() for r in low_items],
            "detected_at": utc_now_iso(),
        }
        return dispatcher.enqueue(
            tenant_id=tenant_id,
            event="stock.low",
            payload=payload,
            endpoint_id=endpoint_id,
        )
    out: list[DeliveryRecord] = []
    for row in low_items:
        out.extend(
            dispatcher.enqueue(
                tenant_id=tenant_id,
                event="stock.low",
                payload=row.as_payload(),
                endpoint_id=endpoint_id,
            )
        )
    return out


def scan_and_push(
    *,
    tenant_id: str,
    rows: Sequence[Mapping[str, Any] | StockSafetyRow],
    dispatcher: WebhookDispatcher | None,
    default_safety_qty: float = DEFAULT_SAFETY_QTY,
    endpoint_id: str | None = None,
    push: bool = True,
    batch: bool = True,
) -> StockLowScanResult:
    result = scan_low_stock(
        tenant_id=tenant_id,
        rows=rows,
        default_safety_qty=default_safety_qty,
    )
    if push and dispatcher is not None and result.low_items:
        result.deliveries = push_stock_low(
            tenant_id=tenant_id,
            low_items=result.low_items,
            dispatcher=dispatcher,
            endpoint_id=endpoint_id,
            batch=batch,
        )
        result.pushed = True
    return result
