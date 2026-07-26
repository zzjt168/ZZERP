"""手机端三大模块摘要：人效薪酬 / 销售作战 / 资金风控。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def _money(v: Any) -> str:
    try:
        n = float(v or 0)
    except (TypeError, ValueError):
        return "—"
    if abs(n) >= 10000:
        return f"{n / 10000:.2f} 万"
    return f"{n:,.0f}"


_LIGHT_ZH = {"green": "绿", "yellow": "黄", "red": "红"}


def payroll_summary(cfg: dict[str, Any]) -> dict[str, Any]:
    """优先读 mobile-sync.json；没有则用司令台简报兜底。"""
    hub = _hub(cfg)
    sync = hub / "人效产出" / "mobile-sync.json"
    if sync.exists():
        try:
            snap = json.loads(sync.read_text(encoding="utf-8"))
            kpi = snap.get("kpi") or {}
            people = snap.get("people") or []
            risky = [
                p
                for p in people
                if str(p.get("risk") or "") not in {"", "normal", "正常", "None"}
                or str(p.get("grade") or "") in {"D", "E", "观察"}
            ]
            risky.sort(key=lambda x: float(x.get("score") or 0))
            top_risk = [
                {
                    "name": p.get("name"),
                    "score": p.get("score"),
                    "risk": p.get("risk") or p.get("grade"),
                }
                for p in risky[:5]
            ]
            unreported = [p.get("name") for p in people if not p.get("reported")][:8]
            return {
                "ok": True,
                "source": "mobile-sync",
                "period": snap.get("wagePeriodLabel") or snap.get("period") or "—",
                "pay_date": snap.get("payDate") or "—",
                "updated_at": snap.get("updatedAt") or "",
                "kpis": [
                    {"label": "在册人数", "value": str(kpi.get("people") or 0)},
                    {"label": "已汇报", "value": str(kpi.get("reported") or 0)},
                    {"label": "未汇报", "value": str(kpi.get("unreported") or 0)},
                    {"label": "建议发薪", "value": _money(kpi.get("suggestedPayroll"))},
                    {"label": "绩效合计", "value": _money(kpi.get("perfTotal"))},
                    {"label": "用工成本", "value": _money(kpi.get("laborCostTotal"))},
                ],
                "notes": list(snap.get("notes") or [])[:4],
                "unreported_names": unreported,
                "risk_top": top_risk,
                "hint": "明细改数请在电脑端「人效薪酬」；手机看摘要与催交。",
            }
        except Exception:  # noqa: BLE001
            pass
    try:
        from .decision_engine import build_command_brief

        brief = build_command_brief(cfg, None)
        lights = brief.get("traffic_lights") or {"red": 0, "yellow": 0, "green": 0}
        return {
            "ok": True,
            "source": "brief",
            "period": brief.get("period") or "—",
            "pay_date": brief.get("pay_date") or "—",
            "updated_at": "",
            "kpis": [
                {"label": "销售毛利", "value": _money(brief.get("sales_gross_profit"))},
                {"label": "建议发薪", "value": _money(brief.get("wage_suggest_total"))},
                {"label": "用工成本", "value": _money(brief.get("labor_cost_total"))},
                {
                    "label": "红/黄/绿",
                    "value": f"{lights.get('red', 0)}/{lights.get('yellow', 0)}/{lights.get('green', 0)}",
                },
            ],
            "notes": ["尚未导出手机看板，请在电脑端导出或跑一次全盘统筹。"],
            "unreported_names": [],
            "risk_top": [],
            "hint": "有完整表后手机可看未汇报名单与风险人。",
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"暂无人效数据：{e}"}


def sales_summary(cfg: dict[str, Any]) -> dict[str, Any]:
    from .product_lines import PRODUCT_LINES, ali_intl_headline, build_sales_line_brief
    from .sales_contrib import load_period_json, sales_dir
    from .zzjt_sales_sync import load_cached_snapshot

    brief = build_sales_line_brief()
    lines_out = []
    for line in PRODUCT_LINES:
        st = str(line.get("status") or "yellow")
        lines_out.append(
            {
                "id": line.get("id"),
                "name": line.get("name") or line.get("short") or "",
                "light": st,
                "light_zh": f"{_LIGHT_ZH.get(st, '')} · {line.get('status_label') or ''}",
                "owner": "、".join(line.get("owners") or []),
                "action": "；".join((line.get("next_actions") or [])[:2]),
                "focus": (line.get("mode") or "")[:80],
            }
        )

    top: list[dict[str, Any]] = []
    period = ""
    try:
        sdir = sales_dir(cfg)
        files = sorted(sdir.glob("20*.json"), reverse=True)
        if files:
            period, rows = load_period_json(files[0], cfg)
            ranked = sorted(rows, key=lambda r: float(r.get("gross_profit") or 0), reverse=True)
            for r in ranked[:5]:
                top.append(
                    {
                        "name": r.get("person_name") or "",
                        "gp": _money(r.get("gross_profit")),
                    }
                )
    except Exception:  # noqa: BLE001
        pass

    zzjt: dict[str, Any] = {}
    try:
        snap = load_cached_snapshot(cfg) or {}
        m = snap.get("metrics") or {}
        zzjt = {
            "rfqs": m.get("rfqs_30d") or m.get("rfq_count") or m.get("rfqs") or "—",
            "orders": m.get("orders_30d") or m.get("order_count") or m.get("orders") or "—",
            "gmv": _money(m.get("gmv_30d") or m.get("gmv") or 0) if (m.get("gmv_30d") or m.get("gmv")) else "—",
            "conversion": m.get("conversion_pct") or m.get("conversion") or "—",
            "as_of": snap.get("fetched_at") or snap.get("updated_at") or "",
        }
    except Exception:  # noqa: BLE001
        zzjt = {}

    focus = brief.get("commander_focus") or []
    thesis = brief.get("thesis") or ""
    if focus:
        thesis = thesis + "\n本周焦点：" + "；".join(focus)

    reconcile: dict[str, Any] = {}
    try:
        from .sales_daily_reconcile import load_latest

        rec = load_latest(cfg) or {}
        if rec:
            erp = rec.get("erp") or {}
            rep = rec.get("supervisor_report") or {}
            var = rec.get("variance") or {}
            reconcile = {
                "date": rec.get("date") or "",
                "line": rec.get("product_line") or "",
                "erp_revenue": _money(erp.get("revenue")),
                "report_revenue": _money(rep.get("revenue")),
                "gap": _money(var.get("revenue_gap")),
                "gap_pct": var.get("revenue_gap_pct"),
                "reporter": rep.get("reporter") or "",
                "ssot": "管家婆",
                "summary": (
                    f"{rec.get('date')} {rec.get('product_line')}："
                    f"管家婆 {_money(erp.get('revenue'))}，"
                    f"{rep.get('reporter') or '主管'}报 {_money(rep.get('revenue'))}，"
                    f"差 {_money(var.get('revenue_gap'))}"
                    + (f"（少报约 {var.get('revenue_gap_pct')}%）" if var.get("revenue_gap_pct") is not None else "")
                ),
            }
    except Exception:  # noqa: BLE001
        reconcile = {}

    return {
        "ok": True,
        "thesis": thesis,
        "ali": ali_intl_headline(),
        "lines": lines_out,
        "sales_period": period,
        "top_gp": top,
        "zzjt": zzjt,
        "reconcile": reconcile,
        "hint": "手机看态势；询盘同步与明细在电脑端「销售作战」。营收以管家婆为准。",
    }


def cash_summary(cfg: dict[str, Any]) -> dict[str, Any]:
    from .cashflow import analyze_cashflow, load_cashflow
    from .decision_engine import build_command_brief

    metrics = load_cashflow(cfg)
    wage = 0.0
    pay_date = ""
    try:
        brief = build_command_brief(cfg, None)
        wage = float(brief.get("wage_suggest_total") or 0)
        pay_date = str(brief.get("pay_date") or "")
    except Exception:  # noqa: BLE001
        pass
    a = analyze_cashflow(metrics, wage_suggest=wage, pay_date=pay_date)
    companies = []
    for co in a.get("companies") or metrics.get("companies") or []:
        companies.append(
            {
                "id": co.get("id"),
                "full": co.get("full") or co.get("name"),
                "cash": _money(co.get("cash")),
                "acceptance": _money(co.get("acceptance")),
                "receivables": _money(co.get("receivables")),
                "payables": _money(co.get("payables")),
            }
        )
    return {
        "ok": True,
        "light": a.get("light"),
        "light_zh": a.get("light_zh"),
        "as_of": a.get("as_of") or metrics.get("as_of") or "",
        "pay_date": a.get("pay_date") or pay_date or "—",
        "kpis": [
            {"label": "健康灯", "value": a.get("light_zh") or "—"},
            {"label": "现金合计", "value": _money(a.get("liquid"))},
            {"label": "承兑合计", "value": _money(a.get("acceptance_total"))},
            {"label": "应收合计", "value": _money(a.get("receivables"))},
            {"label": "应付合计", "value": _money(a.get("payables"))},
            {"label": "发薪缺口", "value": _money(a.get("payroll_gap"))},
        ],
        "companies": companies,
        "advice": list(a.get("advice") or [])[:4],
        "hint": "财务在电脑端「资金风控」维护六公司数字；手机只读。承兑不计入发薪现金。",
    }
