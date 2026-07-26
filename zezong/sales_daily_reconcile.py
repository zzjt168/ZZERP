"""销售日报核对：部门主管汇报 vs 管家婆 ERP（以管家婆为准）。"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def reconcile_dir(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    d = hub / "销售贡献" / "日报核对"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_daily_reconcile(record: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    day = str(record.get("date") or "")
    line = str(record.get("product_line") or "unknown")
    path = reconcile_dir(cfg) / f"{day}_{line}.json"
    record = dict(record)
    record["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # 权威营收
    erp = float((record.get("erp") or {}).get("revenue") or 0)
    report = float((record.get("supervisor_report") or {}).get("revenue") or 0)
    record["variance"] = {
        "revenue_gap": round(erp - report, 2),
        "revenue_gap_pct": round((erp - report) / erp * 100, 2) if erp else None,
        "ssot": "管家婆ERP",
        "note": "以管家婆订单金额合计为准；主管汇报仅作对照。",
    }
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # 最新索引
    idx = reconcile_dir(cfg) / "最新.json"
    idx.write_text(
        json.dumps(
            {
                "latest": str(path.name),
                "date": day,
                "product_line": line,
                "erp_revenue": erp,
                "report_revenue": report,
                "gap": record["variance"]["revenue_gap"],
                "path": str(path),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def load_latest(cfg: dict[str, Any] | None = None) -> dict[str, Any] | None:
    idx = reconcile_dir(cfg) / "最新.json"
    if not idx.exists():
        return None
    try:
        meta = json.loads(idx.read_text(encoding="utf-8"))
        path = Path(meta.get("path") or "")
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    return None
