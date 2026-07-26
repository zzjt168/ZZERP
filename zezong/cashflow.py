"""财务部 · 现金流 / 六公司资金台账。

资料库：部门台账/财务/现金流指标.json

财务维护各公司：现金、承兑、应收、应付。
委外审计 / 总经理可查看；发薪缺口等汇总仍走 analyze_cashflow。
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

# 老板口径六家公司（短名 = 台账主键）
COMPANIES: tuple[dict[str, str], ...] = (
    {"id": "润邦", "name": "润邦", "full": "海南润邦"},
    {"id": "泽众", "name": "泽众", "full": "泽众"},
    {"id": "泽连", "name": "泽连", "full": "襄阳泽连"},
    {"id": "港源绣花", "name": "港源绣花", "full": "港源绣花"},
    {"id": "东莞泽众", "name": "东莞泽众", "full": "东莞泽众"},
    {"id": "爱习", "name": "爱习", "full": "苏州爱习"},
)

COMPANY_IDS: tuple[str, ...] = tuple(c["id"] for c in COMPANIES)

# 单公司字段
COMPANY_FIELDS: tuple[str, ...] = (
    "cash",  # 现金/银行活期
    "acceptance",  # 承兑汇票
    "receivables",  # 应收账款
    "payables",  # 应付账款
)

DEFAULT_METRICS: dict[str, Any] = {
    "as_of": "",
    "cash_on_hand": 0.0,
    "bank_balance": 0.0,
    "receivables": 0.0,
    "payables": 0.0,
    "acceptance_total": 0.0,
    "expected_inflow_7d": 0.0,
    "expected_outflow_7d": 0.0,
    "payroll_reserve": 0.0,
    "social_due": 0.0,
    "notes": "",
    "updated_by": "",
    "updated_at": "",
    "companies": [],  # list[dict]
}


def finance_dir(cfg: dict[str, Any] | None = None) -> Path:
    hub = Path(
        (cfg or {}).get("data_hub")
        or "/Users/admin/ai-hq/泽众人效管理系统"
    )
    d = hub / "部门台账" / "财务"
    d.mkdir(parents=True, exist_ok=True)
    readme = d / "放这里.txt"
    readme.write_text(
        "财务部资金台账（仅财务 / 总办 / 委外审计可见）\n"
        "- 现金流指标.json：App「资金风控」维护\n"
        "  六家公司：润邦、泽众、泽连、港源绣花、东莞泽众、爱习\n"
        "  每家列：现金、承兑、应收账款、应付账款\n"
        "- 银行流水、管家婆导出可放本目录，后续自动吸收\n"
        "注意：勿把本目录文件发到销售/运营群。\n",
        encoding="utf-8",
    )
    return d


def cashflow_path(cfg: dict[str, Any] | None = None) -> Path:
    return finance_dir(cfg) / "现金流指标.json"


def empty_company_row(cid: str) -> dict[str, Any]:
    meta = next((c for c in COMPANIES if c["id"] == cid), {"id": cid, "name": cid, "full": cid})
    return {
        "id": cid,
        "name": meta.get("name") or cid,
        "full": meta.get("full") or cid,
        "cash": 0.0,
        "acceptance": 0.0,
        "receivables": 0.0,
        "payables": 0.0,
    }


def normalize_companies(raw: Any) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {}
    if isinstance(raw, list):
        for row in raw:
            if not isinstance(row, dict):
                continue
            cid = str(row.get("id") or row.get("name") or "").strip()
            if not cid:
                continue
            base = empty_company_row(cid)
            for k in COMPANY_FIELDS:
                try:
                    base[k] = float(row.get(k) or 0)
                except (TypeError, ValueError):
                    base[k] = 0.0
            if row.get("full"):
                base["full"] = str(row["full"])
            if row.get("name"):
                base["name"] = str(row["name"])
            by_id[cid] = base
    # 保证六家齐全、顺序固定
    out: list[dict[str, Any]] = []
    for cid in COMPANY_IDS:
        out.append(by_id.get(cid) or empty_company_row(cid))
    # 额外公司（若有）附后
    for cid, row in by_id.items():
        if cid not in COMPANY_IDS:
            out.append(row)
    return out


def sum_companies(companies: list[dict[str, Any]]) -> dict[str, float]:
    totals = {k: 0.0 for k in COMPANY_FIELDS}
    for row in companies:
        for k in COMPANY_FIELDS:
            try:
                totals[k] += float(row.get(k) or 0)
            except (TypeError, ValueError):
                pass
    return totals


def apply_company_totals(data: dict[str, Any]) -> dict[str, Any]:
    """六家明细汇总 → 集团合计字段（供发薪缺口分析）。"""
    companies = normalize_companies(data.get("companies"))
    data["companies"] = companies
    tot = sum_companies(companies)
    # 现金合计写入 bank_balance；备用金字段保留人工覆盖，默认同现金
    data["bank_balance"] = round(tot["cash"], 2)
    data["acceptance_total"] = round(tot["acceptance"], 2)
    data["receivables"] = round(tot["receivables"], 2)
    data["payables"] = round(tot["payables"], 2)
    # 若未单独填备用金，用 0；liquid = bank + cash_on_hand
    # 承兑不计入「账上现金」发薪可用（承兑变现有周期），但展示在营运资金旁
    return data


def load_cashflow(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = cashflow_path(cfg)
    data = dict(DEFAULT_METRICS)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data.update(raw)
        except Exception:  # noqa: BLE001
            pass
    if not data.get("as_of"):
        data["as_of"] = date.today().isoformat()
    # 旧数据无 companies：用合计摊到「泽众」占位，提醒财务分拆
    if not data.get("companies"):
        seed = [empty_company_row(cid) for cid in COMPANY_IDS]
        # 把历史银行余额放泽众，便于财务再拆
        try:
            seed[1]["cash"] = float(data.get("bank_balance") or 0)
            seed[1]["receivables"] = float(data.get("receivables") or 0)
            seed[1]["payables"] = float(data.get("payables") or 0)
        except (TypeError, ValueError):
            pass
        data["companies"] = seed
        if not (data.get("notes") or "").strip():
            data["notes"] = "请财务按六家公司分列现金/承兑/应收/应付后保存。"
    data = apply_company_totals(data)
    return data


def save_cashflow(data: dict[str, Any], cfg: dict[str, Any] | None = None, *, user: str = "") -> Path:
    path = cashflow_path(cfg)
    out = dict(DEFAULT_METRICS)
    out.update(data)
    out = apply_company_totals(out)
    out["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if user:
        out["updated_by"] = user
    if not out.get("as_of"):
        out["as_of"] = date.today().isoformat()
    for k in DEFAULT_METRICS:
        if k in {"as_of", "notes", "updated_by", "updated_at", "companies"}:
            continue
        try:
            out[k] = float(out.get(k) or 0)
        except (TypeError, ValueError):
            out[k] = 0.0
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def can_edit_cashflow(person_name: str | None) -> bool:
    """财务岗位可改；总/副总/法人可改；委外审计默认只读（要改可临时开）。"""
    if not person_name:
        return False
    from .access import FINANCE_ROLES, EXEC_ROLES, roles_of

    roles = set(roles_of(person_name))
    if roles & FINANCE_ROLES:
        return True
    if roles & EXEC_ROLES:
        return True
    return False


def analyze_cashflow(
    metrics: dict[str, Any],
    *,
    wage_suggest: float = 0.0,
    pay_date: str = "",
) -> dict[str, Any]:
    """算出发薪缺口、7日净流、健康灯。现金不含承兑（承兑另列）。"""
    m = apply_company_totals(dict(metrics))
    bank = float(m.get("bank_balance") or 0)
    cash = float(m.get("cash_on_hand") or 0)
    acceptance = float(m.get("acceptance_total") or 0)
    liquid = bank + cash  # 可直接用于发薪的现金类
    reserve = float(m.get("payroll_reserve") or 0)
    social = float(m.get("social_due") or 0)
    inflow = float(m.get("expected_inflow_7d") or 0)
    outflow = float(m.get("expected_outflow_7d") or 0)
    ar = float(m.get("receivables") or 0)
    ap = float(m.get("payables") or 0)

    available_for_payroll = liquid + reserve
    payroll_need = max(0.0, float(wage_suggest or 0) + social)
    payroll_gap = round(payroll_need - available_for_payroll, 2)
    net_7d = round(inflow - outflow, 2)
    # 营运资金：现金+承兑+应收-应付
    working_capital = round(liquid + acceptance + ar - ap, 2)

    if payroll_gap > 0:
        light = "red"
        light_zh = "红·发薪资金不足"
    elif payroll_gap > -payroll_need * 0.1 and payroll_need > 0:
        light = "yellow"
        light_zh = "黄·发薪余量偏紧"
    elif net_7d < 0 and abs(net_7d) > max(liquid, 1) * 0.3:
        light = "yellow"
        light_zh = "黄·近7日净流出偏大"
    else:
        light = "green"
        light_zh = "绿·现金尚可"

    advice: list[str] = []
    if payroll_gap > 0:
        advice.append(f"距发薪日建议补齐约 {payroll_gap:,.0f} 元（催应收、贴现承兑或延非刚性支出）。")
        if acceptance > 0:
            advice.append(f"账上承兑合计 {acceptance:,.0f} 元，可视情况贴现补现金。")
    elif wage_suggest > 0:
        advice.append(f"发薪预留覆盖建议发薪 {wage_suggest:,.0f} + 社保 {social:,.0f}。")
    if ar > liquid * 2 and ar > 0:
        advice.append(f"集团应收 {ar:,.0f} 偏高，按公司拆开催账龄长的客户。")
    if ap > liquid and ap > 0:
        advice.append(f"集团应付 {ap:,.0f} 高于现金，注意供应商付款节奏。")
    if not advice:
        advice.append("财务每周更新六家公司现金/承兑/应收/应付；发薪前 3 天再核一次。")

    return {
        "liquid": round(liquid, 2),
        "acceptance_total": round(acceptance, 2),
        "payroll_need": round(payroll_need, 2),
        "payroll_gap": payroll_gap,
        "net_7d": net_7d,
        "working_capital": working_capital,
        "light": light,
        "light_zh": light_zh,
        "pay_date": pay_date,
        "advice": advice,
        "as_of": m.get("as_of") or "",
        "companies": m.get("companies") or [],
        "receivables": ar,
        "payables": ap,
    }
