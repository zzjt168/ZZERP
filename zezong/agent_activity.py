"""本机桌面 AI 客观产出探测 —— 日志 / 产物 / 定时任务 / 浏览器会话。

供 ai_daily_score 与 Cursor 总指挥调度使用；不替代 agent_worklog，但可自动发现漏记。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]

# 已知交付物（相对仓库根或绝对路径）；mtime 落在当日即计产出
ARTIFACT_CATALOG: dict[str, list[dict[str, str]]] = {
    "workbuddy": [
        {
            "rel": "docs/GJP_PARITY_GAP_AUDIT.md",
            "title": "管家婆1:1差距审计 P0-P3",
            "area": "审计",
        },
        {
            "rel": "docs/DEEP_COMPARE_REPORT.md",
            "title": "10页逐列深度对拍报告",
            "area": "审计",
        },
    ],
    "marvis": [
        {
            "abs": "~/Library/Application Support/com.tencent.mac.marvis/MarvisData/User/*/workspace/conv_*/temp/github_ai_trending.md",
            "title": "GitHub AI 热榜整理",
            "area": "情报",
        },
    ],
    "codex": [
        {
            "rel": "zezong/static/gjp_web.html",
            "title": "进销存UI第三轮（分页/合计/按钮）",
            "area": "进销存",
        },
        {
            "rel": "docs/GJP_PARITY_GAP_AUDIT.md",
            "title": "管家婆1:1差距审计回归",
            "area": "审计",
        },
    ],
    "chatgpt": [
        {
            "rel": "docs/CHATGPT_ONBOARDING.md",
            "title": "ChatGPT入职卡",
            "area": "文档",
        },
        {
            "rel": "ai-center/knowledge/INDEX.md",
            "title": "AI组织知识库",
            "area": "组织层",
        },
        {
            "rel": "ai-center/BOARD.md",
            "title": "AI Center看板",
            "area": "组织层",
        },
        {
            "rel": "docs/CHATGPT_BOSS_BRIEF_2026-07-27.md",
            "title": "停租老板一页纸",
            "area": "文档",
        },
    ],
}

# 应用日志目录：当日有 substantial 写入即算「在线干活」
LOG_DIRS: dict[str, list[str]] = {
    "workbuddy": [
        "~/Library/Logs/WorkBuddy",
        "~/Library/Logs/com.workbuddy.workbuddy",
    ],
    "marvis": [
        "~/Library/Logs/com.tencent.mac.marvis",
        "~/Library/Logs/Marvis",
    ],
}

MARVIS_USER = Path(
    "~/Library/Application Support/com.tencent.mac.marvis/MarvisData/User"
).expanduser()
MARVIS_MESSAGES = MARVIS_USER.glob("*/messages/*.md")
MARVIS_WORKSPACE = MARVIS_USER.glob("*/workspace")


def _day_match(ts: float, day: str) -> bool:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d") == day


def _glob_paths(pattern: str) -> list[Path]:
    p = Path(pattern).expanduser()
    if "*" in str(p):
        return [x for x in p.parent.glob(p.name) if x.is_file()]
    return [p] if p.is_file() else []


def _artifacts_today(agent_id: str, day: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for spec in ARTIFACT_CATALOG.get(agent_id, []):
        paths: list[Path] = []
        if spec.get("rel"):
            paths = [REPO_ROOT / spec["rel"]]
        elif spec.get("abs"):
            paths = _glob_paths(str(spec["abs"]))
        for path in paths:
            if not path.is_file():
                continue
            try:
                if not _day_match(path.stat().st_mtime, day):
                    continue
            except OSError:
                continue
            out.append(
                {
                    "path": str(path),
                    "title": spec.get("title") or path.name,
                    "area": spec.get("area") or "",
                }
            )
    return out


def _log_activity(agent_id: str, day: str, *, min_bytes: int = 4096) -> dict[str, Any]:
    touched = 0
    total_bytes = 0
    for rel in LOG_DIRS.get(agent_id, []):
        root = Path(rel).expanduser()
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if not _day_match(st.st_mtime, day):
                continue
            if st.st_size < min_bytes:
                continue
            touched += 1
            total_bytes += st.st_size
    return {"files": touched, "bytes": total_bytes, "active": touched > 0}


def _marvis_schedules_today(day: str) -> int:
    n = 0
    for p in MARVIS_MESSAGES:
        try:
            if _day_match(p.stat().st_mtime, day):
                n += 1
        except OSError:
            pass
    return n


def _marvis_erp_browser_today(day: str) -> int:
    """Marvis 工作区里当日动过的、含泽众/管家婆关键词的会话目录数。"""
    hits = 0
    keywords = ("泽众", "管家婆", "gjp", "graspishop", "吸收管家婆")
    for user_dir in MARVIS_USER.glob("*"):
        ws = user_dir / "workspace"
        if not ws.is_dir():
            continue
        for conv in ws.iterdir():
            if not conv.is_dir() or not conv.name.startswith("conv_"):
                continue
            try:
                latest = max(
                    (f.stat().st_mtime for f in conv.rglob("*") if f.is_file()),
                    default=0,
                )
            except OSError:
                continue
            if not _day_match(latest, day):
                continue
            text_blob = ""
            for pat in ("**/*.txt", "**/*.md", "**/*.json"):
                for f in list(conv.glob(pat))[:40]:
                    try:
                        if f.stat().st_size > 200_000:
                            continue
                        text_blob += f.read_text(encoding="utf-8", errors="ignore")[:8000]
                    except OSError:
                        pass
            if any(k in text_blob for k in keywords):
                hits += 1
    return hits


def probe(agent_id: str, day: str | None = None) -> dict[str, Any]:
    """返回某 AI 当日客观产出摘要。"""
    day = day or datetime.now().strftime("%Y-%m-%d")
    artifacts = _artifacts_today(agent_id, day)
    logs = _log_activity(agent_id, day)
    schedules = 0
    browser_sessions = 0
    if agent_id == "marvis":
        schedules = _marvis_schedules_today(day)
        browser_sessions = _marvis_erp_browser_today(day)

    bonus = 0
    notes: list[str] = []
    if artifacts:
        bonus += min(12, len(artifacts) * 6)
        notes.extend(a["title"] for a in artifacts)
    if logs["active"]:
        bonus += 4
        mb = logs["bytes"] // (1024 * 1024)
        notes.append(f"应用日志活跃({mb}MB)")
    if schedules:
        bonus += min(6, schedules * 3)
        notes.append(f"定时任务×{schedules}")
    if browser_sessions:
        bonus += min(8, browser_sessions * 4)
        notes.append(f"泽众/管家婆浏览器会话×{browser_sessions}")

    return {
        "day": day,
        "agent_id": agent_id,
        "artifacts": artifacts,
        "logs": logs,
        "schedules": schedules,
        "browser_sessions": browser_sessions,
        "contribution_bonus": min(18, bonus),
        "notes": notes,
    }


def suggested_worklog_rows(day: str | None = None) -> list[dict[str, str]]:
    """根据客观探测，生成建议补记的施工日志（供 Cursor 一次性写入）。"""
    day = day or datetime.now().strftime("%Y-%m-%d")
    mapping = {
        "workbuddy": "AI·WorkBuddy",
        "marvis": "AI·Marvis",
    }
    rows: list[dict[str, str]] = []
    for agent_id, agent_name in mapping.items():
        p = probe(agent_id, day)
        if not (p["artifacts"] or p["logs"]["active"] or p["schedules"] or p["browser_sessions"]):
            continue
        titles = [a["title"] for a in p["artifacts"]]
        if p["browser_sessions"]:
            titles.append("泽众进销存页面自动化/截图对拍")
        if p["schedules"]:
            titles.append("定时任务执行")
        detail = "；".join(titles) or "；".join(p["notes"])
        rows.append(
            {
                "agent": agent_name,
                "title": f"{day} 客观产出已探测",
                "detail": detail[:800],
                "area": p["artifacts"][0]["area"] if p["artifacts"] else "协助",
                "status": "done",
            }
        )
    return rows
