"""In-memory / fixture-backed read model for core APIs (no live ERP required)."""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import UUID

from zzgate.core.demo_credentials import (
    DEMO_TENANT_B_CODE,
    DEMO_TENANT_B_ID,
    DEMO_TENANT_CODE,
    DEMO_TENANT_ID,
)
from zzgate.core.tenant_context import get_tenant_id

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "api_readonly_fixture.json"


def _tenant_b_fixture() -> dict[str, Any]:
    """第二演示租户只读样例（虚构；用于跨租户越权应空/隔离）。"""
    return {
        "_meta": {
            "note": "tenant B demo fixture — fictional only",
            "tenant_id": str(DEMO_TENANT_B_ID),
            "tenant_code": DEMO_TENANT_B_CODE,
        },
        "products": [
            {
                "product_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
                "sku_code": "OTHER-SKU-999",
                "name": "乙租户演示商品",
                "barcode": "6900001999",
                "uom": "pcs",
                "category": "demo-b",
                "unit_cost_fen": 999,
                "list_price_fen": 1999,
                "is_active": True,
            }
        ],
        "partners": [],
        "stock": [],
        "orders": [],
        "balances": [],
        "finance": {},
        "movements": [],
    }


def _load_raw(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"fixture root must be object: {path}")
    return data


@lru_cache(maxsize=4)
def load_fixture(path: str | None = None) -> dict[str, Any]:
    p = Path(path) if path else _DEFAULT_FIXTURE
    return _load_raw(p)


def reload_fixture(path: str | None = None) -> dict[str, Any]:
    load_fixture.cache_clear()
    return load_fixture(path)


