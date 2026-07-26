"""给收款单/付款单补「款项」明细行（表头金额已有、无商品明细时）。

收付款在管家婆侧是资金单，不是商品行；泽众先用单行「款项」对齐金额，
便于列表/详情/开放 API。退货等商品单不走这里。
"""
from __future__ import annotations

import json
from typing import Any

from .config import load_config
from .erp_store import ErpStore


def seed_cash_doc_lines(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    store = ErpStore(cfg)
    patched = {"receipt": 0, "payment": 0}
    with store._conn() as con:  # noqa: SLF001
        rows = con.execute(
            """
            SELECT d.id, d.doc_no, d.doc_type, d.total_amt, d.partner_name
            FROM documents d
            WHERE d.doc_type IN ('receipt','payment') AND d.status!='void'
              AND NOT EXISTS (SELECT 1 FROM document_lines l WHERE l.document_id=d.id)
            """
        ).fetchall()
    for r in rows:
        amt = float(r["total_amt"] or 0)
        label = "收款" if r["doc_type"] == "receipt" else "付款"
        lines = [
            {
                "sku": "CASH",
                "product_name": f"{label}款项",
                "unit": "笔",
                "qty": 1,
                "price": amt,
                "amount": amt,
                "note": str(r["partner_name"] or ""),
            }
        ]
        store.replace_document_lines(str(r["doc_no"]), lines)
        patched[r["doc_type"]] = patched.get(r["doc_type"], 0) + 1
    return {"ok": True, "patched": patched, "total": sum(patched.values())}


if __name__ == "__main__":
    print(json.dumps(seed_cash_doc_lines(), ensure_ascii=False, indent=2))
