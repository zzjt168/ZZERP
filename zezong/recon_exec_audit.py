"""D3 对账 / 执行表抽查审计。

停租门槛 §3：客户/供应商对账、订单执行表与抽查误差可解释。

用法：
  PYTHONPATH=. python -m zezong.recon_exec_audit
  PYTHONPATH=. python -m zezong.recon_exec_audit --partners 20 --orders 300
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .erp_store import ErpStore

AMT_TOL = 0.02
QTY_TOL = 0.001


def _recompute_partner_balance(store: ErpStore, name: str, kind: str) -> dict[str, float]:
    if kind == "supplier":
        plus = ("inbound", "opening_ap")
        minus = ("purchase_return", "payment")
    else:
        plus = ("outbound", "opening_ar")
        minus = ("sales_return", "receipt")
    with store._conn() as con:  # noqa: SLF001
        def _sum(types: tuple[str, ...]) -> float:
            if not types:
                return 0.0
            ph = ",".join("?" * len(types))
            row = con.execute(
                f"SELECT COALESCE(SUM(total_amt),0) s FROM documents "
                f"WHERE doc_type IN ({ph}) AND status='confirmed' AND partner_name=?",
                (*types, name),
            ).fetchone()
            return float(row["s"] or 0)

        debit = _sum(plus)
        credit = _sum(minus)
    return {"debit": debit, "credit": credit, "balance": debit - credit}


def audit_partner_balances(store: ErpStore, *, sample: int = 30) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checked = 0
    for kind in ("customer", "supplier"):
        rows = store.partner_balances(kind)[:sample]
        for r in rows:
            name = str(r.get("name") or "")
            if not name:
                continue
            checked += 1
            calc = _recompute_partner_balance(store, name, kind)
            gap = abs(float(r.get("balance") or 0) - calc["balance"])
            if gap > AMT_TOL:
                issues.append(
                    {
                        "kind": kind,
                        "name": name,
                        "listed_balance": r.get("balance"),
                        "recomputed": round(calc["balance"], 2),
                        "gap": round(gap, 2),
                        "severity": "不可解释：对账汇总与单据轧差不一致",
                    }
                )
    return {
        "ok": len(issues) == 0,
        "checked": checked,
        "issues": issues,
        "formula": {
            "customer": "期初应收+销售出库 − 销退 − 收款",
            "supplier": "期初应付+进货入库 − 进退 − 付款",
        },
    }


def audit_order_exec(store: ErpStore, *, limit: int = 300) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    warns: list[dict[str, Any]] = []
    checked = 0
    for otype in ("so", "po"):
        rows = store.order_exec(otype, limit=limit)
        for r in rows:
            checked += 1
            oq = float(r.get("order_qty") or 0)
            fq = float(r.get("fulfilled_qty") or 0)
            # 行级已转量合计应 ≈ fulfilled（允许表头汇总与按行略差）
            already = store.order_converted_qty(
                str(r.get("doc_no") or ""),
                target_type=str(r.get("bill_type") or "outbound"),
            )
            line_sum = sum(already.values())
            if abs(line_sum - fq) > max(QTY_TOL, 0.01 * max(oq, 1)):
                # 表头 total_qty 与明细汇总可能不一致（吸收脏数据）——标警告可解释
                warns.append(
                    {
                        "order_type": otype,
                        "doc_no": r.get("doc_no"),
                        "fulfilled_header_sum": fq,
                        "fulfilled_line_sum": round(line_sum, 4),
                        "gap": round(fq - line_sum, 4),
                        "explain": "表头汇总 qty 与明细已转量略差（常见于吸收数据）；执行态以明细为准",
                    }
                )
            if r.get("status") == "draft" and fq > QTY_TOL:
                issues.append(
                    {
                        "order_type": otype,
                        "doc_no": r.get("doc_no"),
                        "severity": "草稿订单却挂了已过账正式单（关联脏）",
                        "fulfilled_qty": fq,
                    }
                )
            if oq > 0 and fq > oq * 1.001:
                warns.append(
                    {
                        "order_type": otype,
                        "doc_no": r.get("doc_no"),
                        "order_qty": oq,
                        "fulfilled_qty": fq,
                        "exec_pct": r.get("exec_pct"),
                        "explain": r.get("explain") or "超转：可解释为补单/超量入库，人工抽查",
                    }
                )
            # 执行态自洽：已完成时应有履行量
            if r.get("exec_state") == "已完成" and fq <= QTY_TOL and oq > QTY_TOL:
                issues.append(
                    {
                        "order_type": otype,
                        "doc_no": r.get("doc_no"),
                        "severity": "执行态=已完成但无已转数量",
                        "gjp_state": r.get("gjp_state"),
                    }
                )
    return {
        "ok": len(issues) == 0,
        "checked": checked,
        "issues": issues,
        "warns": warns[:40],
        "warn_count": len(warns),
        "basis": "confirmed_ref_header_or_line",
    }


def repair_draft_orders_with_bills(store: ErpStore, *, limit: int = 2000) -> dict[str, Any]:
    """修复：草稿订单却挂着已过账正式单 —— 把订单拉回已过账并重算执行态。

    常见来源：冒烟/试用链路中途弃审失败残留、或旧脚本绕过弃审校验。
    """
    fixed: list[dict[str, Any]] = []
    with store._conn() as con:  # noqa: SLF001
        rows = con.execute(
            """
            SELECT o.id, o.doc_no, o.doc_type
            FROM documents o
            WHERE o.doc_type IN ('so','po') AND o.status='draft'
            ORDER BY o.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    for r in rows:
        ono = str(r["doc_no"] or "")
        children = [
            c
            for c in store.order_child_bills(ono)
            if str(c.get("status") or "") == "confirmed"
        ]
        if not children:
            continue
        with store._conn() as con:  # noqa: SLF001
            con.execute(
                """UPDATE documents SET status='confirmed',
                   confirmed_by=COALESCE(NULLIF(confirmed_by,''),'d3_repair'),
                   confirmed_at=COALESCE(confirmed_at, ?),
                   remark=COALESCE(remark,'')||?
                 WHERE id=? AND status='draft'""",
                (
                    store._now(),  # noqa: SLF001
                    f"\n[D3修复：草稿有房子→拉回已过账 @ {store._now()}]",  # noqa: SLF001
                    int(r["id"]),
                ),
            )
        refreshed = store.refresh_order_exec_state(int(r["id"]))
        fixed.append(
            {
                "doc_no": ono,
                "doc_type": r["doc_type"],
                "children": [c.get("doc_no") for c in children[:6]],
                "exec_state": refreshed.get("gjp_state"),
            }
        )
    return {"ok": True, "fixed": len(fixed), "rows": fixed}