class ReadonlyStore:
    """Tenant-scoped views over fixture data."""

    def __init__(self, fixture: dict[str, Any] | None = None) -> None:
        self._data = fixture if fixture is not None else load_fixture()

    @property
    def tenant_id(self) -> UUID:
        raw = (self._data.get("_meta") or {}).get("tenant_id") or str(DEMO_TENANT_ID)
        return UUID(str(raw))

    def products(self, *, q: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("products") or [])
        if q:
            needle = q.lower()
            rows = [
                r
                for r in rows
                if needle in str(r.get("sku_code", "")).lower()
                or needle in str(r.get("name", "")).lower()
            ]
        return rows[: max(1, min(limit, 500))]

    def partners(
        self,
        *,
        role: str | None = None,
        q: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("partners") or [])
        if role:
            rows = [r for r in rows if r.get("partner_role") in {role, "both"}]
        if q:
            needle = q.lower()
            rows = [
                r
                for r in rows
                if needle in str(r.get("partner_code", "")).lower()
                or needle in str(r.get("name", "")).lower()
            ]
        return rows[: max(1, min(limit, 500))]

    def stock(self, *, sku_code: str | None = None, warehouse_code: str | None = None) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("stock") or [])
        if sku_code:
            rows = [r for r in rows if r.get("sku_code") == sku_code]
        if warehouse_code:
            rows = [r for r in rows if r.get("warehouse_code") == warehouse_code]
        return rows

    def price_lists(
        self,
        *,
        partner_code: str | None = None,
        sku_code: str | None = None,
    ) -> list[dict[str, Any]]:
        """客户价目约定价；缺省键返回空列表。"""
        rows = deepcopy(self._data.get("price_lists") or [])
        if partner_code:
            rows = [r for r in rows if r.get("partner_code") == partner_code]
        if sku_code:
            rows = [r for r in rows if r.get("sku_code") == sku_code]
        return rows

    def lots(
        self,
        *,
        sku_code: str | None = None,
        warehouse_code: str | None = None,
    ) -> list[dict[str, Any]]:
        """批次/效期行；无 ``lots`` 键时返回空列表（临期预警不报错）。"""
        rows = deepcopy(self._data.get("lots") or [])
        if sku_code:
            rows = [r for r in rows if r.get("sku_code") == sku_code]
        if warehouse_code:
            rows = [r for r in rows if r.get("warehouse_code") == warehouse_code]
        return rows

    def stock_summary(
        self,
        *,
        sku_code: str | None = None,
        warehouse_codes: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        from zzgate.services.stock_summary import summarize_stock_by_sku

        return summarize_stock_by_sku(
            self.stock(),
            sku_code=sku_code,
            warehouse_codes=warehouse_codes,
        )

    def orders(
        self,
        *,
        doc_type: str | None = None,
        partner_code: str | None = None,
        status: str | None = None,
        limit: int = 100,
        include_deleted: bool = False,
    ) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("orders") or [])
        if not include_deleted:
            rows = [r for r in rows if not r.get("deleted_at")]
        if doc_type:
            rows = [r for r in rows if r.get("doc_type") == doc_type]
        if partner_code:
            rows = [r for r in rows if r.get("partner_code") == partner_code]
        if status:
            rows = [r for r in rows if r.get("status") == status]
        return rows[: max(1, min(limit, 500))]

    def order_by_ref(
        self,
        doc_ref: str,
        *,
        include_deleted: bool = False,
    ) -> dict[str, Any] | None:
        """Lookup order by doc_no or doc_id (exact match)."""
        needle = str(doc_ref or "").strip()
        if not needle:
            return None
        for row in deepcopy(self._data.get("orders") or []):
            if not include_deleted and row.get("deleted_at"):
                continue
            if str(row.get("doc_no") or "") == needle or str(row.get("doc_id") or "") == needle:
                return row
        return None

    def balances(
        self,
        *,
        balance_side: str | None = "AR",
        partner_code: str | None = None,
    ) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("balances") or [])
        if balance_side:
            rows = [r for r in rows if r.get("balance_side") == balance_side]
        if partner_code:
            rows = [r for r in rows if r.get("partner_code") == partner_code]
        return rows

    def finance(self) -> dict[str, Any]:
        return deepcopy(self._data.get("finance") or {})

    def work_orders(
        self,
        *,
        status: str | None = None,
        workshop: str | None = None,
        product_sku: str | None = None,
    ) -> list[dict[str, Any]]:
        """工厂工序卡行（包 AD）；无键时返回空列表。"""
        rows = deepcopy(self._data.get("work_orders") or [])
        if status:
            rows = [r for r in rows if r.get("status") == status]
        if workshop:
            rows = [r for r in rows if r.get("workshop") == workshop]
        if product_sku:
            rows = [r for r in rows if r.get("product_sku") == product_sku]
        return rows

    def kitting_requirements(
        self,
        *,
        wo_no: str | None = None,
        product_sku: str | None = None,
    ) -> list[dict[str, Any]]:
        """齐套/BOM 需求行（包 AD）；无键时返回空列表。"""
        rows = deepcopy(self._data.get("kitting_requirements") or [])
        if wo_no:
            rows = [r for r in rows if r.get("wo_no") == wo_no]
        if product_sku:
            rows = [r for r in rows if r.get("product_sku") == product_sku]
        return rows

    def movements(
        self,
        *,
        sku_code: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        rows = deepcopy(self._data.get("movements") or [])
        if sku_code:
            rows = [r for r in rows if r.get("sku_code") == sku_code]
        return rows[: max(1, min(limit, 500))]

    def summary(self) -> dict[str, Any]:
        finance = self.finance()
        stock_rows = self.stock()
        bal = self.balances(balance_side="AR")
        return {
            "as_of_date": finance.get("as_of_date"),
            "sales_fen": finance.get("period_sales_fen", 0),
            "gross_profit_fen": finance.get("period_gross_profit_fen", 0),
            "ar_fen": finance.get("ar_fen", sum(int(b.get("closing_fen") or 0) for b in bal)),
            "sku_count": len(self.products(limit=500)),
            "partner_count": len(self.partners(limit=500)),
            "stock_sku_count": len(stock_rows),
            "open_order_count": len(
                [o for o in self.orders(limit=500) if o.get("status") == "posted"]
            ),
            "metric_schema_version": None,  # filled by route
        }

    def top_selling(self, *, limit: int = 10) -> list[dict[str, Any]]:
        """Aggregate posted sale_out lines by sku (net of sale_return)."""
        qty: dict[str, float] = {}
        amount: dict[str, int] = {}
        for order in self.orders(limit=500):
            dtype = order.get("doc_type")
            sign = 1
            if dtype == "sale_return":
                sign = -1
            elif dtype != "sale_out":
                continue
            if order.get("status") != "posted":
                continue
            for line in order.get("lines") or []:
                if line.get("line_type") == "gift":
                    continue
                sku = str(line.get("sku_code") or "")
                if not sku:
                    continue
                qty[sku] = qty.get(sku, 0.0) + sign * float(line.get("qty") or 0)
                amount[sku] = amount.get(sku, 0) + sign * int(line.get("amount_fen") or 0)

        names = {p["sku_code"]: p.get("name") for p in self.products(limit=500)}
        ranked = sorted(amount.items(), key=lambda kv: kv[1], reverse=True)
        out: list[dict[str, Any]] = []
        for sku, amt in ranked[: max(1, min(limit, 100))]:
            out.append(
                {
                    "sku_code": sku,
                    "name": names.get(sku),
                    "qty": qty.get(sku, 0.0),
                    "sales_amount_fen": amt,
                }
            )
        return out

    def sale_preview(
        self,
        *,
        sku_code: str,
        qty: float,
        warehouse_code: str | None = None,
    ) -> dict[str, Any]:
        rows = self.stock(sku_code=sku_code, warehouse_code=warehouse_code)
        if not rows:
            return {
                "sku_code": sku_code,
                "requested_qty": qty,
                "ok": False,
                "reason": "sku_not_in_stock",
                "qty_available": 0.0,
                "qty_after": 0.0,
            }
        # Prefer matching warehouse; else first row
        row = rows[0]
        available = float(row.get("qty_available") or 0)
        after = available - float(qty)
        product = next((p for p in self.products(limit=500) if p.get("sku_code") == sku_code), None)
        unit_price = int((product or {}).get("list_price_fen") or 0)
        unit_cost = int(row.get("unit_cost_fen") or (product or {}).get("unit_cost_fen") or 0)
        return {
            "sku_code": sku_code,
            "warehouse_code": row.get("warehouse_code"),
            "requested_qty": qty,
            "qty_available": available,
            "qty_after": after,
            "ok": after >= 0,
            "reason": None if after >= 0 else "insufficient_stock",
            "preview_amount_fen": int(round(unit_price * float(qty))),
            "preview_cost_fen": int(round(unit_cost * float(qty))),
            "preview_gross_profit_fen": int(round((unit_price - unit_cost) * float(qty))),
        }


_stores: dict[str, ReadonlyStore] = {}
_override_store: ReadonlyStore | None = None


def _store_for_tenant(tenant_id: UUID) -> ReadonlyStore:
    key = str(tenant_id)
    if key in _stores:
        return _stores[key]
    if tenant_id == DEMO_TENANT_B_ID:
        store = ReadonlyStore(_tenant_b_fixture())
    elif tenant_id == DEMO_TENANT_ID:
        store = ReadonlyStore()
    else:
        # 未知租户：空视图（跨租户读应空）
        store = ReadonlyStore(
            {
                "_meta": {
                    "tenant_id": key,
                    "tenant_code": DEMO_TENANT_CODE,
                    "note": "empty tenant view",
                },
                "products": [],
                "partners": [],
                "stock": [],
                "orders": [],
                "balances": [],
                "finance": {},
                "movements": [],
            }
        )
    _stores[key] = store
    return store


def get_store() -> ReadonlyStore:
    """Return tenant-scoped store from auth contextvar（禁止前端传 tenant_id）。"""
    if _override_store is not None:
        return _override_store
    tid = get_tenant_id() or DEMO_TENANT_ID
    return _store_for_tenant(tid)


def set_store(store: ReadonlyStore | None) -> None:
    """Test helper: override global store (None clears override + cache)."""
    global _override_store
    _override_store = store
    if store is None:
        _stores.clear()
        reload_fixture()
