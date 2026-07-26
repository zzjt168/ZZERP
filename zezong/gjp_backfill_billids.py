"""从经营历程 JSON 回填 documents.gjp_bill_id（为详情 API 拉明细铺路）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_store import ErpStore
from .graspishop_bridge import export_dir


def ledger_path(cfg: dict[str, Any] | None = None) -> Path:
    d = export_dir(cfg)
    p = d / "经营历程_全量.json"
    if p.exists():
        return p
    hub = Path((cfg or load_config()).get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    alt = hub / "_系统" / "gjp_backup" / "2026-07-25" / "经营历程_全量.json"
    return alt if alt.exists() else p


def backfill_bill_ids(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    path = ledger_path(cfg)
    if not path.exists():
        return {"ok": False, "error": f"缺少经营历程: {path}"}
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("rows") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return {"ok": False, "error": "经营历程格式不对"}

    by_no: dict[str, Any] = {}
    for r in rows:
        no = str(r.get("billno") or "").strip()
        bid = r.get("billid")
        if no and bid is not None:
            by_no[no] = str(bid)

    store = ErpStore(cfg)
    updated = 0
    already = 0
    missing_in_ledger = 0
    with store._conn() as con:  # noqa: SLF001
        docs = con.execute(
            "SELECT id, doc_no, gjp_bill_id FROM documents WHERE status!='void'"
        ).fetchall()
        for d in docs:
            no = str(d["doc_no"] or "")
            bid = by_no.get(no)
            if not bid:
                missing_in_ledger += 1
                continue
            cur = str(d["gjp_bill_id"] or "")
            if cur == bid:
                already += 1
                continue
            con.execute(
                "UPDATE documents SET gjp_bill_id=? WHERE id=?",
                (bid, d["id"]),
            )
            updated += 1
    return {
        "ok": True,
        "ledger": str(path),
        "ledger_with_billid": len(by_no),
        "updated": updated,
        "already": already,
        "missing_in_ledger": missing_in_ledger,
    }


if __name__ == "__main__":
    print(json.dumps(backfill_bill_ids(), ensure_ascii=False, indent=2))
