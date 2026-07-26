"""润邦/泽众《财务每月支出劳务明细登记表》导入器。

业务规则：
- 「业绩统计人」= 公司员工（人效与待遇主体）
- 「卡号姓名」= 发放用的银行卡户名；同一员工可对应多张卡/多行
- 员工当月用工成本 = 各行「当月用工成本小计」合计
- 员工当月实发 = 各行「按这行发放」合计
- 上缴社保 = 各行「上缴社保局部分」合计
"""
from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from python_calamine import CalamineWorkbook


def _sheet_to_period(name: str) -> str | None:
    m = re.match(r"^(\d{2})\.(\d{2})$", name.strip())
    if not m:
        return None
    yy, mm = int(m.group(1)), int(m.group(2))
    year = 2000 + yy
    if not (1 <= mm <= 12):
        return None
    return f"{year:04d}-{mm:02d}"


def _f(v: Any) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _norm(s: Any) -> str:
    return re.sub(r"\s+", "", str(s or ""))


def _find_header_row(rows: list[list[Any]]) -> tuple[int, dict[str, int]]:
    """严格匹配表头，避免「公司」列被补贴/个税误匹配。"""
    keys = {
        "stat_name": ["业绩统计人"],
        "card_name": ["卡号姓名"],
        "company": ["公司"],
        "month_cost": ["当月用工成本小计", "当月用工成本"],
        "social_bureau": ["上缴社保局部分", "公司代缴到社保局部分"],
        "absent_deduct": ["缺工减项"],
        "hourly_base": ["小时工基本费用4小时/日", "小时工基本费用"],
        "social_personal_sub": ["个人社保未代缴部分补贴", "个人社保公司未代缴部分的补贴"],
        "social_company_sub": ["公司发放社保补贴"],
        "housing_sub": ["公司发放公积金补贴"],
        "bonus": ["奖金"],
        "gross_pay": ["按这行发放自动求和", "卡号发放自动求和", "发放自动求和"],
        "tax": ["公司带扣个人个税扣除", "公司带扣个人个税"],
    }

    for i, row in enumerate(rows[:8]):
        cells = [_norm(c) for c in row]
        next_is_subheader = False
        if i + 1 < len(rows):
            next_cells = [_norm(c) for c in rows[i + 1]]
            nxt_join = "".join(next_cells)
            next_is_subheader = any(
                k in nxt_join for k in ("小时工", "缺工", "补贴", "个税", "卡号发放明细", "4小时", "基本费用")
            )
            # 仅当下一行是「副表头」时才合并单元格文案；数据行不要粘到表头上
            if next_is_subheader:
                merged = []
                width = max(len(cells), len(next_cells))
                for j in range(width):
                    a = cells[j] if j < len(cells) else ""
                    b = next_cells[j] if j < len(next_cells) else ""
                    merged.append(a + b if a and b and a != b else (a or b))
            else:
                merged = cells
        else:
            merged = cells

        idx: dict[str, int] = {}
        used: set[int] = set()
        for field, aliases in keys.items():
            for a in aliases:
                an = _norm(a)
                for j, c in enumerate(merged):
                    if j in used or not c:
                        continue
                    # 严格：相等，或表头包含关键短语且长度别太离谱
                    if c == an or (an in c and len(c) <= len(an) + 8) or (c in an and len(an) <= len(c) + 8):
                        # 「公司」必须整格匹配，防止误伤
                        if field == "company" and c not in {"公司", "所属公司"}:
                            continue
                        if field == "bonus" and c != "奖金" and not c.endswith("奖金"):
                            continue
                        idx[field] = j
                        used.add(j)
                        break
                if field in idx:
                    break

        if "stat_name" in idx and "card_name" in idx and ("month_cost" in idx or "gross_pay" in idx):
            start = i + 1
            if next_is_subheader:
                start = i + 2
            return start, idx
    raise ValueError("无法识别表头（需要含「业绩统计人」「卡号姓名」等列）")


def _skip_stat(name: str) -> bool:
    n = name.strip()
    if not n:
        return True
    if n in {"合计", "小计", "业绩统计人", "卡号姓名"}:
        return True
    if n.startswith("合计"):
        return True
    return False


