#!/usr/bin/env python3
"""Cursor 总指挥 · 本机 AI 调度与漏记补登。

用法：
  PYTHONPATH=. python scripts/ai_dispatch.py              # 写今日任务包 + 补施工日志
  PYTHONPATH=. python scripts/ai_dispatch.py --backfill    # 仅补今日客观产出到施工日志
  PYTHONPATH=. python scripts/ai_dispatch.py --score       # 补登后重算强度日报
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from zezong.agent_activity import suggested_worklog_rows  # noqa: E402
from zezong.agent_worklog import append_worklog, list_worklog  # noqa: E402
from zezong.config import load_config  # noqa: E402

MAILBOX = Path("/Users/admin/.qclaw/workspace/mailbox")
BOARD = MAILBOX / "BOARD.md"

TASKS: list[dict[str, str]] = [
    {
        "slug": "workbuddy",
        "name": "AI·WorkBuddy",
        "title": "管家婆1:1回归审计",
        "body": """# 沃克 · 管家婆 1:1 回归审计

**From**: cursor · **To**: workbuddy · **{day}**

## 你的强项
- 10 份 `*_deep.md` 逐列对拍
- 产出 `docs/GJP_PARITY_GAP_AUDIT.md` / `DEEP_COMPARE_REPORT.md`

## 今日任务
1. Cursor/Codex 落码后，抽 3 个 P0 页（资产负债/现金流/销售明细）截图对拍
2. 差异写入 `docs/GJP_PARITY_GAP_AUDIT.md` 底部「回归」小节
3. 完工后 `append_worklog` 身份 **AI·WorkBuddy**

SSOT：`docs/GJP_1TO1_BATTLE_PLAN.md`
""",
    },
    {
        "slug": "marvis",
        "name": "AI·Marvis",
        "title": "泽众页面自动化协助",
        "body": """# Marvis · 泽众进销存浏览器协助

**From**: cursor · **To**: marvis · **{day}**

## 你的强项
- 桌面浏览器自动化、定时任务、截图取证

## 今日任务
1. 打开泽众 `http://127.0.0.1:8765` 或管家婆 CDP，协助报表页截图
2. 现金流/销售分析/超期应收 — 与沃克审计清单交叉验证
3. 完工后记施工日志身份 **AI·Marvis**

手册：`docs/泽众ERP技术手册系统逆向重构.md` §3.5 概况 KPI
""",
    },
    {
        "slug": "openclaw",
        "name": "AI·OpenClaw",
        "title": "crawl4ai 挖页续攻",
        "body": """# OpenClaw · W4 报表深挖续攻

**From**: cursor · **To**: openclaw · **{day}**

继续 `GJP_1TO1_BATTLE_PLAN.md` W4：剩余报表路由 `*_deep.md` 入库 `_系统/gjp-learning/crawl4ai/`。
""",
    },
    {
        "slug": "qclaw",
        "name": "AI·QClaw",
        "title": "VPS/网关续连",
        "body": """# QClaw · 生产同步与网关

**From**: cursor · **To**: qclaw · **{day}**

1. 本机网关 `:51044` 拉起（日报探测端口未开）
2. 泽众资料库与 VPS 同步口径核对
""",
    },
]


def _write_mailbox(day: str) -> list[Path]:
    written: list[Path] = []
    for t in TASKS:
        slug = t["slug"]
        inbox = MAILBOX / "inbox" / slug
        inbox.mkdir(parents=True, exist_ok=True)
        path = inbox / f"{day}_from-cursor_dispatch.md"
        path.write_text(t["body"].format(day=day), encoding="utf-8")
        written.append(path)
    return written


def _backfill_worklog(cfg: dict, day: str) -> int:
    existing = {
        (str(r.get("agent")), str(r.get("title")))
        for r in list_worklog(cfg, limit=300)
        if str(r.get("at", "")).startswith(day)
    }
    n = 0
    for row in suggested_worklog_rows(day):
        key = (row["agent"], row["title"])
        if key in existing:
            continue
        append_worklog(
            agent=row["agent"],
            title=row["title"],
            detail=row["detail"],
            area=row.get("area") or "协助",
            status=row.get("status") or "done",
            cfg=cfg,
        )
        n += 1
    return n


def _patch_board(day: str) -> None:
    header = f"""## {day} IT 部调度 · Cursor 总指挥

| AI | 今日主责 | 收件箱 |
|----|----------|--------|
| AI·Cursor | 总指挥 / 落码 / 验收 | — |
| AI·WorkBuddy（沃克） | 管家婆 1:1 审计回归 | `inbox/workbuddy/` |
| AI·Marvis | 浏览器自动化 / 截图对拍 | `inbox/marvis/` |
| AI·OpenClaw | crawl4ai 挖页 W4 | `inbox/openclaw/` |
| AI·QClaw | VPS / 网关 | `inbox/qclaw/` |
| AI·Codex | Bug/探针/集成 | `inbox/codex/` |
| AI·Hermes | 编排（按需） | `inbox/hermes/` |

客观产出探测：`python -m zezong.agent_activity` · 强度日报每晚 21:00

---

"""
    if BOARD.is_file():
        text = BOARD.read_text(encoding="utf-8")
        marker = f"## {day} IT 部调度"
        if marker in text:
            return
        BOARD.write_text(header + text, encoding="utf-8")
    else:
        BOARD.parent.mkdir(parents=True, exist_ok=True)
        BOARD.write_text(header, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", action="store_true", help="仅补施工日志")
    ap.add_argument("--score", action="store_true", help="补登后重算日报")
    ap.add_argument("--no-mailbox", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    day = date.today().isoformat()

    if not args.backfill and not args.no_mailbox:
        paths = _write_mailbox(day)
        _patch_board(day)
        print(f"mailbox: {len(paths)} tasks → inbox/*/{day}_from-cursor_dispatch.md")
        print(f"board: {BOARD}")

    n = _backfill_worklog(cfg, day)
    print(f"worklog backfill: {n} rows")

    if args.score or n > 0:
        from zezong.ai_daily_score import run

        run(write_worklog=True)
        print("score: refreshed")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
