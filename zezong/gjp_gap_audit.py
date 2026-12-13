"""销售单据「历史缺口」自检 + 自动补拉。

背景（2026-12 郑总反馈上月销售分析不准）：增量同步只拉每类最新一页（约 30 条），
一旦中间有几天/几个月没同步成功，旧缺口永远不会被补上，销售分析按月汇总就会少。
管家婆单号 = 前缀 + 日期(yyMMdd) + 当日流水号(4 位)，所以本地库不连管家婆也能发现缺口：
  1. 当日流水号 < 当日最大流水号 → 当天缺单；
  2. 销售单当天没有、但同一天销售订单很多 → 当天整天缺单。
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from .config import load_config

# 本地 doc_type → (单号正则, 同日参照单据类型)
GAP_KINDS: dict[str, tuple[str, str | None]] = {
    "outbound": (r"^XSD(\d{6})(\d{4})$", "so"),
    "sales_return": (r"^XSTH(\d{6})(\d{4})$", None),
}

# 同日销售订单 >= 此数而销售单为 0，视为整天缺单（避免把真·无销售的日子当缺口）
ZERO_DAY_SO_MIN = 3
LOOKBACK_DAYS = 150
OVERLAP_DAYS = 3


def _ymd(s: str) -> str:
    return f"20{s[0:2]}-{s[2:4]}-{s[4:6]}"


def find_gaps(
    store: Any,
    *,
    kinds: list[str] | None = None,
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """只读：返回每个 kind 的缺口日与估计缺单数。"""
    kinds = kinds or list(GAP_KINDS)
    today = date.today()
    since = since or (today - timedelta(days=LOOKBACK_DAYS)).isoformat()
    until = until or today.isoformat()
    out: dict[str, Any] = {"since": since, "until": until, "kinds": {}}
    with store._conn() as con:  # noqa: SLF001
        for kind in kinds:
            spec = GAP_KINDS.get(kind)
            if not spec:
                continue
            pat = re.compile(spec[0])
            by_day: dict[str, list[int]] = defaultdict(list)
            for r in con.execute(
                "SELECT doc_no FROM documents WHERE doc_type=? AND doc_date>=? AND doc_date<=?",
                (kind, since, until),
            ):
                m = pat.match(str(r[0] or ""))
                if m:
                    by_day[_ymd(m.group(1))].append(int(m.group(2)))
            gap_days: dict[str, dict[str, Any]] = {}
            for day, seqs in by_day.items():
                miss = max(seqs) - len(set(seqs))
                if miss > 0:
                    gap_days[day] = {"present": len(set(seqs)), "max_seq": max(seqs), "missing_est": miss}
            ref_type = spec[1]
            if ref_type:
                for r in con.execute(
                    "SELECT doc_date, COUNT(*) FROM documents WHERE doc_type=? AND status!='void' "
                    "AND doc_date>=? AND doc_date<=? GROUP BY doc_date",
                    (ref_type, since, until),
                ):
                    day, n_ref = str(r[0]), int(r[1])
                    if n_ref >= ZERO_DAY_SO_MIN and day not in by_day:
                        gap_days[day] = {"present": 0, "max_seq": 0, "missing_est": n_ref, "zero_day": True}
            days = sorted(gap_days)
            out["kinds"][kind] = {
                "gap_days": days,
                "earliest_gap": days[0] if days else None,
                "missing_est": sum(int(v["missing_est"]) for v in gap_days.values()),
                "detail": gap_days,
            }
    return out


def latest_local_date(store: Any, kind: str) -> str | None:
    with store._conn() as con:  # noqa: SLF001
        row = con.execute("SELECT MAX(doc_date) FROM documents WHERE doc_type=?", (kind,)).fetchone()
    return str(row[0]) if row and row[0] else None


def plan_catchup(store: Any, *, kinds: list[str] | None = None) -> dict[str, str]:
    """每个 kind 应从哪天开始补拉：min(最早缺口日, 本地最新单日 - OVERLAP_DAYS)。"""
    kinds = kinds or list(GAP_KINDS)
    gaps = find_gaps(store, kinds=kinds)
    plan: dict[str, str] = {}
    for kind in kinds:
        cands: list[str] = []
        eg = (gaps["kinds"].get(kind) or {}).get("earliest_gap")
        if eg:
            cands.append(eg)
        last = latest_local_date(store, kind)
        if last:
            try:
                cands.append(
                    (datetime.strptime(last[:10], "%Y-%m-%d").date() - timedelta(days=OVERLAP_DAYS)).isoformat()
                )
            except ValueError:
                pass
        if cands:
            plan[kind] = min(cands)
    return plan


def catch_up(
    cfg: dict[str, Any] | None = None,
    *,
    kinds: list[str] | None = None,
    date_from: str | None = None,
    pending_limit: int = 2000,
) -> dict[str, Any]:
    """按缺口翻页补拉列表+明细（只读管家婆、只写泽众库）。"""
    from .erp_store import ErpStore
    from .gjp_web_client import sync_live, sync_pending_details

    cfg = cfg or load_config()
    store = ErpStore(cfg)
    kinds = kinds or list(GAP_KINDS)
    before = find_gaps(store, kinds=kinds)
    plan = plan_catchup(store, kinds=kinds)
    results: list[dict[str, Any]] = []
    for kind in kinds:
        start = date_from or plan.get(kind)
        if not start:
            continue
        live = sync_live(
            cfg,
            kinds=[kind],
            pagesize=100,
            detail_limit=1,
            date_from=start,
            date_to="2035-01-01",
            full_cover=True,
        )
        results.append({"kind": kind, "date_from": start, "live": live})
        if live.get("session_expired"):
            return {"ok": False, "session_expired": True, "results": results, "before": before}
    pending = sync_pending_details(cfg, kinds=kinds, limit_per_kind=pending_limit)
    after = find_gaps(store, kinds=kinds)
    return {"ok": True, "results": results, "pending": pending, "before": before, "after": after}


def gap_summary(report: dict[str, Any]) -> str:
    parts = []
    for kind, v in (report.get("kinds") or {}).items():
        if v.get("missing_est"):
            parts.append(f"{kind} 约缺 {v['missing_est']} 张（最早 {v['earliest_gap']}）")
    return "；".join(parts)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="销售单据缺口自检 / 补拉（补拉只写泽众库，不写管家婆）")
    p.add_argument("--apply", action="store_true", help="真的去管家婆翻页补拉；默认只读自检")
    p.add_argument("--kinds", default=",".join(GAP_KINDS))
    p.add_argument("--from", dest="date_from", default=None, help="强制补拉起始日 YYYY-MM-DD")
    args = p.parse_args(argv)
    cfg = load_config()
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]
    if args.apply:
        out = catch_up(cfg, kinds=kinds, date_from=args.date_from)
    else:
        from .erp_store import ErpStore

        store = ErpStore(cfg)
        rep = find_gaps(store, kinds=kinds)
        for v in rep["kinds"].values():
            v.pop("detail", None)
        out = {"ok": True, "report": rep, "plan": plan_catchup(store, kinds=kinds)}
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
