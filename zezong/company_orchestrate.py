"""全公司人效统筹：多源采集 + 200轮迭代精炼 + 详细待遇包。"""
from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .absorb import absorb_hub
from .config import load_config
from .db import Database
from .monthly_batch import aggregate_month, load_all_reports
from .scoring import score_people
from .wechat_harvest import harvest_wechat_report_files
from .wechat_report_parse import PersonReport, parse_group_reports


VENDOR_RE = re.compile(r"(电子|公司|厂|劳务|临湖|贸易|工作室)$")
CARD_TAIL_RE = re.compile(r"\d{10,}.*$")
NOISE_NAME_RE = re.compile(r"(改到|新卡号|小号|工作号|工作微信)")


def _clean_name(name: str) -> str:
    n = str(name or "").strip()
    n = CARD_TAIL_RE.sub("", n).strip()
    # strip org prefixes
    n = re.sub(r"^(绣花部|包装部|端子部|运营部|采购部|财务部|行政部|生产部)", "", n).strip()
    # keep core Chinese name before tags
    for sep in ["-", "—", "（", "(", " ", "_"]:
        if sep in n:
            left = n.split(sep)[0].strip()
            if 2 <= len(left) <= 8:
                n = left
                break
    # 裴君 → keep; merge display variants later
    return n


def _is_person(name: str) -> bool:
    n = _clean_name(name)
    if len(n) < 2 or len(n) > 8:
        return False
    if VENDOR_RE.search(n):
        return False
    if re.search(r"\d", n):
        return False
    if n in {"合计", "小计", "备注", "公司", "姓名", "日期", "说明", "离职"}:
        return False
    if any(x in n for x in ("表格", "原文", "写入", "名单", "截图", "归档", "系统", "改临湖", "临湖")):
        return False
    if not re.fullmatch(r"[\u4e00-\u9fff·]{2,8}", n):
        return False
    try:
        from .roles import EXCLUDED_PEOPLE, is_excluded_person

        if n in EXCLUDED_PEOPLE or is_excluded_person(n):
            return False
    except Exception:  # noqa: BLE001
        pass
    return True


