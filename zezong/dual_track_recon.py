"""双轨日对账（停租维度 D2）——泽众 vs 管家婆最小指标。

对齐 docs/OPENING_AND_COST_ACCEPTANCE.md §C：
  昨日销售出库金额、库存总数量（可选库存成本）

用法：
  PYTHONPATH=. python -m zezong.dual_track_recon
  PYTHONPATH=. python -m zezong.dual_track_recon --date 2026-07-25 --gjp-sales 12345.67 --gjp-qty 89012
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_store import ErpStore

TOL_AMT_ABS = 0.01
TOL_AMT_REL = 0.0005  # 0.5‰
TOL_QTY = 0.0001
TOL_COST_REL = 0.01  # 首周 ±1%


def _yesterday(d: str | None = None) -> str:
    if d:
        return str(d).strip()[:10]
    return (date.today() - timedelta(days=1)).isoformat()


def local_metrics(store: ErpStore, day: str) -> dict[str, float]:
    with store._conn() as con:  # noqa: SLF001
        sales = con.execute(
            "SELECT COALESCE(SUM(total_amt),0) s FROM documents "
            "WHERE doc_type='outbound' AND status='confirmed' AND doc_date=?",
            (day,),
        ).fetchone()
        qty = con.execute(
            "SELECT COALESCE(SUM(qty),0) s FROM inventory"
        ).fetchone()
        cost = con.execute(
            """SELECT COALESCE(SUM(i.qty * COALESCE(NULLIF(i.avg_cost,0), p.cost, 0)),0) s
               FROM inventory i LEFT JOIN products p ON p.id=i.product_id"""
        ).fetchone()
    return {
        "sales_amt": float(sales["s"] or 0),
        "stock_qty": float(qty["s"] or 0),
        "stock_cost": float(cost["s"] or 0),
    }


def _within(local: float, remote: float, *, abs_tol: float, rel_tol: float) -> bool:
    diff = abs(local - remote)
    if diff <= abs_tol:
        return True
    base = max(abs(local), abs(remote), 1e-9)
    return (diff / base) <= rel_tol


def compare(
    local: dict[str, float],
    gjp: dict[str, float | None],
    *,
    day: str,
) -> dict[str, Any]:
    rows = []
    all_ok = True

    def add(key: str, label: str, lv: float, rv: float | None, abs_tol: float, rel_tol: float) -> None:
        nonlocal all_ok
        if rv is None:
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "local": round(lv, 4),
                    "gjp": None,
                    "diff": None,
                    "ok": None,
                    "note": "未提供管家婆数，仅本地快照",
                }
            )
            return
        ok = _within(lv, float(rv), abs_tol=abs_tol, rel_tol=rel_tol)
        if not ok:
            all_ok = False
        rows.append(
            {
                "key": key,
                "label": label,
                "local": round(lv, 4),
                "gjp": round(float(rv), 4),
                "diff": round(lv - float(rv), 4),
                "ok": ok,
            }
        )

    add("sales_amt", "昨日销售出库金额", local["sales_amt"], gjp.get("sales_amt"), TOL_AMT_ABS, TOL_AMT_REL)
    add("stock_qty", "库存总数量", local["stock_qty"], gjp.get("stock_qty"), TOL_QTY, 0.0)
    if gjp.get("stock_cost") is not None:
        add("stock_cost", "库存总成本", local["stock_cost"], gjp.get("stock_cost"), 0.01, TOL_COST_REL)

    return {
        "ok": all_ok,
        "day": day,
        "at": datetime.now().isoformat(timespec="seconds"),
        "local": {k: round(v, 4) for k, v in local.items()},
        "gjp": gjp,
        "rows": rows,
        "verdict": "双轨对齐" if all_ok else "有差异——继续双开，查明后重跑",
    }


def run_recon(
    store: ErpStore,
    *,
    day: str | None = None,
    gjp_sales: float | None = None,
    gjp_qty: float | None = None,
    gjp_cost: float | None = None,
    save: bool = True,
) -> dict[str, Any]:
    d = _yesterday(day)
    local = local_metrics(store, d)
    gjp = {"sales_amt": gjp_sales, "stock_qty": gjp_qty, "stock_cost": gjp_cost}
    report = compare(local, gjp, day=d)
    if save:
        hist = store.get_setting("dual_track_recon_hist", []) or []
        if not isinstance(hist, list):
            hist = []
        hist.insert(0, report)
        store.set_setting("dual_track_recon_hist", hist[:60])
        store.set_setting("dual_track_recon_latest", report)
        hub = Path(store.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        out = hub / "_系统" / "dual_track_recon_latest.json"
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            report["path"] = str(out)
        except OSError:
            pass
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="泽众↔管家婆双轨日对账")
    ap.add_argument("--date", help="对账日 YYYY-MM-DD（默认昨天）")
    ap.add_argument("--gjp-sales", type=float, default=None, help="管家婆昨日销售出库金额")
    ap.add_argument("--gjp-qty", type=float, default=None, help="管家婆库存总数量")
    ap.add_argument("--gjp-cost", type=float, default=None, help="管家婆库存总成本（可选）")
    ap.add_argument("--no-save", action="store_true")
    args = ap.parse_args(argv)
    cfg = load_config()
    store = ErpStore(cfg)
    report = run_recon(
        store,
        day=args.date,
        gjp_sales=args.gjp_sales,
        gjp_qty=args.gjp_qty,
        gjp_cost=args.gjp_cost,
        save=not args.no_save,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    # 仅本地快照也算成功退出；有管家婆数且不对才失败
    has_gjp = any(v is not None for v in (args.gjp_sales, args.gjp_qty, args.gjp_cost))
    if has_gjp and not report.get("ok"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