def parse_rb_salary_book(path: str | Path) -> dict[str, list[dict[str, Any]]]:
    """按「业绩统计人」聚合多卡号行，返回每人一条。"""
    path = Path(path)
    wb = CalamineWorkbook.from_path(path)
    out: dict[str, list[dict[str, Any]]] = {}
    for sheet in wb.sheet_names:
        period = _sheet_to_period(sheet)
        if not period:
            continue
        rows = wb.get_sheet_by_name(sheet).to_python()
        if not rows:
            continue
        start, idx = _find_header_row(rows)

        def get(row: list[Any], key: str) -> Any:
            j = idx.get(key)
            if j is None or j >= len(row):
                return None
            return row[j]

        buckets: dict[str, dict[str, Any]] = {}
        for row in rows[start:]:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue
            company = str(get(row, "company") or "").strip()
            if company in {"合计"}:
                continue
            stat = str(get(row, "stat_name") or "").strip()
            card = str(get(row, "card_name") or "").strip()
            if _skip_stat(stat):
                # 无业绩统计人时，不拿卡号顶替成员工（避免把代发卡当成员工）
                continue
            if stat in {"离职", "改临湖"}:
                # 特殊标记行：保留但标记
                pass

            month_cost = _f(get(row, "month_cost"))
            payout = _f(get(row, "gross_pay"))
            social = _f(get(row, "social_bureau"))
            bonus = _f(get(row, "bonus"))
            hourly = _f(get(row, "hourly_base"))
            absent = _f(get(row, "absent_deduct"))
            tax = _f(get(row, "tax"))
            allowance = (
                _f(get(row, "social_personal_sub"))
                + _f(get(row, "social_company_sub"))
                + _f(get(row, "housing_sub"))
            )

            rec = buckets.get(stat)
            if rec is None:
                rec = {
                    "person_name": stat,  # 员工=业绩统计人
                    "stat_name": stat,
                    "dept": company,
                    "title": "",
                    "base_salary": 0.0,
                    "position_salary": 0.0,
                    "allowance": 0.0,
                    "social_company": 0.0,
                    "social_personal": 0.0,
                    "tax": 0.0,
                    "other": 0.0,
                    "gross_pay": 0.0,  # 多卡实发合计
                    "net_pay": 0.0,
                    "month_cost": 0.0,  # 用工成本合计
                    "bonus_paid": 0.0,
                    "hourly_base": 0.0,
                    "card_names": [],
                    "card_lines": [],
                    "aliases": [],
                    "companies": set(),
                }
                buckets[stat] = rec

            rec["month_cost"] += month_cost
            rec["gross_pay"] += payout
            rec["social_company"] += social
            rec["bonus_paid"] += bonus
            rec["allowance"] += allowance
            rec["tax"] += tax
            rec["other"] += -absent
            if hourly > 0:
                rec["hourly_base"] = max(float(rec["hourly_base"]), hourly)
            if company:
                rec["companies"].add(company)
                if not rec["dept"]:
                    rec["dept"] = company
            if card:
                if card not in rec["card_names"]:
                    rec["card_names"].append(card)
                rec["card_lines"].append(
                    {
                        "company": company,
                        "card_name": card,
                        "month_cost": month_cost,
                        "social_bureau": social,
                        "payout": payout,
                        "bonus": bonus,
                    }
                )

        people: list[dict[str, Any]] = []
        for stat, rec in buckets.items():
            cards = rec["card_names"]
            aliases = sorted({stat, *cards} - {""})
            # 底薪：优先小时工基本费用；否则用工成本-奖金（保底）
            hourly = float(rec["hourly_base"] or 0)
            base = hourly if hourly > 0 else max(float(rec["month_cost"]) - float(rec["bonus_paid"]), 0.0)
            companies = sorted(rec["companies"]) if isinstance(rec["companies"], set) else []
            people.append(
                {
                    "person_name": stat,
                    "stat_name": stat,
                    "dept": " / ".join(companies) if companies else rec.get("dept") or "",
                    "title": "",
                    "base_salary": base,
                    "position_salary": 0.0,
                    "allowance": float(rec["allowance"]),
                    "social_company": float(rec["social_company"]),
                    "social_personal": 0.0,
                    "tax": float(rec["tax"]),
                    "other": float(rec["other"]),
                    "gross_pay": float(rec["gross_pay"]),  # 实发到卡合计
                    "net_pay": float(rec["gross_pay"]) - float(rec["tax"]),
                    "month_cost": float(rec["month_cost"]),  # 用工成本合计
                    "bonus_paid": float(rec["bonus_paid"]),
                    "card_names": cards,
                    "card_lines": rec["card_lines"],
                    "card_count": len(cards),
                    "aliases": aliases,
                }
            )
        out[period] = people
    return out


def explain_person(book_row: dict[str, Any]) -> str:
    """人话解释：成本 / 社保 / 实发 / 卡号。"""
    cards = "、".join(book_row.get("card_names") or []) or "—"
    return (
        f"用工成本{book_row.get('month_cost', 0):.0f}，"
        f"上缴社保{book_row.get('social_company', 0):.0f}，"
        f"多卡实发合计{book_row.get('gross_pay', 0):.0f}"
        f"（卡号：{cards}）"
    )