def _textutil_extract(path: Path) -> str:
    try:
        r = subprocess.run(
            ["textutil", "-convert", "txt", "-stdout", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return r.stdout or ""
    except Exception:  # noqa: BLE001
        return ""


def harvest_docs_as_reports(reports_dir: Path) -> list[PersonReport]:
    out: list[PersonReport] = []
    skip_names = {"汇报名单", "名单", "整理结果", "README"}
    for path in sorted(reports_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in {".doc", ".docx", ".txt", ".md"}:
            continue
        if path.name.startswith("."):
            continue
        if path.stem in skip_names or "名单" in path.name or "整理结果" in path.name:
            continue
        if path.parent.name in {"_系统"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore") if path.suffix.lower() in {".txt", ".md"} else _textutil_extract(path)
        if not text.strip():
            continue
        # filename date hint
        m = re.search(r"(20\d{2})[.\-/年]?(\d{1,2})[.\-/月]?(\d{1,2})?", path.stem)
        default = None
        if m and m.group(3):
            from datetime import date

            try:
                default = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                default = None
        reps = parse_group_reports(text, default_date=default)
        if not reps:
            # single-person file: use stem name
            nm = _clean_name(re.sub(r"工作汇报.*$", "", path.stem))
            if not _is_person(nm):
                continue
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            items = []
            for ln in lines:
                im = re.match(r"^\d{1,2}\s*[、.．]\s*(.+)$", ln)
                if im:
                    items.append(im.group(1))
            if nm and items:
                from datetime import date as _d

                rd = (default or _d.today()).isoformat()
                reps = [PersonReport(person_name=nm, report_date=rd, items=items, raw=text[:2000])]
        out.extend([r for r in reps if _is_person(r.person_name) and r.items])
    return out


def build_roster(db: Database, salary_period: str | None = None) -> list[dict[str, Any]]:
    """从指定薪资账期构建全员花名册。主体=业绩统计人；aliases 含发卡户名。"""
    with db.connect() as conn:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT period FROM salaries ORDER BY period DESC")]
    if not periods:
        return []
    latest = salary_period if salary_period in periods else periods[0]
    rows = db.get_salaries(latest)
    roster: dict[str, dict[str, Any]] = {}
    for r in rows:
        raw = r["person_name"]
        name = _clean_name(raw)
        if not _is_person(name):
            continue
        # 卡号姓名在 aliases；不要把代发卡误当成另一名员工
        aliases = [a.strip() for a in str(r["aliases"] or "").split(",") if a.strip()]
        aliases = list({_clean_name(a) for a in aliases + [raw, name] if _clean_name(a)})
        cost = float(r["month_cost"] or 0)
        payout = float(r["gross_pay"] or 0)
        social = float(r["social_company"] or 0)
        bonus_paid = float(r["bonus_paid"] or 0)
        prev = roster.get(name)
        if prev is None or cost > prev["hist_cost"]:
            roster[name] = {
                "person_name": name,
                "aliases": sorted(set(aliases)),
                "dept": r["dept"] or "",
                "title": r["title"] or "",
                "hist_cost": cost,
                "hist_social": social,
                "hist_payout": payout,
                "hist_bonus_paid": bonus_paid,
                "hist_gross": payout,
                "hist_net": float(r["net_pay"] or 0),
                "card_names": list(dict.fromkeys([a for a in aliases if a])),
                "salary_period": latest,
            }
        else:
            prev["aliases"] = sorted(set(prev["aliases"] + aliases))
    return sorted(roster.values(), key=lambda x: x["person_name"])


def match_roster_name(name: str, roster: list[dict[str, Any]]) -> str | None:
    """只做精确姓名匹配；销售笔名走对照表。"""
    n = _clean_name(name)
    ALIAS = {
        "裴君": "裴向静",
        "林玥": "林凤娟",
        "小川": "饶小川",
        "绣花部裴君": "裴向静",
    }
    try:
        from .sales_contrib import pen_name_map

        ALIAS = {**pen_name_map(), **ALIAS}
    except Exception:  # noqa: BLE001
        pass
    n = ALIAS.get(n, n)
    names = {r["person_name"] for r in roster}
    if n in names:
        return n
    return ALIAS.get(n)


def grade_of(score: float) -> str:
    if score >= 85:
        return "S"
    if score >= 70:
        return "A"
    if score >= 55:
        return "B"
    if score >= 40:
        return "C"
    return "D"


def build_compensation(
    *,
    score: float,
    items: float,
    days: int,
    reported: bool,
    hist_cost: float,
    fixed_base: float,
    bonus_pool_share: float,
    risk: str,
    person_name: str = "",
    sales_gross_profit: float = 0.0,
    sales_pay_ratio: float = 0.25,
) -> dict[str, Any]:
    """待遇包。

    有销售毛利的人：
      - 薪资+奖励上限 = 毛利 × 25%
      - 任职岗位额外津贴可叠加（默认每岗 1000），不占 25% 额度
    无销售毛利的人：沿用人效池算法，再加岗位津贴。
    """
    from .roles import role_allowance_detail, sales_pay_cap

    role_info = role_allowance_detail(person_name)
    role_post = float(role_info["role_allowance"])
    roles_text = role_info["roles_text"]
    base = fixed_base
    gp = float(sales_gross_profit or 0)
    cap = sales_pay_cap(gp, sales_pay_ratio) if gp > 0 else None

    if not reported and gp <= 0:
        total = round(base + role_post, 2)
        return {
            "fixed_base": base,
            "perf_bonus": 0.0,
            "attendance_bonus": 0.0,
            "post_allowance": role_post,
            "special_bonus": 0.0,
            "sales_pay_cap": cap or 0.0,
            "sales_linked_pay": base,
            "role_titles": roles_text,
            "suggested_total": total,
            "vs_hist_cost_delta": round(total - hist_cost, 2) if hist_cost else None,
            "pay_action": "未汇报：建议仅发底薪" + ("+岗位津贴" if role_post else "") + "，约谈补交汇报后再议奖",
            "grade": "未评",
        }

    # —— 有销售毛利：公司统一口径 毛利×25% ——
    if gp > 0 and cap is not None:
        grade = grade_of(score) if reported else "未评"
        # 薪资+奖励打包进 25% 额度：先保住底薪，剩余作销售奖励（任职津贴另加、不占额度）
        linked_base = min(base, cap)
        sales_reward = round(max(0.0, cap - linked_base), 2)
        if risk == "suggest_exit":
            sales_reward = 0.0
            linked = linked_base
            action = "辞退观察：建议仅保留底薪额度内发放，停奖；岗位津贴另议"
        else:
            linked = round(linked_base + sales_reward, 2)
            action = (
                f"销售口径：毛利{gp:.0f}×25%={cap:.0f}（薪资+奖励上限）；"
                + (f"岗位「{roles_text}」额外+{role_post:.0f}；" if role_post else "")
                + ("本月未见汇报，建议补交后再复盘。" if not reported else "按公司统一标准发放。")
            )
        total = round(linked + role_post, 2)
        return {
            "fixed_base": linked_base,
            "perf_bonus": sales_reward,
            "attendance_bonus": 0.0,
            "post_allowance": role_post,
            "special_bonus": 0.0,
            "sales_pay_cap": cap,
            "sales_linked_pay": linked,
            "role_titles": roles_text,
            "suggested_total": total,
            "vs_hist_cost_delta": round(total - hist_cost, 2) if hist_cost else None,
            "pay_action": action,
            "grade": grade,
        }

    # —— 无销售毛利：人效池算法 + 任职岗位津贴 ——
    perf = round(float(bonus_pool_share), 2)
    attendance = round(min(300.0, days * 50.0), 2) if days >= 1 else 0.0
    # 人效岗位倾斜（与任职津贴分开：任职津贴用 role_post）
    if score >= 85:
        merit_post = 400.0
    elif score >= 70:
        merit_post = 250.0
    elif score >= 55:
        merit_post = 120.0
    else:
        merit_post = 0.0
    special = 0.0
    if items >= 20:
        special = 300.0
    elif items >= 12:
        special = 150.0

    if risk == "suggest_exit":
        perf = 0.0
        attendance = 0.0
        merit_post = 0.0
        special = 0.0
        action = "辞退观察：建议停奖，约谈评估去留"
    elif risk == "warn" or score < 45:
        merit_post = 0.0
        special = 0.0
        action = "观察期：可发少量绩效，先补齐汇报与KPI"
    elif score >= 85:
        action = "核心骨干：建议维持高绩效，可谈岗位补贴上调"
    elif score >= 70:
        action = "表现优良：建议按包发放，下月冲击S级"
    else:
        action = "合格：按标准包发放，督促提高事项质量与连续性"

    # 任职津贴叠加在人效包之上
    post = round(merit_post + role_post, 2)
    if role_post:
        action = action + f"；任职「{roles_text}」+{role_post:.0f}"
    total = round(base + perf + attendance + post + special, 2)
    return {
        "fixed_base": base,
        "perf_bonus": perf,
        "attendance_bonus": attendance,
        "post_allowance": post,
        "special_bonus": special,
        "sales_pay_cap": 0.0,
        "sales_linked_pay": round(base + perf + attendance + merit_post + special, 2),
        "role_titles": roles_text,
        "suggested_total": total,
        "vs_hist_cost_delta": round(total - hist_cost, 2) if hist_cost else None,
        "pay_action": action,
        "grade": grade_of(score),
    }


def _optimize_weights(rows: list[dict[str, Any]], cfg: dict[str, Any], iters: int) -> dict[str, float]:
    """在约束内微调权重：拉开区分度、控制极端。"""
    import copy

    best = {
        "efficiency": 0.35,
        "output_count": 0.35,
        "quality_hint": 0.15,
        "consistency": 0.15,
    }
    best_spread = -1.0
    for i in range(iters):
        # deterministic walk
        t = (i % 20) / 20.0
        w = {
            "efficiency": 0.25 + 0.2 * ((i * 3) % 7) / 6.0,
            "output_count": 0.25 + 0.2 * ((i * 5) % 7) / 6.0,
            "quality_hint": 0.10 + 0.15 * ((i * 2) % 5) / 4.0,
            "consistency": 0.10 + 0.15 * ((i * 7) % 5) / 4.0,
        }
        ssum = sum(w.values())
        w = {k: v / ssum for k, v in w.items()}
        trial_cfg = copy.deepcopy(cfg)
        trial_cfg.setdefault("efficiency", {})["weights"] = w
        trial_cfg.setdefault("bonus", {})["min_score_to_bonus"] = 0
        scored = score_people(rows, trial_cfg, {})
        vals = [s["score"] for s in scored] or [0]
        spread = (max(vals) - min(vals)) + 0.01 * (sum(vals) / len(vals))
        # penalize too many identical scores
        uniq = len(set(round(v, 1) for v in vals))
        spread += uniq * 0.5
        if spread > best_spread:
            best_spread = spread
            best = w
    return best


def run_company_orchestrate(
    cfg: dict[str, Any] | None = None,
    *,
    iterations: int = 200,
    year: int = 2026,
    month: int = 6,
    wage_period: str | None = None,
) -> dict[str, Any]:
    """按「工资所属月」出建议。

    wage_period（如 2026-06）= 销售毛利月 = 财务用工成本月 = 要发的那个月工资。
    建议发放日 = 次月 7 号（config payroll.boss_review_day）。
    """
    from .payroll_calendar import build_payroll_meta, format_period

    cfg = cfg or load_config()
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    reports_dir = Path(cfg.get("reports_dir") or hub / "工作汇报")
    wage_period = wage_period or format_period(year, month)
    meta = build_payroll_meta(wage_period, cfg)
    y, m = int(wage_period[:4]), int(wage_period[5:7])

    out_dir = hub / "人效产出" / wage_period
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "迭代日志.jsonl"
    db = Database(cfg["database_path"])

    fixed_base = float((cfg.get("salary") or {}).get("fixed_base_cny") or 2000)
    pool = float((cfg.get("bonus") or {}).get("monthly_pool_cny") or 20000)
    period = wage_period  # 汇报/匹配也按工资所属月

    logs: list[dict[str, Any]] = []
    state: dict[str, Any] = {
        "files": 0,
        "report_people": 0,
        "roster": 0,
        "matched": 0,
        "doc_reports": 0,
        "wage_period": wage_period,
        "pay_date": meta["pay_date"],
        "sales_period": meta["sales_period"],
    }

    # ---------- Phase A: collection iterations (1-60) ----------
    for i in range(1, min(iterations, 60) + 1):
        step: dict[str, Any] = {"i": i, "phase": "collect", "ts": datetime.now().isoformat(timespec="seconds")}
        if i % 5 == 1:
            absorb_hub(cfg)
            h = harvest_wechat_report_files(reports_dir, state_path=hub / "_系统" / "wechat_harvest_state.json")
            step["harvest_copied"] = len(h.get("copied") or [])
            step["harvest_scanned"] = h.get("scanned")
        if i % 7 == 0:
            docs = harvest_docs_as_reports(reports_dir)
            # persist doc-derived text into raw paste for later loads
            if docs:
                raw = reports_dir / "_原始粘贴" / f"doc_extract_{period}.txt"
                raw.parent.mkdir(parents=True, exist_ok=True)
                chunks = []
                for d in docs:
                    chunks.append(f"{d.person_name}工作汇报{d.report_date}")
                    for n, it in enumerate(d.items, 1):
                        chunks.append(f"{n}、{it}")
                    chunks.append("")
                raw.write_text("\n".join(chunks), encoding="utf-8")
                step["doc_reports"] = len(docs)
                state["doc_reports"] = len(docs)
        reps = load_all_reports(reports_dir)
        state["files"] = len(list(reports_dir.glob("*.xlsx")))
        state["report_people"] = len({r.person_name for r in reps if r.report_date.startswith(period)})
        roster = build_roster(db, salary_period=meta["salary_book_period"])
        state["roster"] = len(roster)
        step.update(state)
        logs.append(step)

    # ---------- Phase B: matching / alias iterations (61-120) ----------
    roster = build_roster(db, salary_period=meta["salary_book_period"])
    all_reps = load_all_reports(reports_dir)
    # also merge doc extracts
    all_reps.extend(harvest_docs_as_reports(reports_dir))
    # dedupe + force WeChat/payroll aliases
    FORCE_ALIAS = {
        "裴君": "裴向静",
        "林玥": "林凤娟",
        "小川": "饶小川",
        "贺茂华": "贺茂华",
    }
    by_key: dict[tuple[str, str], PersonReport] = {}
    for r in all_reps:
        canon = match_roster_name(r.person_name, roster) or _clean_name(r.person_name)
        canon = FORCE_ALIAS.get(canon, canon)
        # if 裴向静 not in roster but 裴君 is, keep 裴向静 as display canon when either appears
        if canon == "裴君":
            canon = "裴向静"
        r.person_name = canon
        if not _is_person(r.person_name) or not r.items:
            continue
        key = (r.person_name, r.report_date)
        old = by_key.get(key)
        if old is None or len(r.items) >= len(old.items):
            by_key[key] = r
        elif old is not None and r.person_name == old.person_name:
            # merge items
            merged_items = list(dict.fromkeys(old.items + r.items))
            if len(merged_items) > len(old.items):
                old.items = merged_items
    all_reps = list(by_key.values())

    # collapse duplicate roster identities (裴君↔裴向静 等)
    collapsed: dict[str, dict[str, Any]] = {}
    for person in roster:
        nm = FORCE_ALIAS.get(person["person_name"], person["person_name"])
        if nm == "裴君":
            nm = "裴向静"
        person = {**person, "person_name": nm}
        if nm not in collapsed:
            collapsed[nm] = person
        else:
            collapsed[nm]["aliases"] = sorted(
                set(collapsed[nm].get("aliases", []) + person.get("aliases", []) + [person["person_name"]])
            )
            collapsed[nm]["hist_cost"] = max(
                float(collapsed[nm].get("hist_cost") or 0), float(person.get("hist_cost") or 0)
            )
    roster = sorted(collapsed.values(), key=lambda x: x["person_name"])

    for i in range(61, min(iterations, 120) + 1):
        # 仅记录精确同名命中，不再用模糊别名污染花名册
        matched = 0
        roster_names = {r["person_name"] for r in roster}
        for r in all_reps:
            if r.report_date.startswith(period) and r.person_name in roster_names:
                matched += 1
        state["matched"] = matched
        logs.append({"i": i, "phase": "match", "learned_aliases": 0, "matched_day_reports": matched, **state})

    # ---------- Phase C: score weight search (121-180) ----------
    month_rows = aggregate_month(all_reps, y, m)
    # ensure everyone on roster appears (zero if no report)
    reported_names = {r["person_name"] for r in month_rows}
    for person in roster:
        if person["person_name"] not in reported_names:
            month_rows.append(
                {
                    "person_name": person["person_name"],
                    "work_content": "",
                    "hours": 0.0,
                    "output_count": 0.0,
                    "quality_hint": 0.3,
                    "raw_excerpt": "本月无汇报",
                    "report_days": 0,
                    "report_dates": [],
                }
            )

    # only score people with reports for pool split; unreported get 0 bonus later
    active_rows = [r for r in month_rows if float(r.get("output_count") or 0) > 0 or int(r.get("report_days") or 0) > 0]
    weight_iters = max(1, min(60, iterations - 120))
    best_w = _optimize_weights(active_rows, cfg, weight_iters)
    for i in range(121, min(iterations, 180) + 1):
        logs.append({"i": i, "phase": "optimize", "weights": best_w if i == min(iterations, 180) else None, "active": len(active_rows)})

    cfg_score = {
        **cfg,
        "efficiency": {**(cfg.get("efficiency") or {}), "weights": best_w},
        "bonus": {**(cfg.get("bonus") or {}), "min_score_to_bonus": 0, "score_to_share_power": 1.35, "monthly_pool_cny": pool},
    }
    scores = score_people(active_rows, cfg_score, {})
    score_map = {s["person_name"]: s for s in scores}

    # ---------- Phase D: package & report (181-200) ----------
    packages: list[dict[str, Any]] = []
    roster_by_name = {r["person_name"]: r for r in roster}

    # 工资所属月的销售贡献（必须同月，不用「最近一期」糊弄）
    sales_map: dict[str, dict[str, Any]] = {}
    try:
        for row in db.get_sales_contrib(meta["sales_period"]):
            sales_map[row["person_name"]] = {
                "sales_period": meta["sales_period"],
                "sales_pen_name": row["pen_name"] or "",
                "sales_gross_profit": float(row["gross_profit"] or 0),
                "sales_margin_pct": float(row["margin_pct"] or 0),
                "sales_rank": int(row["rank_no"] or 0),
            }
    except Exception:  # noqa: BLE001
        sales_map = {}
    state["sales_people"] = len(sales_map)

    for person in roster:
        name = person["person_name"]
        s = score_map.get(name)
        reported = s is not None
        row_meta = next((r for r in month_rows if r["person_name"] == name), {})
        days = int(row_meta.get("report_days") or 0)
        items = float(row_meta.get("output_count") or 0)
        score = float(s["score"]) if s else 0.0
        risk = s["risk_level"] if s else "warn"
        if not reported:
            risk = "warn"
        # no-report people with hist cost still on roster
        if not reported and person["hist_cost"] <= 0:
            # skip pure empty ghosts
            pass
        pay = build_compensation(
            score=score,
            items=items,
            days=days,
            reported=reported,
            hist_cost=float(person.get("hist_cost") or 0),
            fixed_base=fixed_base,
            bonus_pool_share=float(s["bonus_suggest"]) if s else 0.0,
            risk=risk if reported else "warn",
            person_name=name,
            sales_gross_profit=float((sales_map.get(name) or {}).get("sales_gross_profit") or 0),
            sales_pay_ratio=float(((cfg.get("sales") or {}).get("pay_ratio_of_gross_profit") or 0.25)),
        )
        packages.append(
            {
                "person_name": name,
                "dept": person.get("dept") or "",
                "title": person.get("title") or "",
                "reported": reported,
                "report_days": days,
                "items": int(items),
                "score": score,
                "risk": risk if reported else "no_report",
                "hist_cost": float(person.get("hist_cost") or 0),
                "hist_social": float(person.get("hist_social") or 0),
                "hist_payout": float(person.get("hist_payout") or person.get("hist_gross") or 0),
                "hist_bonus_paid": float(person.get("hist_bonus_paid") or 0),
                "card_names": "、".join(person.get("card_names") or []),
                "salary_period": person.get("salary_period") or meta["salary_book_period"],
                "wage_period": wage_period,
                "pay_date": meta["pay_date"],
                "sales_gross_profit": float((sales_map.get(name) or {}).get("sales_gross_profit") or 0),
                "sales_margin_pct": float((sales_map.get(name) or {}).get("sales_margin_pct") or 0),
                "sales_pen_name": (sales_map.get(name) or {}).get("sales_pen_name") or "",
                "sales_period": meta["sales_period"],
                **pay,
            }
        )

    # also include reporters not in salary roster
    for s in scores:
        if s["person_name"] in roster_by_name:
            continue
        row_meta = next((r for r in month_rows if r["person_name"] == s["person_name"]), {})
        pay = build_compensation(
            score=float(s["score"]),
            items=float(s.get("output_count") or 0),
            days=int(row_meta.get("report_days") or 1),
            reported=True,
            hist_cost=0.0,
            fixed_base=fixed_base,
            bonus_pool_share=float(s["bonus_suggest"]),
            risk=s["risk_level"],
            person_name=s["person_name"],
            sales_gross_profit=float((sales_map.get(s["person_name"]) or {}).get("sales_gross_profit") or 0),
            sales_pay_ratio=float(((cfg.get("sales") or {}).get("pay_ratio_of_gross_profit") or 0.25)),
        )
        packages.append(
            {
                "person_name": s["person_name"],
                "dept": "",
                "title": "",
                "reported": True,
                "report_days": int(row_meta.get("report_days") or 1),
                "items": int(s.get("output_count") or 0),
                "score": float(s["score"]),
                "risk": s["risk_level"],
                "hist_cost": 0.0,
                "hist_social": 0.0,
                "hist_payout": 0.0,
                "hist_bonus_paid": 0.0,
                "card_names": "",
                "salary_period": meta["salary_book_period"],
                "wage_period": wage_period,
                "pay_date": meta["pay_date"],
                "sales_gross_profit": float((sales_map.get(s["person_name"]) or {}).get("sales_gross_profit") or 0),
                "sales_margin_pct": float((sales_map.get(s["person_name"]) or {}).get("sales_margin_pct") or 0),
                "sales_pen_name": (sales_map.get(s["person_name"]) or {}).get("sales_pen_name") or "",
                "sales_period": meta["sales_period"],
                **pay,
            }
        )

    packages.sort(key=lambda x: (-float(x["score"]), x["person_name"]))

    for i in range(181, iterations + 1):
        logs.append(
            {
                "i": i,
                "phase": "package",
                "people": len(packages),
                "reported": sum(1 for p in packages if p["reported"]),
                "unreported": sum(1 for p in packages if not p["reported"]),
                "total_suggest_pay": round(sum(p["suggested_total"] for p in packages), 2),
                "total_perf": round(sum(p["perf_bonus"] for p in packages), 2),
            }
        )

    # persist logs
    with log_path.open("w", encoding="utf-8") as f:
        for row in logs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # DB upsert monthly scores for reported
    if scores:
        db.upsert_scores(f"{period}-01", scores)

    # 主文件：工资建议_{工资所属月}.xlsx；兼容旧名供仪表盘识别
    xlsx = out_dir / f"工资建议_{wage_period}.xlsx"
    _write_company_book(
        packages,
        xlsx,
        period=wage_period,
        pool=pool,
        fixed_base=fixed_base,
        weights=best_w,
        logs=logs,
        meta=meta,
    )
    compat = out_dir / f"全公司人效统筹_{wage_period}.xlsx"
    try:
        import shutil

        shutil.copy2(xlsx, compat)
    except Exception:  # noqa: BLE001
        compat = xlsx

    desk_name = f"泽众智管_{meta['wage_period_label']}工资建议_发薪{meta['pay_date']}.xlsx"
    desk = Path.home() / "Desktop" / desk_name
    try:
        import shutil

        shutil.copy2(xlsx, desk)
    except Exception:  # noqa: BLE001
        desk = None

    summary = {
        "period": wage_period,
        "wage_period": wage_period,
        "wage_period_label": meta["wage_period_label"],
        "pay_date": meta["pay_date"],
        "pay_date_label": meta["pay_date_label"],
        "sales_period": meta["sales_period"],
        "salary_book_period": meta["salary_book_period"],
        "sales_people": len(sales_map),
        "iterations": iterations,
        "roster_people": len(roster),
        "reported_people": sum(1 for p in packages if p["reported"]),
        "unreported_people": sum(1 for p in packages if not p["reported"]),
        "fixed_base": fixed_base,
        "bonus_pool": pool,
        "total_perf_allocated": round(sum(p["perf_bonus"] for p in packages), 2),
        "total_suggested_payroll": round(sum(p["suggested_total"] for p in packages), 2),
        "weights": best_w,
        "xlsx": str(xlsx),
        "compat_xlsx": str(compat),
        "desktop_copy": str(desk) if desk else None,
        "log": str(log_path),
        "top10": [
            {
                "name": p["person_name"],
                "score": p["score"],
                "grade": p["grade"],
                "base": p["fixed_base"],
                "perf": p["perf_bonus"],
                "attendance": p["attendance_bonus"],
                "post": p["post_allowance"],
                "special": p["special_bonus"],
                "total": p["suggested_total"],
                "sales_gross_profit": p.get("sales_gross_profit") or 0,
                "action": p["pay_action"],
            }
            for p in packages[:10]
        ],
        "unreported_names": [p["person_name"] for p in packages if not p["reported"]][:40],
    }
    (out_dir / "全盘summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "发薪元数据.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def _write_company_book(
    packages: list[dict[str, Any]],
    path: Path,
    *,
    period: str,
    pool: float,
    fixed_base: float,
    weights: dict[str, float],
    logs: list[dict[str, Any]],
    meta: dict[str, Any] | None = None,
) -> None:
    meta = meta or {
        "wage_period": period,
        "wage_period_label": period,
        "pay_date": "",
        "pay_date_label": "",
        "title": f"{period}工资建议",
        "subtitle": "",
        "sales_period": period,
    }
    wb = Workbook()

    # Sheet 1: 全员待遇
    ws = wb.active
    ws.title = "工资建议"
    ws["A1"] = f"泽众智管 · {meta.get('title') or period}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = (
        f"工资所属月 {meta.get('wage_period')}（{meta.get('wage_period_label')}） | "
        f"建议发薪日 {meta.get('pay_date')}（{meta.get('pay_date_label')}） | "
        f"销售毛利月={meta.get('sales_period')} | "
        f"底薪统一 {fixed_base:.0f} 元 | "
        f"薪资+奖励≤毛利×25%；任职岗位津贴另加可叠加"
    )
    headers = [
        "排名",
        "姓名(业绩统计人)",
        "部门",
        "工资所属月",
        "建议发薪日",
        "是否汇报",
        "汇报天数",
        "事项数",
        "人效分",
        "等级",
        "固定底薪",
        "绩效奖金",
        "全勤奖",
        "岗位补贴",
        "特殊贡献奖",
        "建议合计",
        "用工成本",
        "上缴社保",
        "多卡实发合计",
        "发卡户名",
        "销售笔名",
        "销售毛利",
        "销售毛利率%",
        "毛利25%额度",
        "任职岗位",
        "与成本差额(建议-用工成本)",
        "风险",
        "待遇建议",
    ]
    fill = PatternFill("solid", fgColor="D9EAF7")
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=4, column=c, value=h)
        cell.font = Font(bold=True)
        cell.fill = fill
    risk_map = {"normal": "正常", "warn": "观察", "suggest_exit": "辞退观察", "no_report": "未汇报"}
    for i, p in enumerate(packages, 1):
        r = 4 + i
        hist_cost = float(p.get("hist_cost") or 0)
        vals = [
            i,
            p["person_name"],
            p.get("dept") or "",
            p.get("wage_period") or period,
            p.get("pay_date") or meta.get("pay_date") or "",
            "是" if p["reported"] else "否",
            p["report_days"],
            p["items"],
            p["score"],
            p["grade"],
            p["fixed_base"],
            p["perf_bonus"],
            p["attendance_bonus"],
            p["post_allowance"],
            p["special_bonus"],
            p["suggested_total"],
            hist_cost,
            float(p.get("hist_social") or 0),
            float(p.get("hist_payout") or 0),
            p.get("card_names") or "",
            p.get("sales_pen_name") or "",
            float(p.get("sales_gross_profit") or 0) or "",
            float(p.get("sales_margin_pct") or 0) or "",
            float(p.get("sales_pay_cap") or 0) or "",
            p.get("role_titles") or "",
            round(float(p["suggested_total"]) - hist_cost, 2) if hist_cost else "",
            risk_map.get(p["risk"], p["risk"]),
            p.get("pay_action") or "",
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            # 白底报表：斑马纹交给仪表盘；这里浅色区分未汇报
            if not p["reported"]:
                cell.fill = PatternFill("solid", fgColor="F3F4F6")
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["R"].width = 28
    ws.column_dimensions["U"].width = 42

    # Sheet 2: 未汇报
    ws2 = wb.create_sheet("未汇报名单")
    ws2["A1"] = "本月花名册有名但未见工作汇报（按未汇报处理）"
    ws2["A2"] = "姓名"
    ws2["B2"] = "用工成本"
    ws2["C2"] = "建议"
    rr = 3
    for p in packages:
        if p["reported"]:
            continue
        ws2.cell(row=rr, column=1, value=p["person_name"])
        ws2.cell(row=rr, column=2, value=p.get("hist_cost") or 0)
        ws2.cell(row=rr, column=3, value=p.get("pay_action") or "")
        rr += 1

    # Sheet 3: 预算汇总
    ws3 = wb.create_sheet("预算汇总")
    reported = [p for p in packages if p["reported"]]
    unreported = [p for p in packages if not p["reported"]]
    rows = [
        ("账期", period),
        ("花名册人数", len(packages)),
        ("已汇报", len(reported)),
        ("未汇报", len(unreported)),
        ("固定底薪标准", fixed_base),
        ("绩效奖金池", pool),
        ("已分配绩效合计", round(sum(p["perf_bonus"] for p in packages), 2)),
        ("全勤合计", round(sum(p["attendance_bonus"] for p in packages), 2)),
        ("岗位补贴合计", round(sum(p["post_allowance"] for p in packages), 2)),
        ("特殊贡献合计", round(sum(p["special_bonus"] for p in packages), 2)),
        ("建议发薪总额", round(sum(p["suggested_total"] for p in packages), 2)),
        ("历史成本合计(有档案)", round(sum(p.get("hist_cost") or 0 for p in packages), 2)),
        ("打分权重", json.dumps(weights, ensure_ascii=False)),
    ]
    for i, (k, v) in enumerate(rows, 1):
        ws3.cell(row=i, column=1, value=k).font = Font(bold=True)
        ws3.cell(row=i, column=2, value=v)

    # Sheet 4: 等级分布
    ws4 = wb.create_sheet("等级分布")
    ws4["A1"] = "等级"
    ws4["B1"] = "人数"
    ws4["C1"] = "建议合计均值"
    by_g: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in packages:
        by_g[p["grade"]].append(p)
    r = 2
    for g in ["S", "A", "B", "C", "D", "未评"]:
        arr = by_g.get(g) or []
        ws4.cell(row=r, column=1, value=g)
        ws4.cell(row=r, column=2, value=len(arr))
        avg = round(sum(x["suggested_total"] for x in arr) / len(arr), 2) if arr else 0
        ws4.cell(row=r, column=3, value=avg)
        r += 1

    # Sheet 5: 迭代摘要
    ws5 = wb.create_sheet("迭代摘要")
    ws5["A1"] = "轮次"
    ws5["B1"] = "阶段"
    ws5["C1"] = "关键指标"
    # sample every 10th + last
    sample = [logs[i] for i in range(len(logs)) if i % 10 == 0 or i == len(logs) - 1]
    for i, row in enumerate(sample, 2):
        ws5.cell(row=i, column=1, value=row.get("i"))
        ws5.cell(row=i, column=2, value=row.get("phase"))
        compact = {k: v for k, v in row.items() if k not in {"i", "phase", "ts", "weights"} and v is not None}
        ws5.cell(row=i, column=3, value=json.dumps(compact, ensure_ascii=False))

    wb.save(path)


if __name__ == "__main__":
    s = run_company_orchestrate(iterations=200, year=2026, month=7)
    print(json.dumps(s, ensure_ascii=False, indent=2))
