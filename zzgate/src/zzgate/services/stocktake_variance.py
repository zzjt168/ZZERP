"""盘点差异清单只读（必做包 Z）：账面 vs 实盘。

口径：
- ``qty_book``：账面结存
- ``qty_counted``：实盘数量
- ``qty_variance`` = counted − book（负=短缺，正=盈余）
- ``status``：``matched`` / ``shortage`` / ``surplus``

旁路只读；演示 ``examples/stocktake_fixture.json``；无真实密钥。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Literal

VarianceStatus = Literal["matched", "shortage", "surplus"]
VALID_STOCKTAKE_STATUSES = frozenset({"matched", "shortage", "surplus"})

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_FIXTURE = _ROOT / "examples" / "stocktake_fixture.json"

_EPS = 1e-9


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _fqty(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def load_stocktake_fixture(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else _DEFAULT_FIXTURE
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"stocktake fixture root must be object: {p}")
    return data


def classify_stocktake_status(qty_book: float, qty_counted: float) -> VarianceStatus:
    gap = qty_counted - qty_book
    if abs(gap) <= _EPS:
        return "matched"
    return "shortage" if gap < 0 else "surplus"


def build_stocktake_rows(
    items: Iterable[dict[str, Any]],
    *,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    count_doc_no: str | None = None,
    include_matched: bool = False,
    status: str | None = None,
) -> list[dict[str, Any]]:
    if status is not None and status not in VALID_STOCKTAKE_STATUSES:
        raise ValueError(
            f"invalid status={status!r}; expected one of {sorted(VALID_STOCKTAKE_STATUSES)}"
        )
    rows: list[dict[str, Any]] = []
    for raw in items:
        if raw.get("deleted_at"):
            continue
        sku = str(raw.get("sku_code") or "").strip()
        wh = str(raw.get("warehouse_code") or "").strip()
        if not sku or not wh:
            continue
        if sku_code and sku != sku_code:
            continue
        if warehouse_code and wh != warehouse_code:
            continue
        doc = str(raw.get("count_doc_no") or "").strip()
        if count_doc_no and doc != count_doc_no:
            continue
        book = _fqty(raw.get("qty_book", raw.get("qty_on_hand")))
        counted = _fqty(raw.get("qty_counted"))
        variance = counted - book
        st = classify_stocktake_status(book, counted)
        if st == "matched" and not include_matched and status != "matched":
            continue
        if status and st != status:
            continue
        biz = _as_date(raw.get("biz_date") or raw.get("count_date"))
        rows.append(
            {
                "sku_code": sku,
                "sku_name": raw.get("sku_name"),
                "warehouse_code": wh,
                "count_doc_no": doc or None,
                "biz_date": biz.isoformat() if biz else raw.get("biz_date"),
                "qty_book": book,
                "qty_counted": counted,
                "qty_variance": variance,
                "unit_cost_fen": int(raw.get("unit_cost_fen") or 0),
                "variance_amount_fen": int(round(variance * int(raw.get("unit_cost_fen") or 0))),
                "status": st,
            }
        )
    rows.sort(
        key=lambda r: (
            abs(float(r["qty_variance"])),
            str(r["sku_code"]),
            str(r["warehouse_code"]),
        ),
        reverse=True,
    )
    return rows


def summarize_stocktake(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    line_count = 0
    shortage_qty = 0.0
    surplus_qty = 0.0
    shortage_amount = 0
    surplus_amount = 0
    by_status: dict[str, int] = {"matched": 0, "shortage": 0, "surplus": 0}
    for row in rows:
        line_count += 1
        st = str(row.get("status") or "matched")
        by_status[st] = by_status.get(st, 0) + 1
        var = float(row.get("qty_variance") or 0)
        amt = int(row.get("variance_amount_fen") or 0)
        if var < -_EPS:
            shortage_qty += abs(var)
            shortage_amount += abs(amt)
        elif var > _EPS:
            surplus_qty += var
            surplus_amount += amt
    return {
        "line_count": line_count,
        "shortage_qty": shortage_qty,
        "surplus_qty": surplus_qty,
        "shortage_amount_fen": shortage_amount,
        "surplus_amount_fen": surplus_amount,
        "by_status": by_status,
    }


def build_stocktake_variance(
    items: Iterable[dict[str, Any]],
    *,
    as_of: date | None = None,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    count_doc_no: str | None = None,
    include_matched: bool = False,
    status: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    rows = build_stocktake_rows(
        items,
        sku_code=sku_code,
        warehouse_code=warehouse_code,
        count_doc_no=count_doc_no,
        include_matched=include_matched,
        status=status,
    )
    summary = summarize_stocktake(rows)
    clipped = rows[: max(1, min(int(limit), 500))]
    return {
        "as_of_date": as_of.isoformat() if as_of else None,
        "filters": {
            "sku_code": sku_code,
            "warehouse_code": warehouse_code,
            "count_doc_no": count_doc_no,
            "include_matched": include_matched,
            "status": status,
        },
        "summary": summary,
        "items": clipped,
        "count": len(clipped),
        "note": "旁路只读；qty_variance=实盘−账面；金额单位分（按 unit_cost_fen 粗算）",
    }


def build_stocktake_variance_from_fixture(
    path: str | Path | None = None,
    *,
    sku_code: str | None = None,
    warehouse_code: str | None = None,
    count_doc_no: str | None = None,
    include_matched: bool = False,
    status: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    data = load_stocktake_fixture(path)
    as_of = _as_date(data.get("as_of_date"))
    return build_stocktake_variance(
        data.get("items") or [],
        as_of=as_of,
        sku_code=sku_code,
        warehouse_code=warehouse_code,
        count_doc_no=count_doc_no,
        include_matched=include_matched,
        status=status,
        limit=limit,
    )


__all__ = [
    "VALID_STOCKTAKE_STATUSES",
    "build_stocktake_rows",
    "build_stocktake_variance",
    "build_stocktake_variance_from_fixture",
    "classify_stocktake_status",
    "load_stocktake_fixture",
    "summarize_stocktake",
]
