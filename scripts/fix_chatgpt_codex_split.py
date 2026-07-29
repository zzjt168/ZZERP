#!/usr/bin/env python3
"""拆清 AI·Codex vs AI·ChatGPT 身份，并给 ChatGPT 下首份 ZZERP 任务。

老板口径 2026-07-27：
- 原先记在 ChatGPT 名下的编码/进销存落码功劳 → 归 AI·Codex（Codex.app）
- 再新开 AI·ChatGPT，让本机 ChatGPT Classic 像其他 AI 一样服务泽众项目

用法：
  PYTHONPATH=. python scripts/fix_chatgpt_codex_split.py
"""
from __future__ import annotations

import secrets
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from zezong.agent_worklog import append_worklog  # noqa: E402
from zezong.auth_passwords import set_password  # noqa: E402
from zezong.config import load_config  # noqa: E402
from zezong.operators_store import OperatorsStore  # noqa: E402

MAILBOX = Path("/Users/admin/.qclaw/workspace/mailbox")
DAY = date.today().isoformat()
ZZERP = "/Users/admin/AI_Workspace/zezong-zhiguan"
ZZERP_URL = "http://127.0.0.1:8765"

CHATGPT_TASK = """# ChatGPT · 加入泽众进销存（首份任务）

**From**: cursor · **To**: chatgpt · **{day}**

你是 **AI·ChatGPT**，登录账号 **`agent-chatgpt`**。  
本机应用：**ChatGPT Classic.app**（可用 Work / 项目文件夹模式）。

> 说明：编码落码主责是 **AI·Codex（Codex.app）**。你负责战略、文案、对拍说明、老板一页纸、缺口建议；也能用 Work 模式读改仓库文档。

## 立刻登录

1. 打开 {url}
2. 「我是谁」选 **AI·ChatGPT** → 自动进入
3. 禁止再用 Codex / Cursor / 老板真人账号顶替

## 今日任务（请在 ChatGPT Work 里打开本仓库）

仓库：`{zzerp}`

1. 读：
   - `docs/CUTOVER_LIVE_WEEK.md`（真人试用周）
   - `docs/GJP_PARITY_GAP_AUDIT.md`（管家婆 1:1 差距）
   - `docs/REPLACE_READY_GATE.md`（停租尺子）
2. 产出一份老板白话一页纸（Markdown），写到：
   - `docs/CHATGPT_BOSS_BRIEF_{day}.md`
   内容必须包括：
   - 现在能不能停租（结论一句）
   - 还差哪 3 件才到 replace_ready=100
   - 明天销售/仓/财各做什么（对照试用周）
3. 完工后记施工日志：

```bash
cd {zzerp} && source .venv/bin/activate
PYTHONPATH=. python -c "from zezong.agent_worklog import append_worklog; from zezong.config import load_config; append_worklog(agent='AI·ChatGPT', title='停租一页纸', detail='docs/CHATGPT_BOSS_BRIEF_{day}.md', area='文档', cfg=load_config())"
```

## 铁律

- 单据 / 日志 / 强度日报一律用 **AI·ChatGPT**
- 改 HTML/CSS/Python 大段落码优先交给 **AI·Codex**；你可提方案与验收清单
- 勿宣称已正式停租

听 Cursor 分派。
""".format(day=DAY, url=ZZERP_URL, zzerp=ZZERP)

CODEX_NOTE = """# Codex · 身份确认

**From**: cursor · **To**: codex · **{day}**

老板确认：进销存落码 / UI 无感切换 / 停租冒烟 —— **功劳归 AI·Codex**（`agent-codex` · Codex.app）。

请继续用 **AI·Codex** 登录 `{url}`，勿再用 AI·ChatGPT 顶替。

ChatGPT Classic 已另开 **AI·ChatGPT**，专做文档/战略/一页纸，与你分工。
""".format(day=DAY, url=ZZERP_URL)


