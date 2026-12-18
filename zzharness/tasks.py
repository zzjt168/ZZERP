"""ZZHarness 任务登记与状态机 — 所有 AI 统一使用。

任何 AI（Claude Code / OpenCode / Cursor / Codex / 本地 Qwen）都通过同一套
任务文件与状态机登记工作，状态流转留在磁盘，不依赖聊天记录。

状态（RULE-005 强制任务状态机）：
    待开发 开发中 待测试 测试通过 待合并 已合并 待部署 已部署
    线上验收中 验收通过 已完成
    阻塞 验收失败 等待审批 已回滚

门禁：
    - 只能沿允许的方向流转（可用 --force 覆盖，需记录原因）
    - 进入「验收通过」必须提供验收证据（--evidence）
    - 进入「已完成」必须从「验收通过」进入且已有验收证据
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import config

STATES = [
    "待开发", "开发中", "待测试", "测试通过", "待合并", "已合并",
    "待部署", "已部署", "线上验收中", "验收通过", "已完成",
    "阻塞", "验收失败", "等待审批", "已回滚",
]

TRANSITIONS: dict[str, list[str]] = {
    "待开发": ["开发中", "阻塞"],
    "开发中": ["待测试", "阻塞", "等待审批"],
    "待测试": ["测试通过", "验收失败", "开发中", "阻塞"],
    "测试通过": ["待合并", "待测试", "阻塞"],
    "待合并": ["已合并", "阻塞", "等待审批"],
    "已合并": ["待部署", "阻塞"],
    "待部署": ["已部署", "阻塞"],
    "已部署": ["线上验收中", "阻塞"],
    "线上验收中": ["验收通过", "验收失败", "阻塞"],
    "验收通过": ["已完成", "阻塞"],
    "已完成": [],
    "阻塞": ["开发中", "待测试", "待部署", "等待审批", "已回滚"],
    "验收失败": ["开发中", "阻塞", "已回滚"],
    "等待审批": ["开发中", "待测试", "已合并", "阻塞"],
    "已回滚": ["开发中", "阻塞"],
}

EVIDENCE_REQUIRED = {"验收通过", "已完成"}


class GateError(ValueError):
    pass


def task_path(task_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in task_id)
    return config.tasks_dir() / f"{safe}.json"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load_task(task_id: str) -> dict:
    p = task_path(task_id)
    if p.exists():
        return json.loads(p.read_text())
    return {
        "task_id": task_id,
        "state": "待开发",
        "owner": "",
        "priority": "P2",
        "goal": "",
        "done": [],
        "files": [],
        "commits": [],
        "tests": [],
        "todo": [],
        "next_step": "",
        "blockers": [],
        "evidence": "",
        "history": [],
        "created_at": _now(),
        "updated_at": _now(),
    }


def save_task(data: dict) -> Path:
    data["updated_at"] = _now()
    p = task_path(data["task_id"])
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return p


def list_tasks() -> list[dict]:
    out = []
    for p in sorted(config.tasks_dir().glob("*.json")):
        try:
            out.append(json.loads(p.read_text()))
        except Exception:  # noqa: BLE001
            continue
    return sorted(out, key=lambda d: d.get("updated_at", ""), reverse=True)


def next_state(state: str) -> str | None:
    nxt = TRANSITIONS.get(state) or []
    return nxt[0] if nxt else None


def set_state(task: dict, new_state: str, *, actor: str, evidence: str | None = None,
              reason: str = "", force: bool = False) -> dict:
    if new_state not in STATES:
        raise GateError(f"无效状态: {new_state}\n可用: {' / '.join(STATES)}")
    cur = task.get("state", "待开发")
    if new_state == cur:
        return task
    allowed = TRANSITIONS.get(cur, [])
    if new_state not in allowed and not force:
        raise GateError(
            f"不允许的状态流转: {cur} → {new_state}\n"
            f"允许: {' / '.join(allowed) if allowed else '（终态，需 --force）'}"
        )
    if new_state in EVIDENCE_REQUIRED:
        ev = (evidence or task.get("evidence") or "").strip()
        if not ev:
            raise GateError(f"进入「{new_state}」必须提供验收证据（--evidence）")
        if new_state == "已完成" and cur != "验收通过" and not force:
            raise GateError(
                f"进入「已完成」必须从「验收通过」进入（当前: {cur}）；如确需覆盖请用 --force"
            )
    if evidence:
        task["evidence"] = evidence
    task.setdefault("history", []).append({
        "at": _now(),
        "from": cur,
        "to": new_state,
        "actor": actor,
        "evidence": evidence or "",
        "reason": reason,
        "force": bool(force),
    })
    task["state"] = new_state
    return task


def record_save(task: dict, *, goal=None, done=None, files=None, commit=None,
                test=None, todo=None, next_step=None, blocker=None) -> dict:
    if goal:
        task["goal"] = goal
    now = time.strftime("%Y-%m-%d %H:%M")
    if done:
        task.setdefault("done", []).append({"at": now, "item": done})
    if files:
        task["files"] = sorted(set(task.get("files", [])) | set(files))
    if commit:
        task.setdefault("commits", []).append(commit)
    if test:
        task.setdefault("tests", []).append({"at": now, "result": test})
    if todo is not None:
        task["todo"] = todo
    if next_step:
        task["next_step"] = next_step
    if blocker is not None:
        task["blockers"] = blocker
    return task
