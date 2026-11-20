"""客户价目 / 最近成交价只读（必做包 Z）。

口径：
- ``list_price_fen``：商品主数据标价
- ``agreed_price_fen``：客户价目约定价（``price_lists``；无则 null）
- ``last_deal_price_fen``：该客户×SKU 最近一笔已过账 ``sale_out`` 行单价
- 默认过滤软删 / 草稿 / 赠品行；金额单位分

旁路只读；演示 ``examples/api_readonly_fixture.json``；无真实密钥。
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _product_index(products: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for p in products:
        sku = str(p.get("sku_code") or "").strip()
        if sku:
            out[sku] = p
    return out


def _agreed_index(
    price_lists: Iterable[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """partner_code × sku → 最近生效的价目行。"""
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for row in price_lists:
        if row.get("deleted_at"):
            continue
        partner = str(row.get("partner_code") or "").strip()
        sku = str(row.get("sku_code") or "").strip()
        if not partner or not sku:
            continue
        key = (partner, sku)
        eff = _as_date(row.get("effective_from")) or date.min
        prev = best.get(key)
        prev_eff = (
            _as_date((prev or {}).get("effective_from")) or date.min if prev else date.min
        )
        if prev is None or eff >= prev_eff:
            best[key] = row
    return best


def _last_deals(
    orders: Iterable[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    """partner_code × sku → 最近成交（按 biz_date、doc_no 取最新 sale_out）。"""
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for order in orders:
        if order.get("deleted_at"):
            continue
        if str(order.get("doc_type") or "") != "sale_out":
            continue
        if str(order.get("status") or "") != "posted":
            continue
        partner = str(order.get("partner_code") or "").strip()
        if not partner:
            continue
        biz = _as_date(order.get("biz_date"))
        doc_no = str(order.get("doc_no") or "")
        for line in order.get("lines") or []:
            if line.get("line_type") == "gift":
                continue
            sku = str(line.get("sku_code") or "").strip()
            if not sku:
                continue
            key = (partner, sku)
            price = int(line.get("unit_price_fen") or 0)
            qty = float(line.get("qty") or 0)
            cand = {
                "partner_code": partner,
                "sku_code": sku,
                "last_deal_price_fen": price,
                "last_deal_qty": qty,
                "last_deal_date": biz.isoformat() if biz else order.get("biz_date"),
                "last_deal_doc_no": doc_no,
                "_sort_date": biz or date.min,
                "_sort_doc": doc_no,
            }
            prev = best.get(key)
            if prev is None or (cand["_sort_date"], cand["_sort_doc"]) > (
                prev["_sort_date"],
                prev["_sort_doc"],
            ):
                best[key] = cand
    return best


def build_customer_prices(
    *,
    products: Iterable[dict[str, Any]],
    orders: Iterable[dict[str, Any]],
    price_lists: Iterable[dict[str, Any]] | None = None,
    partners: Iterable[dict[str, Any]] | None = None,
    partner_code: str | None = None,
    sku_code: str | None = None,
    only_with_deal: bool = False,
    limit: int = 200,
) -> dict[str, Any]:
    prod = _product_index(products)
    agreed = _agreed_index(price_lists or [])
    deals = _last_deals(orders)

    partner_names: dict[str, str] = {}
    for p in partners or []:
        code = str(p.get("partner_code") or "").strip()
        if code:
            partner_names[code] = str(p.get("name") or "")

    keys: set[tuple[str, str]] = set()
    keys.update(deals.keys())
    keys.update(agreed.keys())
    if not only_with_deal and partner_code:
        # 有客户过滤但无成交/价目时，仍可按价目×商品展开 list_price
        for sku in prod:
            keys.add((partner_code, sku))

    items: list[dict[str, Any]] = []
    for partner, sku in sorted(keys):
        if partner_code and partner != partner_code:
            continue
        if sku_code and sku != sku_code:
            continue
        deal = deals.get((partner, sku))
        if only_with_deal and deal is None:
            continue
        plist = agreed.get((partner, sku))
        product = prod.get(sku) or {}
        row = {
            "partner_code": partner,
            "partner_name": partner_names.get(partner) or None,
            "sku_code": sku,
            "sku_name": product.get("name"),
            "list_price_fen": int(product.get("list_price_fen") or 0) if product else None,
            "agreed_price_fen": (
                int(plist["agreed_price_fen"])
                if plist is not None and plist.get("agreed_price_fen") is not None
                else None
            ),
            "agreed_effective_from": (
                (_as_date(plist.get("effective_from")).isoformat()
                 if _as_date(plist.get("effective_from"))
                 else plist.get("effective_from"))
                if plist
                else None
            ),
            "last_deal_price_fen": deal["last_deal_price_fen"] if deal else None,
            "last_deal_qty": deal["last_deal_qty"] if deal else None,
            "last_deal_date": deal["last_deal_date"] if deal else None,
            "last_deal_doc_no": deal["last_deal_doc_no"] if deal else None,
        }
        items.append(row)

    items.sort(
        key=lambda r: (
            str(r.get("partner_code") or ""),
            str(r.get("sku_code") or ""),
        )
    )
    clipped = items[: max(1, min(int(limit), 500))]
    return {
        "filters": {
            "partner_code": partner_code,
            "sku_code": sku_code,
            "only_with_deal": only_with_deal,
        },
        "items": clipped,
        "count": len(clipped),
        "note": (
            "旁路只读；价目=agreed_price；最近成交=已过账 sale_out 行单价；"
            "金额单位分"
        ),
    }


__all__ = [
    "build_customer_prices",
]
