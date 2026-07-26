"""发薪日历：工资所属月 / 销售毛利月 / 实际发放日。

公司节奏（老板口径）：
1. 月末：录入该月各销售毛利（销售贡献/{YYYY-MM}.json）
2. 次月 7 号：按「该月工资建议」审核发放

因此系统里每张建议表必须标明：
- wage_period  工资所属月（= 销售毛利月）
- pay_date     建议发放日（次月 7 号）
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime
from typing import Any


def parse_period(period: str) -> tuple[int, int]:
    y, m = period.strip().split("-")
    return int(y), int(m)


def format_period(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def pay_date_for_wage_period(wage_period: str, pay_day: int = 7) -> date:
    """工资所属月 → 次月 pay_day 发放。"""
    y, m = parse_period(wage_period)
    py, pm = add_months(y, m, 1)
    last = monthrange(py, pm)[1]
    return date(py, pm, min(pay_day, last))


def wage_period_for_pay_date(d: date | None = None, pay_day: int = 7) -> str:
    """在发放日附近，默认指向「上一个月」的工资账期。

    例：2026-08-07 发的是 2026-07 工资；
        2026-08-01 仍视为准备发 7 月（未到发薪日也先看上月）。
    """
    d = d or date.today()
    y, m = add_months(d.year, d.month, -1)
    return format_period(y, m)


def period_label_zh(period: str) -> str:
    y, m = parse_period(period)
    return f"{y}年{m}月"


def build_payroll_meta(
    wage_period: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = cfg or {}
    pay_day = int(((cfg.get("payroll") or {}).get("boss_review_day") or 7))
    ratio = float(((cfg.get("sales") or {}).get("pay_ratio_of_gross_profit") or 0.25))
    pay_d = pay_date_for_wage_period(wage_period, pay_day=pay_day)
    return {
        "wage_period": wage_period,
        "wage_period_label": period_label_zh(wage_period),
        "sales_period": wage_period,  # 销售毛利月 = 工资所属月
        "salary_book_period": wage_period,  # 财务用工成本底账同月
        "report_period": wage_period,  # 人效汇报同月作参考
        "pay_date": pay_d.isoformat(),
        "pay_date_label": f"{pay_d.year}年{pay_d.month}月{pay_d.day}日",
        "pay_day": pay_day,
        "sales_pay_ratio": ratio,
        "title": f"{period_label_zh(wage_period)}工资建议",
        "subtitle": (
            f"销售毛利×{int(ratio*100)}%为薪资+奖励上限；任职岗位津贴另加；"
            f"建议于 {pay_d.year}-{pay_d.month:02d}-{pay_d.day:02d} 发放"
        ),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
