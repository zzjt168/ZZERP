"""AI 智管 · 经营参谋（Cursor 主维护）。

数据源（按优先级合用）：
1. ERP / 司令台规则简报（decision_engine）
2. 资料库「工作汇报」覆盖与缺席
3. 老板投喂：微信粘贴、经营表、口头说明 → `_系统/ai-advisor/inbox/`
4. Cursor 人工研判简报 → `_系统/ai-advisor/briefs/`

产出给老板与管理层：经营策略 / 人员 / 薪酬 三块初步判断。
不含明文密钥；财务数字对非授权账号由 access.redact_brief_for_viewer 脱敏。
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from .decision_engine import build_command_brief
from .wechat_report_parse import parse_group_reports

ADVISOR_REL = Path("_系统") / "ai-advisor"
INBOX_REL = ADVISOR_REL / "inbox"
BRIEFS_REL = ADVISOR_REL / "briefs"
LATEST_REL = ADVISOR_REL / "latest.json"


def _hub(cfg: dict[str, Any]) -> Path:
    return Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")


def advisor_dirs(cfg: dict[str, Any]) -> dict[str, Path]:
    hub = _hub(cfg)
    paths = {
        "root": hub / ADVISOR_REL,
        "inbox": hub / INBOX_REL,
        "briefs": hub / BRIEFS_REL,
        "latest": hub / LATEST_REL,
        "reports": Path(cfg.get("reports_dir") or (hub / "工作汇报")),
    }
    for k in ("root", "inbox", "briefs"):
        paths[k].mkdir(parents=True, exist_ok=True)
    readme = paths["inbox"] / "README.txt"
    if not readme.exists():
        readme.write_text(
            "老板投喂区（经营参谋）\n"
            "————————————\n"
            "把微信群工作汇报、经营表、口头说明粘贴成 .md / .txt 丢进来；\n"
            "或在网页「AI智管 → 经营参谋」里直接粘贴提交。\n"
            "Cursor 会读这里 + ERP + 工作汇报，写出 briefs/ 给管理层看。\n",
            encoding="utf-8",
        )
    return paths


def _scan_report_coverage(reports_dir: Path, *, days: int = 14) -> dict[str, Any]:
    """近 N 天谁交了汇报（按文件名「姓名工作汇报」粗判）。"""
    if not reports_dir.exists():
        return {"ok": False, "people": [], "file_count": 0, "days": days}
    cutoff = datetime.now() - timedelta(days=days)
    name_re = re.compile(
        r"^(?:运营部)?(?P<name>[\u4e00-\u9fff·A-Za-z]{2,8}).{0,12}?(?:工作汇报|汇报简报|日报)"
    )
    by_person: dict[str, dict[str, Any]] = {}
    file_count = 0
    for fp in reports_dir.iterdir():
        if not fp.is_file() or fp.name.startswith("."):
            continue
        try:
            mtime = datetime.fromtimestamp(fp.stat().st_mtime)
        except OSError:
            continue
        if mtime < cutoff:
            continue
        file_count += 1
        m = name_re.search(fp.stem)
        if not m:
            continue
        name = m.group("name")
        slot = by_person.setdefault(name, {"name": name, "files": 0, "last": ""})
        slot["files"] += 1
        stamp = mtime.strftime("%Y-%m-%d %H:%M")
        if stamp > str(slot["last"]):
            slot["last"] = stamp
    people = sorted(by_person.values(), key=lambda x: (-int(x["files"]), x["name"]))
    return {
        "ok": True,
        "days": days,
        "file_count": file_count,
        "people": people,
        "active_count": len(people),
    }


def _list_inbox(inbox: Path, *, limit: int = 12) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not inbox.exists():
        return rows
    files = sorted(
        [p for p in inbox.iterdir() if p.is_file() and not p.name.startswith(".") and p.name != "README.txt"],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for fp in files[:limit]:
        try:
            mtime = datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            preview = ""
            if fp.suffix.lower() in {".md", ".txt"}:
                preview = fp.read_text(encoding="utf-8", errors="ignore")[:180].replace("\n", " ")
            rows.append({"name": fp.name, "mtime": mtime, "preview": preview, "bytes": fp.stat().st_size})
        except Exception:  # noqa: BLE001
            continue
    return rows


def _latest_cursor_brief(briefs: Path) -> dict[str, Any] | None:
    if not briefs.exists():
        return None
    files = sorted(briefs.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        md_files = sorted(briefs.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not md_files:
            return None
        fp = md_files[0]
        return {
            "format": "markdown",
            "path": str(fp),
            "mtime": datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "title": fp.stem,
            "body": fp.read_text(encoding="utf-8", errors="ignore")[:6000],
        }
    fp = files[0]
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    data = dict(data)
    data.setdefault("format", "json")
    data["_path"] = str(fp)
    data["_mtime"] = datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return data


def _strategy_from_brief(brief: dict[str, Any], coverage: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    lights = brief.get("traffic_lights") or {}
    red = int(lights.get("red") or 0)
    yellow = int(lights.get("yellow") or 0)
    must = brief.get("must_decide_today") or []
    if red:
        out.append(
            {
                "level": "紧急",
                "title": f"先灭 {red} 个红灯",
                "detail": "；".join(
                    f"{d.get('title')}（{d.get('owner')}）" for d in must[:3] if d.get("severity") == "red"
                )
                or "打开司令台看「今日必决」。",
                "owner": "总经理 / 老板",
            }
        )
    if yellow and not red:
        out.append(
            {
                "level": "关注",
                "title": f"本周消化 {yellow} 个黄灯",
                "detail": "黄灯多为台账未喂满、毛利率偏低或汇报缺席，宜定责任人与截止日期。",
                "owner": "各部门主管",
            }
        )
    gp = float(brief.get("sales_gross_profit") or 0)
    wage = float(brief.get("wage_suggest_total") or 0)
    if gp > 0 and wage > 0:
        ratio = wage / gp
        tip = "维持节奏" if ratio <= 0.25 else ("压奖金/特批清单" if ratio <= 0.35 else "立即控编制与提成口径")
        out.append(
            {
                "level": "薪酬策略",
                "title": f"建议薪酬约占毛利 {ratio:.0%}",
                "detail": f"毛利约 {gp:,.0f}，建议发薪约 {wage:,.0f}。口径线 25%。动作：{tip}。发薪日 {brief.get('pay_date') or '—'}。",
                "owner": "财务部 · 总经理",
            }
        )
    active = int(coverage.get("active_count") or 0)
    files = int(coverage.get("file_count") or 0)
    out.append(
        {
            "level": "执行力",
            "title": f"近{coverage.get('days', 14)}天汇报覆盖 {active} 人 / {files} 份",
            "detail": "汇报是人效与作战的燃料。缺席名单进经营参谋「人员」栏；微信群文字请粘贴投喂。",
            "owner": "行政总监",
        }
    )
    top = brief.get("sales_top") or []
    if top:
        names = "、".join(str(t.get("name") or "") for t in top[:3])
        out.append(
            {
                "level": "增长",
                "title": "资源向毛利冠军线倾斜",
                "detail": f"近月毛利靠前：{names}。保障交期与库存，少把货压在低毛利单上。",
                "owner": "销售部 · 仓储 / 采购",
            }
        )
    return out


def _people_advice(brief: dict[str, Any], coverage: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for d in brief.get("decisions") or []:
        if d.get("module_id") != "org":
            continue
        out.append(
            {
                "level": str(d.get("severity") or "yellow"),
                "title": str(d.get("title") or ""),
                "detail": f"{d.get('reason') or ''} → {d.get('action') or ''}",
                "owner": str(d.get("owner") or ""),
            }
        )
    people = coverage.get("people") or []
    if people:
        strong = people[:5]
        out.append(
            {
                "level": "green",
                "title": "近期汇报活跃",
                "detail": "、".join(f"{p['name']}({p['files']}份)" for p in strong),
                "owner": "各部门主管",
            }
        )
        thin = [p for p in people if int(p.get("files") or 0) == 1]
        if thin:
            out.append(
                {
                    "level": "yellow",
                    "title": "仅交 1 份、需督办连续性",
                    "detail": "、".join(p["name"] for p in thin[:10]),
                    "owner": "行政总监",
                }
            )
    return out[:12]


def _payroll_advice(brief: dict[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for d in brief.get("decisions") or []:
        if d.get("module_id") not in {"payroll", "cash"}:
            continue
        out.append(
            {
                "level": str(d.get("severity") or "yellow"),
                "title": str(d.get("title") or ""),
                "detail": f"{d.get('reason') or ''} → {d.get('action') or ''}",
                "owner": str(d.get("owner") or ""),
            }
        )
    return out[:10]


def save_feed(
    cfg: dict[str, Any],
    *,
    text: str,
    title: str = "",
    kind: str = "wechat",
    by: str = "",
) -> dict[str, Any]:
    """老板/管理层投喂一段文字（微信群汇报、经营说明等）。"""
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "内容为空"}
    if len(text) > 500_000:
        return {"ok": False, "error": "内容过长"}
    dirs = advisor_dirs(cfg)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_title = re.sub(r"[^\w\u4e00-\u9fff\-]+", "_", (title or kind or "feed").strip())[:40] or "feed"
    name = f"{stamp}_{safe_title}.md"
    path = dirs["inbox"] / name
    header = (
        f"# 投喂 · {title or kind}\n"
        f"- 时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"- 来源：{kind}\n"
        f"- 提交人：{by or '—'}\n\n"
    )
    path.write_text(header + text + "\n", encoding="utf-8")
    parsed = []
    if kind in {"wechat", "report", "微信", "汇报"}:
        try:
            parsed = [
                {
                    "person_name": r.person_name,
                    "report_date": r.report_date,
                    "items": r.items[:20],
                }
                for r in parse_group_reports(text)
            ]
        except Exception:  # noqa: BLE001
            parsed = []
    return {
        "ok": True,
        "name": name,
        "path": str(path),
        "parsed_reports": parsed,
        "parsed_count": len(parsed),
    }


def build_advisor_pack(cfg: dict[str, Any], period: str | None = None) -> dict[str, Any]:
    dirs = advisor_dirs(cfg)
    brief = build_command_brief(cfg, period)
    coverage = _scan_report_coverage(dirs["reports"], days=14)
    inbox = _list_inbox(dirs["inbox"])
    cursor = _latest_cursor_brief(dirs["briefs"])
    pack = {
        "ok": True,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "steward": "Cursor",
        "steward_note": "AI智管由 Cursor 主维护；规则引擎先出判断，Cursor 结合投喂再写正式参谋简报。",
        "period": brief.get("period"),
        "traffic_lights": brief.get("traffic_lights"),
        "pay_date": brief.get("pay_date"),
        "wage_label": brief.get("wage_label"),
        "sales_gross_profit": brief.get("sales_gross_profit"),
        "wage_suggest_total": brief.get("wage_suggest_total"),
        "labor_cost_total": brief.get("labor_cost_total"),
        "must_decide_today": brief.get("must_decide_today") or [],
        "strategy": _strategy_from_brief(brief, coverage),
        "people": _people_advice(brief, coverage),
        "payroll": _payroll_advice(brief),
        "report_coverage": coverage,
        "inbox": inbox,
        "cursor_brief": cursor,
        "how_to_feed": [
            "网页：AI智管 → 经营参谋 → 粘贴微信汇报或经营说明 → 提交投喂",
            "文件：把表/说明丢进资料库 _系统/ai-advisor/inbox/",
            "对 Cursor 说：看了这批汇报/经营数据，更新经营参谋",
        ],
    }
    try:
        dirs["latest"].write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    return pack


def write_cursor_brief(
    cfg: dict[str, Any],
    *,
    title: str,
    strategy: list[str] | list[dict[str, Any]],
    people: list[str] | list[dict[str, Any]],
    payroll: list[str] | list[dict[str, Any]],
    summary: str = "",
    by: str = "Cursor",
) -> Path:
    """Cursor 会话写正式简报（JSON），网页经营参谋优先展示。"""
    dirs = advisor_dirs(cfg)
    stamp = date.today().isoformat()
    safe = re.sub(r"[^\w\u4e00-\u9fff]+", "_", title)[:30] or "brief"
    path = dirs["briefs"] / f"{stamp}_{safe}.json"
    payload = {
        "title": title,
        "summary": summary,
        "strategy": strategy,
        "people": people,
        "payroll": payroll,
        "by": by,
        "written_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
