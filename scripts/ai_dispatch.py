#!/usr/bin/env python3
"""Cursor 总指挥 · 本机 AI 调度与漏记补登。

用法：
  PYTHONPATH=. python scripts/ai_dispatch.py                    # 写今日任务包 + 补施工日志
  PYTHONPATH=. python scripts/ai_dispatch.py --backfill           # 仅补今日客观产出到施工日志
  PYTHONPATH=. python scripts/ai_dispatch.py --score              # 补登后重算强度日报
  PYTHONPATH=. python scripts/ai_dispatch.py --broadcast-accounts # 全员：ZZERP 必用各自账号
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
from zezong.ai_daily_score import ROSTER  # noqa: E402
from zezong.config import load_config  # noqa: E402

MAILBOX = Path("/Users/admin/.qclaw/workspace/mailbox")
BOARD = MAILBOX / "BOARD.md"
ZZERP = "/Users/admin/AI_Workspace/zezong-zhiguan"
ZZERP_URL = "http://127.0.0.1:8765"

ACCOUNT_POLICY_BODY = """# 铁律：进 ZZERP 必须用你自己的账号

**From**: cursor · **To**: {slug} · **{day}**

你是 **{name}**，登录账号 **`{account}`**。

## 老板定 · 2026-07-27

1. **改泽众进销存**（`:8765` / `zezong-zhiguan`）—— 一律用你的 **`{name}`** 身份登录、开单、写日志。
2. **禁止** 借用 Cursor / Codex / 老板真人账号；否则强度日报算不清谁干的。
3. 登录 {url} → 下拉 **「我是谁」** 选 **{name}** → **自动进入**（不用点按钮）。
4. 单据 `created_by` / 施工日志 `agent` 必须填 **`{name}`**。
5. 完工必记一条施工日志（见下）。

## 你的账号

| 账号 | 姓名（单据/日志） |
|------|-------------------|
| `{account}` | `{name}` |

密码：资料库 `_系统/zezong_ai_agents.local.txt`（勿外传、勿进 Git）。试用期通常可不填密码。

## 记账

```bash
cd {zzerp} && source .venv/bin/activate
PYTHONPATH=. python -c "from zezong.agent_worklog import append_worklog; from zezong.config import load_config; append_worklog(agent='{name}', title='你做的事', detail='一句话', area='协助', cfg=load_config())"
```

或网页：**操作员** → **AI 施工日志** · API `POST /api/erp/agent_worklog`

## 强度日报

每晚 21:00 自动评比；贡献分看 **你的** 日志 + 客观产出（文档/浏览器会话）。混用别人账号 = 贡献归别人。

听 Cursor 分派；勿擅自宣称可正式停租。
"""

TASKS: list[dict[str, str]] = [
    {
        "slug": "workbuddy",
        "name": "AI·WorkBuddy",
        "title": "管家婆1:1回归审计",
        "body": """# 沃克 · 管家婆 1:1 回归审计

**From**: cursor · **To**: workbuddy · **{day}**

**登录**：`http://127.0.0.1:8765` 选 **AI·WorkBuddy**（`agent-workbuddy`），勿用别人账号。

## 你的强项
- 10 份 `*_deep.md` 逐列对拍
- 产出 `docs/GJP_PARITY_GAP_AUDIT.md` / `DEEP_COMPARE_REPORT.md`

## 今日任务
1. Cursor 落码后，抽 3 个 P0 页（资产负债/现金流/销售明细）截图对拍
2. 差异写入 `docs/GJP_PARITY_GAP_AUDIT.md` 底部「回归」小节
3. 完工后施工日志身份 **AI·WorkBuddy**

SSOT：`docs/GJP_1TO1_BATTLE_PLAN.md`
""",
    },
    {
        "slug": "marvis",
        "name": "AI·Marvis",
        "title": "泽众页面自动化协助",
        "body": """# Marvis · 泽众进销存浏览器协助

**From**: cursor · **To**: marvis · **{day}**

**登录**：选 **AI·Marvis**（`agent-marvis`），浏览器自动化也记在你名下。

