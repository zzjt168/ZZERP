"""Customer Zero · ROI / Replace / Business Coverage

TASK-CHATGPT-0006 + Project Rule-001 / TASK-CUSTOMER-0001：
主 KPI = 管家婆替代率 + 业务覆盖率（不是代码覆盖率）。
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CZ = ROOT / "customer-zero"
REPLACE = CZ / "replace"
RUNTIME = ROOT / "ai-center" / "runtime"
HOUR_USD = 20.0  # 粗算时薪（可调）


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _day() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _parse_minutes(s: str) -> float:
    s = (s or "").strip().lower()
    m = re.match(r"^(\d+(?:\.\d+)?)\s*min", s)
    if m:
        return float(m.group(1))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*h", s)
    if m:
        return float(m.group(1)) * 60
    m = re.match(r"^(\d+(?:\.\d+)?)$", s)
    if m:
        return float(m.group(1))
    return 0.0


def load_roi_cards() -> list[dict[str, Any]]:
    d = CZ / "roi"
    if not d.is_dir():
        return []
    cards = []
    for p in sorted(d.glob("*.json")):
        if p.name.startswith("_"):
            continue
        j = _read_json(p, {})
        if isinstance(j, dict) and j.get("feature_id"):
            cards.append(j)
    return cards


def load_ai_usage_today() -> dict[str, Any]:
    p = CZ / "ai_usage" / f"{_day()}.json"
    return _read_json(p, {})


def build_metrics() -> dict[str, Any]:
    cards = load_roi_cards()
    usage = load_ai_usage_today()
    adoption = _read_json(CZ / "adoption" / "ADOPTION.json", {})

    minutes = 0.0
    usd = 0.0
    steps = 0
    who: set[str] = set()
    for c in cards:
        minutes += _parse_minutes(str(c.get("time_saved_per_day") or ""))
        usd += float(c.get("estimated_usd_per_day") or 0)
        steps += len(c.get("manual_steps_removed") or [])
        for w in c.get("who_uses_it") or []:
            who.add(str(w))

    usage_h = float((usage.get("totals") or {}).get("time_saved_hours_est") or 0)
    usage_usd = float((usage.get("totals") or {}).get("estimated_usd") or (usage_h * HOUR_USD))
    tasks = int((usage.get("totals") or {}).get("tasks_auto_completed") or 0)
    repeat = int((usage.get("totals") or {}).get("repeat_ops_removed_est") or steps)

    hours = round(minutes / 60.0 + usage_h, 2)
    total_usd = round(usd + usage_usd, 2)
    one_liner = (
        f"今天估节约 {hours} 小时 · 减少约 {repeat} 次重复操作 · "
        f"自动完成 {tasks} 项 · 约 ${total_usd}"
    )

    metrics = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-customer-zero-metrics-v1",
        "customer": "ten_zezong",
        "label": "Customer Zero · 泽众",
        "positioning": "Measurable AI Native ERP",
        "dashboard": {
            "time_saved_hours_today_est": hours,
            "repeat_ops_removed_est": repeat,
            "tasks_auto_completed": tasks,
            "estimated_usd_today": total_usd,
            "boss_one_liner": one_liner,
        },
        "roi_cards": cards,
        "roi_card_count": len(cards),
        "adoption": adoption,
        "ai_usage_today": usage,
        "who_uses_union": sorted(who),
        "priorities": [
            "1. Customer Zero（70%）· Replace 管家婆",
            "2. ROI + Business Coverage",
            "3. Productization（泳道 B · 够用即止）",
            "4. Platform（泳道 C · A/B 无阻塞才做）",
        ],
        "energy_split": {"customer_zero": 70, "platform_and_product": 30},
        "rule": "PROJECT_RULE_001",
        "cpo_question": "今天覆盖了多少真实业务？管家婆替代率动了多少？",
        "replace": build_replace_snapshot(write=False),
    }
    _write_json(CZ / "metrics.json", metrics)
    _write_json(RUNTIME / "customer_zero.json", metrics)
    _write_dashboard_md(metrics)
    return metrics


def _bar(pct: float, width: int = 10) -> str:
    filled = max(0, min(width, int(round(pct / 100.0 * width))))
    return "█" * filled + "░" * (width - filled)


def compute_overall_pct(checklist: dict[str, Any]) -> float:
    modules = checklist.get("modules") or []
    weights = checklist.get("weights") or {}
    num = 0.0
    den = 0.0
    for m in modules:
        mid = str(m.get("id") or "")
        w = float(weights.get(mid, 1.0))
        num += float(m.get("pct") or 0) * w
        den += w
    return round(num / den, 1) if den else 0.0


def build_replace_snapshot(*, write: bool = True) -> dict[str, Any]:
    """管家婆替代率 + Business Coverage（老板主 KPI）。"""
    checklist = _read_json(REPLACE / "CHECKLIST.json", {})
    coverage = _read_json(REPLACE / "BUSINESS_COVERAGE.json", {})
    overall = compute_overall_pct(checklist) if checklist else 0.0
    history = list(checklist.get("history") or [])
    last = history[-1] if history else {}
    prev_pct = None
    if len(history) >= 2:
        prev_pct = float(history[-2].get("overall_pct") or 0)
    elif last.get("delta") is not None and last.get("overall_pct") is not None:
        prev_pct = float(last["overall_pct"]) - float(last["delta"])
    delta = round(overall - prev_pct, 1) if prev_pct is not None else float(last.get("delta") or 0.0)

    modules_out = []
    for m in checklist.get("modules") or []:
        pct = float(m.get("pct") or 0)
        modules_out.append(
            {
                **m,
                "bar": _bar(pct),
                "display": f"{m.get('label')} {_bar(pct)} {pct:.0f}%",
            }
        )

    cov_items = []
    for it in coverage.get("items") or []:
        pct = float(it.get("pct") or 0)
        cov_items.append({**it, "bar": _bar(pct), "display": f"{it.get('label')} {_bar(pct)} {pct:.0f}%"})

    boss = f"管家婆替代率：{overall}%  今天：{'+' if (delta or 0) >= 0 else ''}{delta if delta is not None else '—'}%"
    snap = {
        "ok": True,
        "updated_at": _now(),
        "schema": "zzerp-replace-snapshot-v1",
        "task": checklist.get("task") or "TASK-CUSTOMER-0001",
        "goal": checklist.get("goal") or "Replace 管家婆 100%",
        "q3_goal": checklist.get("q3_goal"),
        "rule": "PROJECT_RULE_001",
        "principle": "我们不是在开发一款 ERP，而是在逐步替换一家公司的经营方式。",
        "energy_split": {"lane_a_customer_zero": 70, "lane_b_c_product_platform": 30},
        "replace_rate": {
            "overall_pct": overall,
            "delta_today": delta if delta is not None else 0.0,
            "boss_one_liner": boss,
            "replace_ready_gate": checklist.get("replace_ready_gate"),
            "honest": "replace_ready 闸门仍见 docs/REPLACE_READY_GATE.md；替代率≠已可停租。",
        },
        "modules": modules_out,
        "business_coverage": cov_items,
        "replication_path": ["泽众", "泽连", "港源", "香港", "对外销售"],
        "primary_kpis": ["管家婆替代率", "Business Coverage", "距离卸载管家婆"],
        "secondary_kpis": ["Smoke", "Code Coverage", "Review 形式"],
    }
    if write:
        _write_json(RUNTIME / "replace.json", snap)
        _write_replace_dashboard(snap)
        # 同步 overall 到 checklist 最新 history（不改历史基线）
        if isinstance(checklist, dict) and checklist.get("modules"):
            hist = list(checklist.get("history") or [])
            today = _day()
            if hist and hist[-1].get("date") == today:
                hist[-1]["overall_pct"] = overall
                if delta is not None:
                    hist[-1]["delta"] = delta
            else:
                prev_pct = hist[-1]["overall_pct"] if hist else overall
                hist.append(
                    {
                        "date": today,
                        "overall_pct": overall,
                        "delta": round(overall - float(prev_pct), 1),
                        "note": "auto from build_replace_snapshot",
                    }
                )
            checklist["history"] = hist
            checklist["updated_at"] = today
            _write_json(REPLACE / "CHECKLIST.json", checklist)
    return snap


def _write_replace_dashboard(snap: dict[str, Any]) -> None:
    rr = snap.get("replace_rate") or {}
    lines = [
        f"# Replace 管家婆 · {_day()}",
        "",
        f"> {rr.get('boss_one_liner')}",
        "",
        f"**原则**：{snap.get('principle')}",
        "",
        f"Q3：{snap.get('q3_goal')}",
        "",
        "## Replace Checklist",
        "",
        "```",
    ]
    for m in snap.get("modules") or []:
        lines.append(m.get("display") or "")
    lines += [
        "```",
        "",
        "## Business Coverage",
        "",
        "| 业务 | 进度 | 状态 |",
        "|------|------|------|",
    ]
    for it in snap.get("business_coverage") or []:
        lines.append(
            f"| {it.get('label')} | {it.get('bar')} {it.get('pct')}% | {it.get('state')} |"
        )
    lines += [
        "",
        f"_自动生成 {_now()} · `python scripts/ai_center.py replace`_",
        "",
    ]
    REPLACE.mkdir(parents=True, exist_ok=True)
    (REPLACE / "DASHBOARD.md").write_text("\n".join(lines), encoding="utf-8")


def swimlane_guard(files: list[str], text: str = "") -> list[dict[str, str]]:
    """Rule-001：纯平台改动且无泳道 A 对照 → 警告（不硬挡合法修复）。"""
    warns: list[dict[str, str]] = []
    if not files:
        return warns
    platform_hits = [
        f
        for f in files
        if f.startswith("ai-center/brain/")
        or f.startswith("ai-center/runtime/")
        or f.startswith("plugins/")
        or "ai_native" in f
        or f.endswith("PLUGIN_SDK.md")
    ]
    lane_a_hits = [
        f
        for f in files
        if f.startswith("customer-zero/")
        or f.startswith("group-business/")
        or "gjp_" in f
        or f.endswith("gjp_web.html")
        or f.endswith("gjp_web.css")
        or "absorb" in f
        or f.startswith("docs/REPLACE")
        or f.startswith("docs/GJP_")
        or f.startswith("docs/CUTOVER")
    ]
    if platform_hits and not lane_a_hits:
        blob = (text or "") + " ".join(files)
        if "TASK-CUSTOMER" not in blob and "lane:A" not in blob and "泳道 A" not in blob:
            warns.append(
                {
                    "id": "AG-LANE-01",
                    "name": "Rule-001：70% Customer Zero",
                    "msg": "本次偏平台（泳道 C）。确认 A/B 无阻塞，或任务挂 TASK-CUSTOMER-* / 注明 lane:A。见 docs/PROJECT_RULE_001.md",
                }
            )
    return warns


def _write_dashboard_md(metrics: dict[str, Any]) -> None:
    d = metrics.get("dashboard") or {}
    lines = [
        f"# AI ROI Dashboard · {_day()}",
        "",
        f"> {d.get('boss_one_liner')}",
        "",
        "| 指标 | 值 |",
        "|------|-----|",
        f"| 节约小时（估） | **{d.get('time_saved_hours_today_est')}** |",
        f"| 减少重复操作（估） | **{d.get('repeat_ops_removed_est')}** |",
        f"| 自动完成任务 | **{d.get('tasks_auto_completed')}** |",
        f"| 预计节约 $ | **{d.get('estimated_usd_today')}** |",
        "",
        "## 模块 ROI 卡",
        "",
        "| 模块 | 每天节约 | 谁用 | 客户价值 |",
        "|------|----------|------|----------|",
    ]
    for c in metrics.get("roi_cards") or []:
        lines.append(
            f"| {c.get('title') or c.get('feature_id')} | {c.get('time_saved_per_day')} | "
            f"{', '.join(c.get('who_uses_it') or [])} | {c.get('customer_value') or ''} |"
        )
    lines += [
        "",
        f"_自动生成 {_now()} · `python scripts/ai_center.py roi`_",
        "",
    ]
    (CZ / "roi" / "DASHBOARD.md").write_text("\n".join(lines), encoding="utf-8")


def require_roi_for_files(files: list[str]) -> list[dict[str, str]]:
    """触及核心可售/高频模块或登记新收费能力时，必须有 ROI 卡。"""
    fails: list[dict[str, str]] = []
    need: dict[str, str] = {}
    for f in files:
        if "gjp_kpi" in f:
            need["overview"] = "customer-zero/roi/overview.json"
            need["sales_analysis"] = "customer-zero/roi/sales_analysis.json"
        if "gjp_bill" in f or "absorb" in f or "gjp_one_click" in f:
            need["gjp_sync"] = "customer-zero/roi/gjp_sync.json"
        if f.endswith("gjp_web.html") or f.endswith("gjp_web.css"):
            need["ui_parity"] = "customer-zero/roi/ui_parity.json"
        if "ai_native" in f or "semantic" in f:
            need["semantic_review"] = "customer-zero/roi/semantic_review.json"
        if f.startswith("customer-zero/") or f.startswith("product/roi/"):
            continue

    # 登记表里的「可计量核心」缺卡则失败（仅当改了 registry）
    if any(f.endswith("FEATURE_REGISTRY.json") for f in files):
        must = {
            "overview": "overview",
            "sales_analysis": "sales_analysis",
            "gjp_sync": "gjp_sync",
            "ui_parity": "ui_parity",
            "semantic_review": "semantic_review",
            "migration.gjp": "gjp_sync",
        }
        for fid, roi_id in must.items():
            path = f"customer-zero/roi/{roi_id}.json"
            if not (ROOT / path).is_file():
                need[fid] = path

    for fid, path in need.items():
        if not (ROOT / path).is_file():
            fails.append(
                {
                    "id": "AG-ROI-01",
                    "name": "CPO：无 ROI 不通过",
                    "msg": f"改动触及 `{fid}`，请同时提交/更新 {path}（代码+ROI 双提交）",
                }
            )
    return fails


def roi_card_template(feature_id: str, title: str = "") -> dict[str, Any]:
    return {
        "feature_id": feature_id,
        "title": title or feature_id,
        "business_value": "",
        "time_saved_per_day": "",
        "manual_steps_removed": [],
        "who_uses_it": [],
        "customer_value": "",
        "estimated_usd_per_day": 0,
        "measurement": "manual_estimate_v1",
        "updated_at": _day(),
    }

