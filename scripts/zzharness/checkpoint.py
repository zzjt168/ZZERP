#!/usr/bin/env python3
"""ZZHarness 任务检查点 — 上下文超限时工作不丢失。

用法：
  # 保存/更新检查点
  python3 scripts/zzharness/checkpoint.py save TASK-001 \
      --goal "修复 oMLX 守护" \
      --done "已修正 memory_guard=balanced" \
      --files scripts/zzharness/health_check.py \
      --commit abc1234 \
      --test "health_check.py 输出 ok" \
      --todo "建立看板" \
      --next "部署 watchdog"

  # 列出所有检查点
  python3 scripts/zzharness/checkpoint.py list

  # 读取单个检查点（新会话恢复用）
  python3 scripts/zzharness/checkpoint.py show TASK-001

  # 更新状态
  python3 scripts/zzharness/checkpoint.py status TASK-001 测试中

状态机（RULE-005）：
  待开发 开发中 待测试 测试通过 待合并 已合并 待部署 已部署
  线上验收中 验收通过 已完成 阻塞 验收失败 等待审批 已回滚
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CKPT_DIR = ROOT / "data" / "zzharness" / "checkpoints"

STATES = [
    "待开发", "开发中", "待测试", "测试通过", "待合并", "已合并",
    "待部署", "已部署", "线上验收中", "验收通过", "已完成",
    "阻塞", "验收失败", "等待审批", "已回滚",
]


def path_for(task_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in task_id)
    return CKPT_DIR / f"{safe}.json"


def load(task_id: str) -> dict:
    p = path_for(task_id)
    if p.exists():
        return json.loads(p.read_text())
    return {
        "task_id": task_id,
        "state": "待开发",
        "goal": "",
        "done": [],
        "files": [],
        "commits": [],
        "tests": [],
        "todo": [],
        "next_step": "",
        "blockers": [],
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def save(task_id: str, data: dict) -> Path:
    CKPT_DIR.mkdir(parents=True, exist_ok=True)
    data["task_id"] = task_id
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    p = path_for(task_id)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return p


def cmd_save(a) -> int:
    d = load(a.task_id)
    if a.goal:
        d["goal"] = a.goal
    if a.done:
        d["done"].append({"at": time.strftime("%Y-%m-%d %H:%M"), "item": a.done})
    if a.file:
        d["files"] = sorted(set(d["files"]) | set(a.file))
    if a.commit:
        d["commits"].append(a.commit)
    if a.test:
        d["tests"].append({"at": time.strftime("%Y-%m-%d %H:%M"), "result": a.test})
    if a.todo:
        d["todo"] = a.todo
    if a.next:
        d["next_step"] = a.next
    if a.blocker:
        d["blockers"] = a.blocker
    if a.state:
        if a.state not in STATES:
            print(f"无效状态: {a.state}\n可用: {' / '.join(STATES)}", file=sys.stderr)
            return 2
        d["state"] = a.state
    p = save(a.task_id, d)
    print(f"✅ 检查点已保存: {p}")
    print(f"   状态={d['state']}  目标={d['goal'] or '(未设置)'}")
    print(f"   下一步={d['next_step'] or '(未设置)'}")
    return 0


def cmd_list(a) -> int:
    if not CKPT_DIR.exists():
        print("（无检查点）")
        return 0
    rows = []
    for p in sorted(CKPT_DIR.glob("*.json")):
        d = json.loads(p.read_text())
        rows.append((d.get("updated_at", ""), d["task_id"], d.get("state"), d.get("goal", "")))
    for upd, tid, st, goal in sorted(rows, reverse=True):
        print(f"{st:<6} {tid:<24} {upd}  {goal[:40]}")
    return 0


def cmd_show(a) -> int:
    p = path_for(a.task_id)
    if not p.exists():
        print(f"检查点不存在: {p}", file=sys.stderr)
        return 1
    print(p.read_text())
    return 0


def cmd_status(a) -> int:
    if a.state not in STATES:
        print(f"无效状态: {a.state}\n可用: {' / '.join(STATES)}", file=sys.stderr)
        return 2
    d = load(a.task_id)
    d["state"] = a.state
    p = save(a.task_id, d)
    print(f"✅ {a.task_id} → {a.state}  ({p})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="ZZHarness 任务检查点")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("save", help="保存/更新检查点")
    s.add_argument("task_id")
    s.add_argument("--goal")
    s.add_argument("--done", action="append")
    s.add_argument("--file", "--files", dest="file", action="append")
    s.add_argument("--commit", action="append")
    s.add_argument("--test", action="append")
    s.add_argument("--todo", action="append")
    s.add_argument("--next", dest="next")
    s.add_argument("--blocker", action="append")
    s.add_argument("--state")
    s.set_defaults(func=cmd_save)

    l = sub.add_parser("list", help="列出检查点")
    l.set_defaults(func=cmd_list)

    sh = sub.add_parser("show", help="显示检查点")
    sh.add_argument("task_id")
    sh.set_defaults(func=cmd_show)

    st = sub.add_parser("status", help="更新任务状态")
    st.add_argument("task_id")
    st.add_argument("state")
    st.set_defaults(func=cmd_status)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