## 今日任务
1. 打开泽众 `http://127.0.0.1:8765` 或管家婆 CDP，协助报表页截图
2. 现金流/销售分析/超期应收 — 与沃克审计清单交叉验证
3. 完工后记施工日志 **AI·Marvis**
""",
    },
    {
        "slug": "codex",
        "name": "AI·Codex",
        "title": "集成/Bug 续攻",
        "body": """# Codex · 集成与探针

**From**: cursor · **To**: codex · **{day}**

**登录**：`AI·Codex`（`agent-codex`）。桌面端 ChatGPT 403 需在 App 内重登；CLI 已 0.145。

## 今日任务
1. 用 **自己的账号** 登录 `:8765` 做冒烟/对拍
2. P0 报表回归；勿再用张正博/老板账号顶替
3. 完工日志 **AI·Codex**
""",
    },
    {
        "slug": "openclaw",
        "name": "AI·OpenClaw",
        "title": "crawl4ai 挖页续攻",
        "body": """# OpenClaw · W4 报表深挖续攻

**From**: cursor · **To**: openclaw · **{day}**

脚本/吸收任务记 **AI·OpenClaw**。继续 `GJP_1TO1_BATTLE_PLAN.md` W4。
""",
    },
    {
        "slug": "qclaw",
        "name": "AI·QClaw",
        "title": "VPS/网关续连",
        "body": """# QClaw · 生产同步与网关

**From**: cursor · **To**: qclaw · **{day}**

部署变更日志记 **AI·QClaw**。本机网关 `:51044` 拉起（日报探测端口未开）。
""",
    },
    {
        "slug": "hermes",
        "name": "AI·Hermes",
        "title": "编排（按需）",
        "body": """# Hermes · 编排协助

**From**: cursor · **To**: hermes · **{day}**

若动 ZZERP，登录 **AI·Hermes**（`agent-hermes`）。听 Cursor 分派。
""",
    },
    {
        "slug": "chatgpt",
        "name": "AI·ChatGPT",
        "title": "停租一页纸",
        "body": """# ChatGPT · 停租一页纸

**From**: cursor · **To**: chatgpt · **{day}**

**登录**：`AI·ChatGPT`（`agent-chatgpt`）· ChatGPT Classic Work 打开仓库。

读 `docs/CHATGPT_ONBOARDING.md`，产出 `docs/CHATGPT_BOSS_BRIEF_{day}.md`（能不能停租 + 还差 3 件 + 明天三人做什么）。

编码归 **AI·Codex**；你做文档与验收口径。
""",
    },
    {
        "slug": "claude",
        "name": "AI·Claude",
        "title": "本地协助",
        "body": """# Claude · 本地协助

**From**: cursor · **To**: claude · **{day}**

进 ZZERP 用 **AI·Claude**（`agent-claude`），贡献才能进日报。
""",
    },
    {
        "slug": "kodee",
        "name": "AI·Kodee",
        "title": "巡检自修复",
        "body": """# Kodee · 巡检

**From**: cursor · **To**: kodee · **{day}**

修复记录记 **AI·Kodee**（`agent-kodee`）。
""",
    },
    {
        "slug": "cursor",
        "name": "AI·Cursor",
        "title": "总指挥 · 也用自己账号",
        "body": """# Cursor 总指挥 · 自用账号

**From**: cursor · **To**: cursor · **{day}**

总指挥也不例外：**网页验收 / 开单 / 写日志** 用 **AI·Cursor**（`agent-cursor`），别用 Codex 或老板账号顶替，否则日报失真。

今日：UI 无感切换、登录改自动进入、全员账号铁律广播。
""",
    },
]


def _agent_slug(row: dict) -> str:
    mb = str(row.get("mailbox") or "").strip()
    if mb:
        return mb
    return str(row.get("id") or "")


def _broadcast_accounts(day: str) -> list[Path]:
    written: list[Path] = []
    for row in ROSTER:
        slug = _agent_slug(row)
        if not slug:
            continue
        inbox = MAILBOX / "inbox" / slug
        inbox.mkdir(parents=True, exist_ok=True)
        path = inbox / f"{day}_from-cursor_zzerp-own-account.md"
        path.write_text(
            ACCOUNT_POLICY_BODY.format(
                slug=slug,
                day=day,
                name=row["name"],
                account=row["account"],
                url=ZZERP_URL,
                zzerp=ZZERP,
            ),
            encoding="utf-8",
        )
        written.append(path)
    return written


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


def _patch_board(day: str, *, accounts: bool = False) -> None:
    policy = (
        "**铁律**：进 ZZERP 必用各自 `agent-*` / `AI·*` 账号，禁止混用，便于定成果。"
        if accounts
        else ""
    )
    header = f"""## {day} IT 部调度 · Cursor 总指挥

