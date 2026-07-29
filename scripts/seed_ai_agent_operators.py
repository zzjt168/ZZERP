#!/usr/bin/env python3
"""为公司应用（泽众智管）批量开通本机 AI · IT 部账号。

用法：
  cd /Users/admin/AI_Workspace/zezong-zhiguan
  source .venv/bin/activate
  PYTHONPATH=. python scripts/seed_ai_agent_operators.py

账号出现在「操作员 → 岗位：IT部」；单据 created_by / 施工日志用「AI·xxx」真名。
初始密码写入资料库 `_系统/zezong_ai_agents.local.txt`（勿提交 git）。
"""
from __future__ import annotations

import json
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

# 口径：本机 AI = 公司 IT 部；Cursor 总指挥，其余协助。岗位码 it（非所有权）。
AGENTS: list[dict[str, str]] = [
    {
        "account": "agent-cursor",
        "name": "AI·Cursor",
        "role_post": "it",
        "remark": "IT总指挥 · 代码/吸收/手册/分派",
    },
    {
        "account": "agent-codex",
        "name": "AI·Codex",
        "role_post": "it",
        "remark": "IT协助 · Codex桌面端落码主责（进销存/UI/停租）",
    },
    {
        "account": "agent-qclaw",
        "name": "AI·QClaw",
        "role_post": "it",
        "remark": "IT协助 · 部署/VPS/生产同步",
    },
    {
        "account": "agent-openclaw",
        "name": "AI·OpenClaw",
        "role_post": "it",
        "remark": "IT协助 · 本机自动化/收件箱/吸收",
    },
    {
        "account": "agent-chatgpt",
        "name": "AI·ChatGPT",
        "role_post": "it",
        "remark": "IT协助 · ChatGPT Classic · Work项目模式 · 战略/文档/一页纸",
    },
    {
        "account": "agent-claude",
        "name": "AI·Claude",
        "role_post": "it",
        "remark": "IT协助 · 本地大模型对话",
    },
    {
        "account": "agent-marvis",
        "name": "AI·Marvis",
        "role_post": "it",
        "remark": "IT协助 · 浏览器自动化/定时任务",
    },
    {
        "account": "agent-workbuddy",
        "name": "AI·WorkBuddy",
        "role_post": "it",
        "remark": "IT协助 · 管家婆1:1审计（沃克）",
    },
    {
        "account": "agent-hermes",
        "name": "AI·Hermes",
        "role_post": "it",
        "remark": "IT协助 · 编排（老板少用CLI）",
    },
    {
        "account": "agent-kodee",
        "name": "AI·Kodee",
        "role_post": "it",
        "remark": "IT协助 · 巡检自修复",
    },
    {
        "account": "agent-omlx",
        "name": "AI·oMLX",
        "role_post": "it",
        "remark": "IT底座 · 本机大模型服务",
    },
    {
        "account": "agent-gemini",
        "name": "AI·Gemini",
        "role_post": "it",
        "remark": "IT协助 · Gemini 日报/多模态",
    },
    {
        "account": "agent-deepseek",
        "name": "AI·DeepSeek",
        "role_post": "it",
        "remark": "IT协助 · DeepSeek 日报/推理",
    },
    {
        "account": "agent-qwen",
        "name": "AI·Qwen",
        "role_post": "it",
        "remark": "IT协助 · 通义千问",
    },
    {
        "account": "agent-ollama",
        "name": "AI·Ollama",
        "role_post": "it",
        "remark": "IT底座 · 本机 Ollama 服务",
    },
]


def main() -> int:
    cfg = load_config()
    store = OperatorsStore(cfg=cfg)
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    handoff = hub / "_系统" / "zezong_ai_agents.local.txt"
    handoff.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "泽众智管 · AI · IT 部账号（勿发群、勿提交 git）",
        f"生成日：{date.today().isoformat()}",
        "登录：账号或姓名均可；密码默认已写入哈希库（试用期可不校验密码）",
        "岗位：IT部（it）· 全模块施工权 · 非所有权帐号",
        "施工日志：操作员页 / API /api/erp/agent_worklog",
        "",
        "账号\t姓名\t初始密码\t备注",
    ]
    created: list[str] = []
    for a in AGENTS:
        # 高权限服务账号禁止可猜默认口令；每次首次/重置执行生成独立随机口令。
        password = secrets.token_urlsafe(18)
        row = store.upsert(
            {
                "account": a["account"],
                "name": a["name"],
                "role_post": a["role_post"],
                "enabled": True,
                "remark": a["remark"],
                "bind_salesperson": a["name"],
                "default_warehouse": "默认仓",
                "join_date": date.today().isoformat(),
                "mobile": "",
                "phone": "",
            },
            actor="AI·Cursor",
        )
        set_password(a["name"], password, cfg)
        lines.append(f"{a['account']}\t{a['name']}\t{password}\t{a['remark']}")
        created.append(a["account"])
        print("OK", row.get("account"), row.get("name"), row.get("role_post"))

    handoff.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        handoff.chmod(0o600)
    except OSError:
        pass

    append_worklog(
        agent="AI·Cursor",
        title="开通岗位「IT部」并挂载本机全部 AI 账号",
        detail=(
            f"已开通：{', '.join(created)}。"
            "Cursor=总指挥，其余=协助；岗位码 it（IT部），全模块施工权，非所有权帐号。"
            "操作员页可见「岗位：IT部」卡片与施工日志。"
        ),
        area="账号/权限",
        status="done",
        cfg=cfg,
    )

    # 清单快照
    agents = [
        r
        for r in store.list_operators()
        if str(r.get("account") or "").startswith("agent-")
        or str(r.get("name") or "").startswith("AI·")
    ]
    print(json.dumps({"ok": True, "count": len(agents), "agents": agents, "handoff": str(handoff)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
