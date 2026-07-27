"""AI 服务账号施工日志 —— 谁修了什么，一目了然。

存 erp_settings.agent_worklog（JSON 列表，新在前，最多 500 条）。
不进 Git；仅本机资料库。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .erp_store import ErpStore

SETTING_KEY = "agent_worklog"
MAX_ROWS = 500

# 与 seed_ai_agent_operators 对齐
AI_AGENT_NAMES: frozenset[str] = frozenset(
    {
        "AI·Cursor",
        "AI·OpenClaw",
        "AI·Hermes",
        "AI·QClaw",
        "AI·Kodee",
        "AI·Codex",
        "AI·ChatGPT",
        "AI·Marvis",
        "AI·WorkBuddy",
        "AI·Claude",
        "AI·oMLX",
    }
)


def _store(cfg: dict[str, Any] | None = None) -> ErpStore:
    return ErpStore(cfg)


def list_worklog(cfg: dict[str, Any] | None = None, *, limit: int = 80) -> list[dict[str, Any]]:
    rows = _store(cfg).get_setting(SETTING_KEY, None) or []
    if not isinstance(rows, list):
        return []
    out = [r for r in rows if isinstance(r, dict)]
    return out[: max(1, min(int(limit or 80), MAX_ROWS))]


def append_worklog(
    *,
    agent: str,
    title: str,
    detail: str = "",
    area: str = "",
    status: str = "done",
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """写一条施工记录。agent 建议用 AI·Cursor 等真名。"""
    name = (agent or "").strip() or "AI·未知"
    row = {
        "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "agent": name,
        "title": (title or "").strip()[:120] or "未命名",
        "detail": (detail or "").strip()[:800],
        "area": (area or "").strip()[:40],
        "status": (status or "done").strip()[:20] or "done",
    }
    erp = _store(cfg)
    rows = erp.get_setting(SETTING_KEY, None) or []
    if not isinstance(rows, list):
        rows = []
    rows = [row] + [r for r in rows if isinstance(r, dict)]
    rows = rows[:MAX_ROWS]
    erp.set_setting(SETTING_KEY, rows)
    return row


def is_ai_operator_name(name: str) -> bool:
    n = (name or "").strip()
    return n in AI_AGENT_NAMES or n.startswith("AI·")
