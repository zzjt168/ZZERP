"""按月汇总本机工作汇报 → 打分 → 建议奖金（底薪可固定）。"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from .config import load_config
from .db import Database
from .payroll import merge_scores_with_salary
from .scoring import score_people
from .wechat_report_parse import PersonReport, parse_group_reports


NAME_DATE_RE = re.compile(
    r"^(?P<name>.+?)工作汇报\s*(?P<y>20\d{2})[.\-/年](?P<m>\d{1,2})[.\-/月](?P<d>\d{1,2})"
)


def _parse_xlsx_report(path: Path) -> PersonReport | None:
    try:
        from python_calamine import CalamineWorkbook
    except ImportError:
        return None
    if "__" in path.stem:
        return None
    m = NAME_DATE_RE.match(path.stem.replace(" ", ""))
    name = None
    rd = None
    if m:
        name = m.group("name").strip()
        rd = date(int(m.group("y")), int(m.group("m")), int(m.group("d"))).isoformat()
    wb = CalamineWorkbook.from_path(str(path))
    rows = wb.get_sheet_by_name(wb.sheet_names[0]).to_python()
    if len(rows) > 1:
        r1 = rows[1]
        for i, c in enumerate(r1):
            if str(c).strip() in {"姓名:", "姓名：", "姓名"} and i + 1 < len(r1) and r1[i + 1]:
                name = str(r1[i + 1]).strip()
        for c in r1:
            if hasattr(c, "year"):
                rd = date(c.year, c.month, c.day).isoformat()
    items: list[str] = []
    for r in rows[3:]:
        if not r or len(r) < 3:
            continue
        body = r[2]
        if body is None or str(body).strip() == "":
            continue
        items.append(str(body).strip())
    if not name or not rd:
        return None
    return PersonReport(person_name=name, report_date=rd, items=items, raw="\n".join(items))


def load_all_reports(reports_dir: Path) -> list[PersonReport]:
    by_key: dict[tuple[str, str], PersonReport] = {}

    # prefer full text archive if present
    raw_dir = reports_dir / "_原始粘贴"
    if raw_dir.exists():
        for txt in raw_dir.glob("*.txt"):
            text = txt.read_text(encoding="utf-8", errors="ignore")
            for r in parse_group_reports(text):
                key = (r.person_name, r.report_date)
                old = by_key.get(key)
                if old is None or len(r.items) >= len(old.items):
                    by_key[key] = r

    for path in sorted(reports_dir.glob("*.xlsx")):
        r = _parse_xlsx_report(path)
        if r is None:
            continue
        key = (r.person_name, r.report_date)
        old = by_key.get(key)
        if old is None or len(r.items) > len(old.items):
            by_key[key] = r

    return list(by_key.values())


def aggregate_month(reports: list[PersonReport], year: int, month: int) -> list[dict[str, Any]]:
    prefix = f"{year:04d}-{month:02d}"
    buckets: dict[str, list[PersonReport]] = defaultdict(list)
    for r in reports:
        if r.report_date.startswith(prefix):
            buckets[r.person_name].append(r)

    rows: list[dict[str, Any]] = []
    for name, days in buckets.items():
        days.sort(key=lambda x: x.report_date)
        all_items: list[str] = []
        for d in days:
            all_items.extend(d.items)
        n_days = len(days)
        n_items = len(all_items)
        # 质量：事项多 + 有多天连续性
        q = 0.65 + min(0.25, n_items / 40.0) + (0.05 if n_days >= 2 else 0.0)
        q = min(0.95, q)
        hours = min(22.0 * n_days, max(3.0, n_items * 0.55))
        rows.append(
            {
                "person_name": name,
                "work_content": "；".join(all_items[:30]),
                "hours": round(hours, 1),
                "output_count": float(n_items),
                "quality_hint": round(q, 2),
                "raw_excerpt": f"{n_days}天汇报 / {n_items}条事项",
                "report_days": n_days,
                "report_dates": [d.report_date for d in days],
            }
        )
    return rows


def fixed_salary_map(names: list[str], base: float) -> dict[str, dict[str, Any]]:
    out = {}
    for n in names:
        out[n] = {
            "person_name": n,
            "base_salary": base,
            "gross_pay": base,
            "net_pay": base,
            "month_cost": base,
            "dept": "",
            "title": "",
        }
    return out


def run_monthly(
    cfg: dict[str, Any] | None = None,
    *,
    year: int | None = None,
    month: int | None = None,
) -> dict[str, Any]:
    cfg = cfg or load_config()
    today = date.today()
    year = year or today.year
    month = month or today.month
    # 业务上「当月」：若今天已过7号用本月；否则仍评上月 —— 这里按用户意图评有数据的最近月
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    reports_dir = Path(cfg.get("reports_dir") or hub / "工作汇报")
    all_reps = load_all_reports(reports_dir)

    # 若指定月没有数据，自动落到有数据的最近月
    rows = aggregate_month(all_reps, year, month)
    if not rows:
        months = sorted({r.report_date[:7] for r in all_reps}, reverse=True)
        if months:
            year, month = int(months[0][:4]), int(months[0][5:7])
            rows = aggregate_month(all_reps, year, month)

    period = f"{year:04d}-{month:02d}"
    db = Database(cfg["database_path"])

    # 写入逐日明细（便于追溯）
    by_day: dict[str, list[PersonReport]] = defaultdict(list)
    for r in all_reps:
        if r.report_date.startswith(period):
            by_day[r.report_date].append(r)
    for day, reps in by_day.items():
        day_rows = [
            {
                "person_name": r.person_name,
                "work_content": r.work_content(),
                "hours": min(10.0, max(2.0, len(r.items) * 0.45)),
                "output_count": float(len(r.items)),
                "quality_hint": 0.8 if len(r.items) >= 5 else 0.7,
                "raw_excerpt": r.raw[:500],
            }
            for r in reps
        ]
        db.insert_reports(day, day_rows)

    history_scores: dict[str, list[float]] = {}
    for r in rows:
        hist = db.person_history(r["person_name"], limit=30)
        history_scores[r["person_name"]] = [float(h["score"]) for h in hist]

    # 月度打分：把每人汇总行当作「当月表现」
    bonus_cfg = dict(cfg.get("bonus") or {})
    # 全员按人效分摊满额奖金池（低分也会拿到，但很少）
    bonus_cfg["min_score_to_bonus"] = 0
    bonus_cfg["score_to_share_power"] = 1.35
    cfg = {**cfg, "bonus": bonus_cfg}

    scores = score_people(rows, cfg, history_scores)
    base = float((cfg.get("salary") or {}).get("fixed_base_cny") or 2000)
    sal_map = fixed_salary_map([s["person_name"] for s in scores], base)
    # 固定底薪模式：奖金按人效池全额分摊，不因底薪封顶截断
    cfg_pay = {
        **cfg,
        "payroll": {**(cfg.get("payroll") or {}), "bonus_as_percent_of_base_cap": 99.0},
    }
    scores = merge_scores_with_salary(scores, sal_map, cfg_pay)

    # 覆盖 advice：固定底薪口径
    for s in scores:
        s["base_salary"] = base
        s["month_salary"] = base
        s["total_suggest"] = round(base + float(s.get("bonus_suggest") or 0), 2)
        days = next((r["report_days"] for r in rows if r["person_name"] == s["person_name"]), 1)
        items = int(s.get("output_count") or 0)
        if s["risk_level"] == "suggest_exit":
            s["advice"] = f"本月汇报{days}天/{items}条，人效偏低；底薪按{base:.0f}，建议奖金0，先约谈。"
        elif s["risk_level"] == "warn":
            s["advice"] = f"本月汇报{days}天/{items}条，产出偏少；底薪{base:.0f}，建议少奖或观察。"
        else:
            s["advice"] = f"本月汇报{days}天/{items}条；底薪固定{base:.0f}，建议奖金{s['bonus_suggest']:.0f}，合计约{s['total_suggest']:.0f}。"

    report_date = f"{period}-01"
    db.upsert_scores(report_date, scores)

    out_dir = hub / "人效产出" / period
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = out_dir / f"人效奖金建议_{period}.xlsx"
    _write_result_xlsx(scores, xlsx_path, period=period, base=base, pool=float(bonus_cfg.get("monthly_pool_cny") or 20000))

    # 桌面副本方便老板打开
    desk = Path.home() / "Desktop" / f"泽众智管_人效奖金_{period}.xlsx"
    try:
        import shutil

        shutil.copy2(xlsx_path, desk)
    except Exception:  # noqa: BLE001
        desk = None

    summary = {
        "period": period,
        "people": len(scores),
        "fixed_base": base,
        "bonus_pool": float(bonus_cfg.get("monthly_pool_cny") or 20000),
        "total_bonus_allocated": round(sum(float(s.get("bonus_suggest") or 0) for s in scores), 2),
        "xlsx": str(xlsx_path),
        "desktop_copy": str(desk) if desk else None,
        "ranking": [
            {
                "name": s["person_name"],
                "score": s["score"],
                "items": s["output_count"],
                "days": next((r["report_days"] for r in rows if r["person_name"] == s["person_name"]), 0),
                "bonus": s["bonus_suggest"],
                "salary": base,
                "total": s["total_suggest"],
                "risk": s["risk_level"],
                "advice": s["advice"],
            }
            for s in scores
        ],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _write_result_xlsx(scores: list[dict[str, Any]], path: Path, *, period: str, base: float, pool: float) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "人效奖金"
    ws["A1"] = f"泽众智管 · {period} 人效与奖金建议"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"底薪统一按 {base:.0f} 元；月奖金池 {pool:.0f} 元；按人效分摊（oMLX未连时用规则打分）"
    headers = ["排名", "姓名", "人效分", "事项数", "建议奖金", "固定底薪", "建议合计", "风险", "建议"]
    for i, h in enumerate(headers, 1):
        cell = ws.cell(row=4, column=i, value=h)
        cell.font = Font(bold=True)
    for i, s in enumerate(scores, 1):
        r = 4 + i
        vals = [
            i,
            s["person_name"],
            s["score"],
            int(s.get("output_count") or 0),
            float(s.get("bonus_suggest") or 0),
            base,
            float(s.get("total_suggest") or base),
            {"normal": "正常", "warn": "预警", "suggest_exit": "辞退观察"}.get(s["risk_level"], s["risk_level"]),
            s.get("advice") or "",
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.alignment = Alignment(wrap_text=True, vertical="center")
    ws.column_dimensions["B"].width = 12
    ws.column_dimensions["I"].width = 55
    wb.save(path)


if __name__ == "__main__":
    s = run_monthly()
    print(json.dumps(s, ensure_ascii=False, indent=2))
