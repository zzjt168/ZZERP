"""移动端经营首页包（必做包 AA）：一张卡 · 销/收/欠/库存告警。

与包 X ``biz_daily_pack``（销/收/库存告警供推送与 L3）区分：本包面向移动端
首页单卡，额外纳入应收欠款 ``ar_fen``，字段更精简。

口径（旁路只读）：
- 销 ``sales_fen``：``as_of`` 日已过账 sale_out − sale_return
- 收 ``receipts_fen``：AR 余额 ``credit_fen`` 合计（已核销/收款累计快照）
- 欠 ``ar_fen``：finance.ar_fen 或 AR closing 合计
- 库存告警：qty_on_hand < safety_qty
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Iterable

from zzgate.services.stock_low import find_low_stock

__all__ = [
    "build_mobile_home_card",
    "build_mobile_home_card_from_store",
]


def utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _day_sales(
    orders: Iterable[dict[str, Any]],
    *,
    as_of: date,
) -> tuple[int, int]:
    sales = 0
    docs = 0
    for order in orders:
        if order.get("deleted_at"):
            continue
        biz = _as_date(order.get("biz_date"))
        if biz != as_of:
            continue
        if order.get("status") != "posted":
            continue
        dtype = order.get("doc_type")
        total = int(order.get("total_amount_fen") or 0)
        if dtype == "sale_out":
            sales += total
            docs += 1
        elif dtype == "sale_return":
            sales -= total
    return sales, docs


def build_mobile_home_card(
    *,
    tenant_id: str,
    as_of: date,
    sales_fen: int,
    sales_doc_count: int,
    receipts_fen: int,
    ar_fen: int,
    stock_alerts: list[dict[str, Any]],
    now: datetime | None = None,
    alert_limit: int = 5,
) -> dict[str, Any]:
    """Assemble one mobile home card payload."""
    alerts = list(stock_alerts)[: max(0, int(alert_limit))]
    return {
        "card": "mobile_home",
        "tenant_id": str(tenant_id),
        "as_of_date": as_of.isoformat(),
        "sales_fen": int(sales_fen),
        "sales_doc_count": int(sales_doc_count),
        "receipts_fen": int(receipts_fen),
        "ar_fen": int(ar_fen),
        "stock_alert_count": len(stock_alerts),
        "stock_alerts": alerts,
        "amounts_unit": "fen",
        "generated_at": utc_now_iso(now),
        "note": "一张卡：销/收/欠/库存告警；旁路只读",
        "readonly": True,
    }


def build_mobile_home_card_from_store(
    store: Any,
    *,
    as_of: date | None = None,
    alert_limit: int = 5,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build card from ReadonlyStore (+ fixture)."""
    finance = store.finance() or {}
    effective = as_of
    if effective is None:
        raw = finance.get("as_of_date")
        effective = _as_date(raw) or date.today()

    orders = store.orders(limit=500)
    sales_fen, sales_docs = _day_sales(orders, as_of=effective)

    balances = store.balances(balance_side="AR")
    receipts = sum(int(b.get("credit_fen") or 0) for b in balances)
    ar = int(finance.get("ar_fen") or 0)
    if not ar:
        ar = sum(int(b.get("closing_fen") or 0) for b in balances)

    low = find_low_stock(store.stock())
    alerts = [row.as_payload() for row in low]

    return build_mobile_home_card(
        tenant_id=str(store.tenant_id),
        as_of=effective,
        sales_fen=sales_fen,
        sales_doc_count=sales_docs,
        receipts_fen=receipts,
        ar_fen=ar,
        stock_alerts=alerts,
        now=now,
        alert_limit=alert_limit,
    )