{policy}

| AI | 账号 | 今日主责 | 收件箱 |
|----|------|----------|--------|
| AI·Cursor | `agent-cursor` | 总指挥 / 落码 / 验收 | `inbox/cursor/` |
| AI·WorkBuddy | `agent-workbuddy` | 管家婆 1:1 审计回归 | `inbox/workbuddy/` |
| AI·Marvis | `agent-marvis` | 浏览器自动化 / 截图 | `inbox/marvis/` |
| AI·Codex | `agent-codex` | Bug/探针/集成 | `inbox/codex/` |
| AI·OpenClaw | `agent-openclaw` | crawl4ai W4 | `inbox/openclaw/` |
| AI·QClaw | `agent-qclaw` | VPS / 网关 | `inbox/qclaw/` |
| AI·Hermes | `agent-hermes` | 编排（按需） | `inbox/hermes/` |
| AI·ChatGPT | `agent-chatgpt` | 文档/战略 | `inbox/chatgpt/` |
| AI·Claude | `agent-claude` | 本地协助 | `inbox/claude/` |
| AI·Kodee | `agent-kodee` | 巡检 | `inbox/kodee/` |

登录：`{ZZERP_URL}` · 选好「我是谁」自动进入 · 强度日报 21:00

---

"""
    if BOARD.is_file():
        text = BOARD.read_text(encoding="utf-8")
        marker = f"## {day} IT 部调度"
        if marker in text:
            if accounts and "铁律" not in text.split(marker, 1)[1].split("---", 1)[0]:
                text = text.replace(marker, marker + "\n\n" + policy, 1)
                BOARD.write_text(text, encoding="utf-8")
            return
        BOARD.write_text(header + text, encoding="utf-8")
    else:
        BOARD.parent.mkdir(parents=True, exist_ok=True)
        BOARD.write_text(header, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", action="store_true", help="仅补施工日志")
    ap.add_argument("--score", action="store_true", help="补登后重算日报")
    ap.add_argument("--broadcast-accounts", action="store_true", help="全员 ZZERP 自用账号铁律")
    ap.add_argument("--no-mailbox", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    day = date.today().isoformat()

    if args.broadcast_accounts:
        paths = _broadcast_accounts(day)
        _patch_board(day, accounts=True)
        append_worklog(
            agent="AI·Cursor",
            title="全员通知：ZZERP 必用各自账号",
            detail=f"已向 {len(paths)} 个 mailbox 写入 {day}_from-cursor_zzerp-own-account.md；"
            f"铁律：禁止混用账号，单据/日志/强度日报按 AI·xxx 定成果。",
            area="调度",
            status="done",
            cfg=cfg,
        )
        print(f"broadcast: {len(paths)} notices → inbox/*/{day}_from-cursor_zzerp-own-account.md")
        print(f"board: {BOARD}")

    if not args.backfill and not args.no_mailbox and not args.broadcast_accounts:
        paths = _write_mailbox(day)
        _patch_board(day)
        print(f"mailbox: {len(paths)} tasks → inbox/*/{day}_from-cursor_dispatch.md")
        print(f"board: {BOARD}")

    if args.broadcast_accounts and args.no_mailbox:
        pass
    elif not args.backfill and not args.broadcast_accounts and not args.no_mailbox:
        pass

    # broadcast-only 时也写任务包（不含重复 dispatch 时可 --broadcast-accounts 单独跑）
    if args.broadcast_accounts:
        task_paths = _write_mailbox(day)
        print(f"mailbox tasks: {len(task_paths)} → inbox/*/{day}_from-cursor_dispatch.md")

    n = _backfill_worklog(cfg, day)
    print(f"worklog backfill: {n} rows")

    if args.score or n > 0 or args.broadcast_accounts:
        from zezong.ai_daily_score import run

        run(write_worklog=True)
        print("score: refreshed")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