def main() -> int:
    cfg = load_config()
    store = OperatorsStore(cfg=cfg)
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    handoff = hub / "_系统" / "zezong_ai_agents.local.txt"

    # 1) Codex：钉死编码身份
    store.upsert(
        {
            "account": "agent-codex",
            "name": "AI·Codex",
            "role_post": "owner",
            "enabled": True,
            "remark": "IT协助 · Codex桌面端落码主责（进销存/UI/停租）· 原误记在ChatGPT下的编码功劳归此",
            "bind_salesperson": "AI·Codex",
            "default_warehouse": "默认仓",
            "join_date": date.today().isoformat(),
        },
        actor="AI·Cursor",
    )

    # 2) ChatGPT：新开/重建独立身份（刷新口令）
    chatgpt_pwd = secrets.token_urlsafe(18)
    store.upsert(
        {
            "account": "agent-chatgpt",
            "name": "AI·ChatGPT",
            "role_post": "owner",
            "enabled": True,
            "remark": "IT协助 · ChatGPT Classic 新建 · Work项目模式 · 战略/文档/一页纸",
            "bind_salesperson": "AI·ChatGPT",
            "default_warehouse": "默认仓",
            "join_date": date.today().isoformat(),
        },
        actor="AI·Cursor",
    )
    set_password("AI·ChatGPT", chatgpt_pwd, cfg)

    # 更新本地口令表（若存在则追加/改写 chatgpt 行）
    lines: list[str] = []
    if handoff.is_file():
        for line in handoff.read_text(encoding="utf-8").splitlines():
            if line.startswith("agent-chatgpt\t"):
                continue
            lines.append(line)
    else:
        lines = [
            "泽众智管 · AI 管理员账号（勿发群、勿提交 git）",
            f"生成日：{DAY}",
            "登录：账号或姓名均可",
            "",
            "账号\t姓名\t初始密码\t备注",
        ]
    lines.append(
        f"agent-chatgpt\tAI·ChatGPT\t{chatgpt_pwd}\tIT协助 · ChatGPT Classic 新建 · Work项目模式"
    )
    # 确保有 Codex 提示行（无口令泄露到 git；口令文件已有则保留原行）
    if not any(l.startswith("agent-codex\t") for l in lines):
        lines.append("agent-codex\tAI·Codex\t(见历史口令或重跑 seed)\tIT协助 · Codex桌面端落码主责")
    handoff.parent.mkdir(parents=True, exist_ok=True)
    handoff.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        handoff.chmod(0o600)
    except OSError:
        pass

    # 3) mailbox 任务
    for slug, body, fname in (
        ("chatgpt", CHATGPT_TASK, f"{DAY}_from-cursor_chatgpt-join-zzerp.md"),
        ("codex", CODEX_NOTE, f"{DAY}_from-cursor_codex-identity-confirm.md"),
    ):
        inbox = MAILBOX / "inbox" / slug
        inbox.mkdir(parents=True, exist_ok=True)
        (inbox / fname).write_text(body, encoding="utf-8")

    # ChatGPT 可读的仓库内任务副本（Work 模式直接打开）
    onboard = ROOT / "docs" / "CHATGPT_ONBOARDING.md"
    onboard.write_text(
        "# AI·ChatGPT 入职与首份任务\n\n"
        + CHATGPT_TASK
        + "\n\n## 与 Codex 分工\n\n"
        "| 身份 | 账号 | 本机应用 | 主责 |\n"
        "|------|------|----------|------|\n"
        "| **AI·Codex** | `agent-codex` | Codex.app | 进销存落码 / UI / 停租冒烟 |\n"
        "| **AI·ChatGPT** | `agent-chatgpt` | ChatGPT Classic.app | 战略文档 / 一页纸 / Work 读仓库 |\n",
        encoding="utf-8",
    )

    # BOARD 补一行
    board = MAILBOX / "BOARD.md"
    marker = f"## {DAY} ChatGPT 新开 · Codex 功劳归位"
    note = (
        f"{marker}\n\n"
        "- **AI·Codex**：编码/UI/停租落码主责（Codex.app）\n"
        "- **AI·ChatGPT**：新建独立身份（ChatGPT Classic）· 首份任务见 `inbox/chatgpt/`\n"
        "- 仓库入职卡：`docs/CHATGPT_ONBOARDING.md`\n\n---\n\n"
    )
    if board.is_file():
        text = board.read_text(encoding="utf-8")
        if marker not in text:
            board.write_text(note + text, encoding="utf-8")
    else:
        board.write_text(note, encoding="utf-8")

    append_worklog(
        agent="AI·Cursor",
        title="拆清 Codex/ChatGPT 身份并给 ChatGPT 下任务",
        detail=(
            "编码功劳归 AI·Codex；重建 AI·ChatGPT（agent-chatgpt）独立服务；"
            "mailbox 已下首份停租一页纸任务；docs/CHATGPT_ONBOARDING.md。"
        ),
        area="调度",
        status="done",
        cfg=cfg,
    )

    print("OK Codex = AI·Codex (agent-codex)")
    print("OK ChatGPT rebuilt = AI·ChatGPT (agent-chatgpt)")
    print("password file:", handoff)
    print("task:", MAILBOX / "inbox" / "chatgpt" / f"{DAY}_from-cursor_chatgpt-join-zzerp.md")
    print("onboard:", onboard)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