def run_audit(
    store: ErpStore,
    *,
    partners: int = 30,
    orders: int = 300,
    save: bool = True,
    repair: bool = True,
) -> dict[str, Any]:
    repair_info: dict[str, Any] = {"ok": True, "fixed": 0, "rows": []}
    if repair:
        repair_info = repair_draft_orders_with_bills(store)
    bal = audit_partner_balances(store, sample=partners)
    exe = audit_order_exec(store, limit=orders)
    ok = bool(bal.get("ok") and exe.get("ok"))
    report = {
        "ok": ok,
        "at": datetime.now().isoformat(timespec="seconds"),
        "dimension": "D3",
        "title": "对账与执行表抽查",
        "repair": repair_info,
        "partner_balances": bal,
        "order_exec": exe,
        "boss_line": (
            "对账/执行表抽查全绿，差异均可解释"
            if ok
            else f"对账问题 {len(bal.get('issues') or [])} · 执行表硬伤 {len(exe.get('issues') or [])}（警告 {exe.get('warn_count') or 0}）"
        ),
        "gate": "docs/REPLACE_READY_GATE.md §3",
    }
    if save:
        hub = Path(store.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        path = hub / "_系统" / "recon_exec_audit_latest.json"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            report["path"] = str(path)
        except OSError:
            pass
        store.set_setting("recon_exec_audit_latest", {
            "ok": ok,
            "at": report["at"],
            "boss_line": report["boss_line"],
            "partner_issues": len(bal.get("issues") or []),
            "exec_issues": len(exe.get("issues") or []),
            "exec_warns": exe.get("warn_count") or 0,
            "repaired": repair_info.get("fixed") or 0,
        })
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="D3 对账/执行表抽查")
    ap.add_argument("--partners", type=int, default=30)
    ap.add_argument("--orders", type=int, default=300)
    ap.add_argument("--no-save", action="store_true")
    ap.add_argument("--no-repair", action="store_true", help="不自动修复草稿有房子脏数据")
    args = ap.parse_args(argv)
    store = ErpStore(load_config())
    report = run_audit(
        store,
        partners=args.partners,
        orders=args.orders,
        save=not args.no_save,
        repair=not args.no_repair,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
