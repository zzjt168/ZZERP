"""总指挥决策引擎：把现有数据压成「难点 + 建议 + 红黄绿」。

不依赖 oMLX 也能出规则型决策；有 oMLX 时可再润色文案。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

from .modules_map import MODULES, module_by_id
from .payroll_calendar import pay_date_for_wage_period, period_label_zh
from .roles import APPOINTMENTS, is_excluded_person, role_allowance_detail
from .sales_contrib import load_period_json, sales_dir


@dataclass
class DecisionItem:
    module_id: str
    severity: str  # green | yellow | red
    title: str
    reason: str
    action: str
    owner: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def _latest_sales_period(hub: Path) -> str | None:
    root = hub / "销售贡献"
    if not root.exists():
        return None
    files = sorted(root.glob("????-??.json"), reverse=True)
    return files[0].stem if files else None


def _load_sales_rows(cfg: dict[str, Any], period: str) -> list[dict[str, Any]]:
    path = sales_dir(cfg) / f"{period}.json"
    if not path.exists():
        return []
    try:
        _, rows = load_period_json(path, cfg)
        return rows
    except Exception:  # noqa: BLE001
        return []


def _load_wage_rows(hub: Path, period: str | None) -> list[dict[str, Any]]:
    try:
        from .dashboard import latest_company_xlsx, load_dashboard_rows
    except Exception:  # noqa: BLE001 — 网页服务无 PyQt6 时跳过桌面仪表盘依赖
        return []
    path = latest_company_xlsx(hub, period)
    if not path:
        return []
    try:
        return load_dashboard_rows(path)
    except Exception:  # noqa: BLE001
        return []


def build_command_brief(cfg: dict[str, Any], period: str | None = None) -> dict[str, Any]:
    hub = _hub(cfg)
    sales_period = period or _latest_sales_period(hub) or date.today().strftime("%Y-%m")
    sales_rows = _load_sales_rows(cfg, sales_period)
    wage_rows = _load_wage_rows(hub, sales_period)
    decisions: list[DecisionItem] = []

    total_gp = sum(float(r.get("gross_profit") or 0) for r in sales_rows)
    if not sales_rows:
        decisions.append(
            DecisionItem(
                "sales",
                "red",
                "本月销售毛利未入库",
                f"资料库缺少 {sales_period} 销售贡献，定薪与作战图无法闭环。",
                "把销售分析截图/表交给系统吸收，或到「销售作战」确认月份。",
                "销售部 / 财务部",
            )
        )
    else:
        top = sorted(sales_rows, key=lambda r: float(r.get("gross_profit") or 0), reverse=True)
        low_margin = [r for r in sales_rows if float(r.get("margin_pct") or 0) < 20]
        if low_margin:
            names = "、".join(str(r.get("person_name") or r.get("pen_name")) for r in low_margin[:3])
            decisions.append(
                DecisionItem(
                    "sales",
                    "yellow",
                    "毛利率偏低人员需复盘",
                    f"{names} 等毛利率低于 20%，可能在用低价换量。",
                    "销售主管约谈：是否控价、是否换品、是否停低毛利单。",
                    "销售部主管",
                )
            )
        if top:
            t0 = top[0]
            decisions.append(
                DecisionItem(
                    "sales",
                    "green",
                    f"本月毛利冠军：{t0.get('person_name') or t0.get('pen_name')}",
                    f"毛利约 {float(t0.get('gross_profit') or 0):,.0f} 元，毛利率 {t0.get('margin_pct')}%。",
                    "资源倾斜：优先保障交期与库存，避免冠军线断货。",
                    "仓储部 / 采购部",
                )
            )

    # —— 三产品线（销售最难点）——
    try:
        from .product_lines import ALI_INTL, PRODUCT_LINES, ali_intl_headline

        for line in PRODUCT_LINES:
            sev = str(line.get("status") or "yellow")
            if sev == "green":
                decisions.append(
                    DecisionItem(
                        "sales",
                        "green",
                        f"{line['name']}：{line.get('status_label')}",
                        line.get("mode") or "",
                        "；".join((line.get("next_actions") or [])[:2]),
                        "、".join(line.get("owners") or []) or "销售部",
                    )
                )
            else:
                decisions.append(
                    DecisionItem(
                        "sales",
                        sev if sev in {"red", "yellow"} else "yellow",
                        f"{line['name']}需加强：{line.get('status_label')}",
                        (line.get("pain_points") or [""])[0],
                        "；".join((line.get("next_actions") or [])[:2]),
                        "、".join(line.get("owners") or []) or "销售部",
                    )
                )
        decisions.append(
            DecisionItem(
                "ops",
                "yellow",
                ali_intl_headline(),
                "绣花+包装共用；今年初交30万·2年期·已过约半年；加工强、出口获客弱。",
                ALI_INTL.get("verdict") or "改打法：周漏斗复盘，停无效铺货。",
                "、".join(ALI_INTL.get("owner_ops") or []) + " · 绣花/包装销售经理",
            )
        )
    except Exception:  # noqa: BLE001
        pass

    # —— zzjt.net 独立站 ——
    try:
        from .zzjt_sales_sync import load_cached_snapshot, sync_zzjt_sales

        snap = load_cached_snapshot(cfg)
        if not snap:
            snap = sync_zzjt_sales(cfg, force=True)
        health = (snap or {}).get("health") or {}
        if health.get("all_gates_ok"):
            m = (snap or {}).get("metrics") or {}
            stale = int(m.get("staleRfqs") or 0)
            pending = int(((snap or {}).get("pipeline") or {}).get("pendingConfirm") or 0)
            if pending > 0 or stale > 0:
                decisions.append(
                    DecisionItem(
                        "sales",
                        "yellow",
                        f"zzjt.net 待跟询盘 {pending}（超2天未跟 {stale}）",
                        f"近30天询盘 {m.get('rfqs30d', 0)} · 订单 {m.get('orders30d', 0)} · 转化 {m.get('conversionRate', 0)}%",
                        "打开销售作战 → 刷新网站询盘 → 后台跟进新/超期 RFQ。",
                        "销售部 · 端子/包装线",
                    )
                )
            else:
                decisions.append(
                    DecisionItem(
                        "sales",
                        "green",
                        "zzjt.net 网站底盘正常",
                        f"近30天询盘 {m.get('rfqs30d', '—')} · 订单 {m.get('orders30d', '—')}",
                        "继续盯：站→RFQ→24h报价→成单。",
                        "销售部",
                    )
                )
        else:
            decisions.append(
                DecisionItem(
                    "sales",
                    "red",
                    "zzjt.net 网站健康检查异常",
                    str(health.get("error") or health),
                    "先修网站五大闸门，再谈成交。",
                    "部署/运维",
                )
            )
    except Exception:  # noqa: BLE001
        pass

    over_cap: list[str] = []
    missing_report: list[str] = []
    high_role: list[str] = []
    cost_sum = 0.0
    suggest_sum = 0.0
    for r in wage_rows:
        name = str(r.get("person_name") or "").strip()
        if not name or is_excluded_person(name):
            continue
        suggest = float(r.get("suggested_total") or 0)
        cap = float(r.get("sales_pay_cap") or 0)
        cost_sum += float(r.get("hist_cost") or 0)
        suggest_sum += suggest
        if cap > 0 and suggest > cap + 1:
            over_cap.append(name)
        if str(r.get("reported") or "").strip() in {"否", "未汇报", "无"}:
            missing_report.append(name)
        ra = role_allowance_detail(name)
        if ra["role_allowance"] >= 5000:
            high_role.append(f"{name}({ra['roles_text']}/{ra['role_allowance']:.0f})")

    if over_cap:
        decisions.append(
            DecisionItem(
                "payroll",
                "red",
                "建议薪酬突破毛利 25% 封顶",
                f"涉及：{'、'.join(over_cap[:8])}{'…' if len(over_cap) > 8 else ''}",
                "财务按封顶重算；总经理决定是否特批或压奖金。",
                "财务部 · 总经理",
            )
        )
    elif wage_rows:
        decisions.append(
            DecisionItem(
                "payroll",
                "green",
                "薪酬建议整体未破 25% 线",
                f"建议合计约 {suggest_sum:,.0f} 元；用工成本约 {cost_sum:,.0f} 元。",
                "按发薪节奏审表，次月 7 号发放。",
                "财务部",
            )
        )
    else:
        decisions.append(
            DecisionItem(
                "payroll",
                "yellow",
                "尚无工资建议表",
                "人效产出目录下还没有本月「工资建议」表。",
                "先吸收薪资+汇报，再跑「全盘统筹 / 月度结算」。",
                "财务部",
            )
        )

    if total_gp > 0 and cost_sum > 0:
        ratio = cost_sum / total_gp
        sev = "red" if ratio > 0.45 else ("yellow" if ratio > 0.35 else "green")
        decisions.append(
            DecisionItem(
                "cash",
                sev,
                f"用工成本约占销售毛利 {ratio:.0%}",
                f"毛利 {total_gp:,.0f} / 用工成本 {cost_sum:,.0f}。警戒线建议 35%～45%。",
                "红则压奖金与编制；黄则控新招；绿则维持并发薪日现金预留。",
                "财务部 · 法人",
            )
        )

    # —— 现金流台账（财务填写）——
    try:
        from .cashflow import analyze_cashflow, load_cashflow

        try:
            pay_s_cf = pay_date_for_wage_period(sales_period).isoformat()
        except Exception:  # noqa: BLE001
            pay_s_cf = ""
        cf = load_cashflow(cfg)
        an = analyze_cashflow(cf, wage_suggest=suggest_sum, pay_date=pay_s_cf)
        if an["payroll_gap"] > 0:
            decisions.append(
                DecisionItem(
                    "cash",
                    "red",
                    f"发薪资金缺口约 {an['payroll_gap']:,.0f} 元",
                    f"账上现金 {an['liquid']:,.0f}，发薪所需 {an['payroll_need']:,.0f}（含社保）。",
                    "；".join(an.get("advice") or []) or "催应收或补预留。",
                    "财务部 · 法人",
                )
            )
        elif an["light"] == "yellow":
            decisions.append(
                DecisionItem(
                    "cash",
                    "yellow",
                    an["light_zh"],
                    f"近7日净流 {an['net_7d']:,.0f}；营运资金 {an['working_capital']:,.0f}。",
                    "；".join(an.get("advice") or []) or "发薪前再核余额。",
                    "财务部",
                )
            )
        else:
            decisions.append(
                DecisionItem(
                    "cash",
                    "green",
                    f"现金流：{an['light_zh']}",
                    f"账上 {an['liquid']:,.0f} · 近7日净流 {an['net_7d']:,.0f}",
                    "按周更新银行余额与应收应付。",
                    "财务部",
                )
            )
    except Exception:  # noqa: BLE001
        pass

    if missing_report:
        decisions.append(
            DecisionItem(
                "org",
                "yellow",
                "本月无人效汇报信号",
                f"{'、'.join(missing_report[:8])} 等未体现汇报。",
                "行政督办补汇报；连续缺席进观察名单。",
                "行政总监",
            )
        )
    if high_role:
        decisions.append(
            DecisionItem(
                "org",
                "yellow",
                "高额岗位津贴人员需产出对账",
                "、".join(high_role[:5]),
                "对照销售毛利与人效分，确认多岗是否该拆或保留。",
                "总部总经理",
            )
        )

    multi_role = [f"{n}({'、'.join(rs)})" for n, rs in APPOINTMENTS.items() if len(rs) >= 2]
    if multi_role:
        decisions.append(
            DecisionItem(
                "org",
                "green",
                f"在册多岗兼任 {len(multi_role)} 人",
                "、".join(multi_role[:6]),
                "司令台季度复查：兼任是否仍匹配业务。",
                "行政总监",
            )
        )

    folder_map = {"supply": "采购", "warehouse": "仓储", "production": "生产", "ops": "运营"}
    for mid, folder in folder_map.items():
        m = module_by_id(mid)
        if not m:
            continue
        feed = hub / "部门台账" / folder
        has = feed.exists() and any(p for p in feed.iterdir() if not p.name.startswith("."))
        if not has:
            decisions.append(
                DecisionItem(
                    mid,
                    "yellow",
                    f"{m['title']}台账尚未喂数",
                    f"难点：{m['pain_points'][0]}",
                    "把该部门周报/Excel 放进资料库「部门台账」对应文件夹，AI 即可出决策。",
                    m["owner"],
                )
            )

    order = {"red": 0, "yellow": 1, "green": 2}
    decisions.sort(key=lambda d: (order.get(d.severity, 9), d.module_id))

    red_n = sum(1 for d in decisions if d.severity == "red")
    yellow_n = sum(1 for d in decisions if d.severity == "yellow")
    green_n = sum(1 for d in decisions if d.severity == "green")

    try:
        pay_d = pay_date_for_wage_period(sales_period)
        pay_s = pay_d.isoformat()
        wage_lbl = period_label_zh(sales_period)
    except Exception:  # noqa: BLE001
        pay_s = ""
        wage_lbl = sales_period

    return {
        "generated_at": date.today().isoformat(),
        "period": sales_period,
        "wage_label": wage_lbl,
        "pay_date": pay_s,
        "sales_gross_profit": round(total_gp, 2),
        "wage_suggest_total": round(suggest_sum, 2),
        "labor_cost_total": round(cost_sum, 2),
        "traffic_lights": {"red": red_n, "yellow": yellow_n, "green": green_n},
        "must_decide_today": [d.to_dict() for d in decisions if d.severity == "red"][:5]
        or [d.to_dict() for d in decisions if d.severity == "yellow"][:3],
        "decisions": [d.to_dict() for d in decisions],
        "modules": MODULES,
        "sales_top": [
            {
                "name": r.get("person_name") or r.get("pen_name"),
                "gross_profit": round(float(r.get("gross_profit") or 0), 2),
                "margin_pct": r.get("margin_pct"),
            }
            for r in sorted(sales_rows, key=lambda x: float(x.get("gross_profit") or 0), reverse=True)[:8]
        ],
    }


def persist_brief(cfg: dict[str, Any], brief: dict[str, Any] | None = None) -> Path:
    hub = _hub(cfg)
    out_dir = hub / "_系统"
    out_dir.mkdir(parents=True, exist_ok=True)
    brief = brief or build_command_brief(cfg)
    path = out_dir / "command_brief.json"
    path.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    period = brief.get("period") or "latest"
    period_dir = hub / "人效产出" / str(period)
    period_dir.mkdir(parents=True, exist_ok=True)
    (period_dir / "司令台决策简报.json").write_text(
        json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return path
