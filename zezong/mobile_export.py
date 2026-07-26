"""导出手机看板 JSON（泽众智管 iOS）。"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config
from .dashboard import latest_company_xlsx, load_dashboard_rows
from .decision_engine import build_command_brief
from .payroll_calendar import build_payroll_meta
from .modules_map import MODULES


def _brief_for_mobile(cfg: dict[str, Any], period: str | None) -> dict[str, Any]:
    brief = build_command_brief(cfg, period)
    return {
        "period": brief.get("period"),
        "wageLabel": brief.get("wage_label"),
        "payDate": brief.get("pay_date"),
        "salesGrossProfit": brief.get("sales_gross_profit"),
        "wageSuggestTotal": brief.get("wage_suggest_total"),
        "laborCostTotal": brief.get("labor_cost_total"),
        "trafficLights": brief.get("traffic_lights") or {"red": 0, "yellow": 0, "green": 0},
        "mustDecideToday": [
            {
                "moduleId": d.get("module_id"),
                "severity": d.get("severity"),
                "title": d.get("title"),
                "reason": d.get("reason"),
                "action": d.get("action"),
                "owner": d.get("owner"),
            }
            for d in (brief.get("must_decide_today") or [])
        ],
        "modules": [
            {
                "id": m["id"],
                "title": m["title"],
                "owner": m["owner"],
                "one_liner": m["one_liner"],
                "status": m["status"],
            }
            for m in MODULES
        ],
    }


def export_mobile_sync(
    cfg: dict[str, Any] | None = None,
    *,
    period: str | None = None,
    also_copy_to_ios_seed: bool = True,
) -> Path:
    cfg = cfg or load_config()
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    xlsx = latest_company_xlsx(hub, period) or latest_company_xlsx(hub)
    if xlsx is None:
        raise FileNotFoundError("还没有工资建议表，请先在 Mac 版跑一次全盘统筹")

    rows = load_dashboard_rows(xlsx)
    try:
        from .roles import is_excluded_person

        rows = [r for r in rows if not is_excluded_person(str(r.get("person_name") or ""))]
    except Exception:  # noqa: BLE001
        pass
    inferred = period
    if not inferred:
        stem = xlsx.stem
        # 工资建议_2026-06 / 全公司人效统筹_2026-06
        if "_" in stem:
            inferred = stem.split("_")[-1]
        else:
            inferred = datetime.now().strftime("%Y-%m")
    # 行内若有工资所属月，以行为准
    for r in rows:
        if r.get("wage_period"):
            inferred = str(r["wage_period"])
            break

    meta = build_payroll_meta(inferred, cfg)
    people: list[dict[str, Any]] = []
    for r in rows:
        people.append(
            {
                "rank": int(r.get("rank") or 0),
                "name": r.get("person_name") or "",
                "dept": r.get("dept") or "",
                "wagePeriod": r.get("wage_period") or inferred,
                "payDate": r.get("pay_date") or meta["pay_date"],
                "reported": str(r.get("reported") or "") in {"是", "True", "true", "1"},
                "score": round(float(r.get("score") or 0), 1),
                "grade": r.get("grade") or "",
                "fixedBase": round(float(r.get("fixed_base") or 0), 2),
                "perfBonus": round(float(r.get("perf_bonus") or 0), 2),
                "attendanceBonus": round(float(r.get("attendance_bonus") or 0), 2),
                "postAllowance": round(float(r.get("post_allowance") or 0), 2),
                "specialBonus": round(float(r.get("special_bonus") or 0), 2),
                "suggestedTotal": round(float(r.get("suggested_total") or 0), 2),
                "salesPayCap": round(float(r.get("sales_pay_cap") or 0), 2),
                "salesGrossProfit": round(float(r.get("sales_gross_profit") or 0), 2),
                "roleTitles": r.get("role_titles") or "",
                "laborCost": round(float(r.get("hist_cost") or 0), 2),
                "socialPaid": round(float(r.get("hist_social") or 0), 2),
                "cardPayout": round(float(r.get("hist_payout") or 0), 2),
                "cardNames": r.get("card_names") or "",
                "risk": r.get("risk") or "",
                "advice": r.get("advice") or "",
            }
        )

    snap = {
        "app": "泽众智管",
        "kind": "wage_suggestion",
        "period": inferred,
        "wagePeriod": meta["wage_period"],
        "wagePeriodLabel": meta["wage_period_label"],
        "payDate": meta["pay_date"],
        "payDateLabel": meta["pay_date_label"],
        "salesPeriod": meta["sales_period"],
        "salaryPeriod": meta["salary_book_period"],
        "updatedAt": datetime.now().isoformat(timespec="seconds"),
        "source": str(xlsx),
        "fixedBase": float((cfg.get("salary") or {}).get("fixed_base_cny") or 2000),
        "bonusPool": float((cfg.get("bonus") or {}).get("monthly_pool_cny") or 20000),
        "kpi": {
            "people": len(people),
            "reported": sum(1 for p in people if p["reported"]),
            "unreported": sum(1 for p in people if not p["reported"]),
            "suggestedPayroll": round(sum(p["suggestedTotal"] for p in people), 2),
            "perfTotal": round(sum(p["perfBonus"] for p in people), 2),
            "laborCostTotal": round(sum(p["laborCost"] for p in people), 2),
            "cardPayoutTotal": round(sum(p["cardPayout"] for p in people), 2),
            "salesPeople": sum(1 for p in people if p["salesGrossProfit"] > 0),
        },
        "people": people,
        "notes": [
            f"这是【{meta['wage_period_label']}工资】建议，建议于 {meta['pay_date']} 发放",
            "销售毛利月 = 工资所属月；薪资+奖励≤毛利×25%；任职岗位津贴另加",
            "业绩统计人=员工；卡号姓名=发卡户名，可多张",
            "手机版只读看板；改数仍在 Mac「泽众智管」",
            "指挥台：红黄绿灯决策简报已同步",
        ],
        "commandBrief": _brief_for_mobile(cfg, inferred),
    }
    out_dir = hub / "人效产出"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "mobile-sync.json"
    out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")

    desk = Path.home() / "Desktop" / f"泽众智管_mobile-sync_{inferred}.json"
    try:
        shutil.copy2(out, desk)
    except OSError:
        desk = out

    if also_copy_to_ios_seed:
        seed = Path("/Users/admin/.qclaw/workspace/apps/ZezongZhiguan/ZezongZhiguan/Data/SeedData.json")
        if seed.parent.exists():
            shutil.copy2(out, seed)

    return desk if desk.exists() else out


if __name__ == "__main__":
    p = export_mobile_sync(period="2026-06")
    print(p)
