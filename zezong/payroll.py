from __future__ import annotations

from datetime import date
from typing import Any


def default_salary_period(for_date: date | None = None) -> str:
    """财务月底维护的是「当月」薪资；老板次月7号审的是上月。"""
    d = for_date or date.today()
    if d.day <= 7:
        # 1-7号通常在审上月
        y, m = d.year, d.month - 1
        if m == 0:
            y, m = y - 1, 12
        return f"{y:04d}-{m:02d}"
    return f"{d.year:04d}-{d.month:02d}"


def merge_scores_with_salary(
    scores: list[dict[str, Any]],
    salary_by_name: dict[str, Any],
    cfg: dict[str, Any],
) -> list[dict[str, Any]]:
    """把人效分接到底薪：输出人效薪比、建议奖金占底薪比例、用工性价比。"""
    cap = float((cfg.get("payroll") or {}).get("bonus_as_percent_of_base_cap") or 0.5)
    out = []
    for s in scores:
        name = s["person_name"]
        sal = salary_by_name.get(name)
        base = float(sal["base_salary"]) if sal is not None else 0.0
        gross = float(sal["gross_pay"]) if sal is not None else 0.0
        net = float(sal["net_pay"]) if sal is not None else 0.0
        month_cost = 0.0
        if sal is not None and "month_cost" in sal.keys():
            month_cost = float(sal["month_cost"] or 0)
        cost = month_cost or gross or base or net
        score = float(s.get("score") or 0)
        bonus = float(s.get("bonus_suggest") or 0)

        # 若有底薪，奖金不超过底薪 cap
        if base > 0 and bonus > base * cap:
            bonus = round(base * cap, 2)
            s = {**s, "bonus_suggest": bonus}

        roi = (score / (cost / 1000.0)) if cost > 0 else score  # 每千元成本的人效分
        bonus_pct = (bonus / base) if base > 0 else 0.0
        advice = s.get("advice") or ""
        if sal is None:
            advice = (advice + "；薪资表无此人，请核对姓名是否一致。").strip("；")
        elif s.get("risk_level") == "suggest_exit" and cost > 0:
            advice = f"辞退观察：月成本约 {cost:.0f} 元，人效分 {score:.0f}，性价比偏低。"
        elif s.get("risk_level") == "warn" and cost > 0:
            advice = f"预警：底薪/应发约 {cost:.0f} 元，产出不足，建议先降奖金、明确KPI。"

        out.append(
            {
                **s,
                "base_salary": base,
                "gross_pay": gross,
                "net_pay": net,
                "bonus_pct_of_base": round(bonus_pct * 100, 1),
                "score_per_1k_cost": round(roi, 2),
                "advice": advice,
                "dept": (sal["dept"] if sal is not None else "") or "",
                "title": (sal["title"] if sal is not None else "") or "",
            }
        )
    out.sort(key=lambda x: x["score"], reverse=True)
    return out
