"""本机 AI 强度每日评比（总分 100）— Cursor 总指挥出具。

用法：
  PYTHONPATH=. python -m zezong.ai_daily_score
  PYTHONPATH=. python -m zezong.ai_daily_score --json

输出：
  - 资料库 `_系统/ai_daily_scores/YYYY-MM-DD.json`
  - 同目录 `latest.md`（老板一眼表）
  - 可选写入 agent_worklog
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from dataclasses import asdict, dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

# —— 名册（本机 IT 部 · ~10+）——
# role: commander | assist | infra
# kind: ide | cli | app | gateway | patrol | strategy | local_llm
ROSTER: list[dict[str, Any]] = [
    {
        "id": "cursor",
        "name": "AI·Cursor",
        "account": "agent-cursor",
        "role": "commander",
        "kind": "ide",
        "apps": ["Cursor.app"],
        "bins": ["cursor"],
        "mailbox": "cursor",
        "blurb": "总指挥 · 代码/吸收/分派",
    },
    {
        "id": "codex",
        "name": "AI·Codex",
        "account": "agent-codex",
        "role": "assist",
        "kind": "cli",
        "apps": ["Codex.app"],
        "bins": ["codex"],
        "mailbox": "codex",
        "blurb": "Codex桌面端 · 进销存落码主责",
    },
    {
        "id": "qclaw",
        "name": "AI·QClaw",
        "account": "agent-qclaw",
        "role": "assist",
        "kind": "gateway",
        "apps": ["QClaw.app"],
        "bins": [],
        "mailbox": "qclaw",
        "ports": [59293, 51044],
        "blurb": "部署/VPS/生产同步",
    },
    {
        "id": "openclaw",
        "name": "AI·OpenClaw",
        "account": "agent-openclaw",
        "role": "assist",
        "kind": "gateway",
        "apps": ["OpenClaw.app"],
        "bins": ["openclaw"],
        "mailbox": "openclaw",
        "ports": [18789],
        "blurb": "本机自动化/收件箱",
    },
    {
        "id": "marvis",
        "name": "AI·Marvis",
        "account": "agent-marvis",
        "role": "assist",
        "kind": "app",
        "apps": ["Marvis.app"],
        "bins": [],
        "mailbox": "marvis",
        "launchagents": ["com.tencent.mac.marvis"],
        "blurb": "腾讯桌面助手 · 浏览器自动化/定时任务",
    },
    {
        "id": "workbuddy",
        "name": "AI·WorkBuddy",
        "account": "agent-workbuddy",
        "role": "assist",
        "kind": "app",
        "apps": ["WorkBuddy.app"],
        "bins": [],
        "mailbox": "workbuddy",
        "blurb": "文档审计 · 管家婆1:1对拍（沃克）",
    },
    {
        "id": "hermes",
        "name": "AI·Hermes",
        "account": "agent-hermes",
        "role": "assist",
        "kind": "cli",
        "apps": [],
        "bins": ["hermes"],
        "mailbox": "hermes",
        "blurb": "编排（老板少用 CLI）",
    },
    {
        "id": "claude",
        "name": "AI·Claude",
        "account": "agent-claude",
        "role": "assist",
        "kind": "local_llm",
        "apps": ["Claude.app"],
        "bins": ["claude"],
        "mailbox": "",
        "home": "~/.claude",
        "blurb": "Claude 本地 / Claude Code（可走 oMLX）",
    },
    {
        "id": "kodee",
        "name": "AI·Kodee",
        "account": "agent-kodee",
        "role": "assist",
        "kind": "patrol",
        "apps": [],
        "bins": [],
        "mailbox": "kodee",
        "blurb": "巡检自修复",
    },
    {
        "id": "chatgpt",
        "name": "AI·ChatGPT",
        "account": "agent-chatgpt",
        "role": "assist",
        "kind": "strategy",
        "apps": ["ChatGPT Classic.app", "ChatGPT.app"],
        "bins": [],
        "mailbox": "chatgpt",
        "blurb": "ChatGPT Classic · Work项目 · 战略/文档/一页纸",
    },
    {
        "id": "omlx",
        "name": "AI·oMLX",
        "account": "agent-omlx",
        "role": "infra",
        "kind": "infra",
        "apps": [],
        "bins": ["omlx"],
        "mailbox": "",
        "ports": [8000],
        "blurb": "本机大模型底座（OpenClaw/Claude 共用）",
    },
]


@dataclass
class ScoreRow:
    id: str
    name: str
    account: str
    role: str
    blurb: str
    total: int
    presence: int
    capability: int
    contribution: int
    reliability: int
    usability: int
    coordination: int
    grade: str
    note: str
    probes: dict[str, Any]


def _hub(cfg: dict[str, Any] | None) -> Path:
    hub = (cfg or {}).get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统"
    return Path(hub)


def _which(bin_name: str) -> bool:
    return bool(shutil.which(bin_name))


def _app_exists(name: str) -> bool:
    return (Path("/Applications") / name).exists()


def _port_up(port: int) -> bool:
    try:
        import socket

        with socket.create_connection(("127.0.0.1", int(port)), timeout=0.4):
            return True
    except OSError:
        return False


def _launchagent_loaded(prefix: str) -> bool:
    try:
        out = subprocess.check_output(["launchctl", "list"], text=True, timeout=5)
        return prefix in out
    except Exception:  # noqa: BLE001
        return False


def _mailbox_activity(slug: str, day: str) -> dict[str, int]:
    """粗测今日 mailbox 动静。"""
    root = Path("/Users/admin/.qclaw/workspace/mailbox")
    counts = {"inbox": 0, "archive": 0}
    if not slug:
        return counts
    for folder, key in (("inbox", "inbox"), ("archive", "archive")):
        d = root / folder / slug if folder == "inbox" else root / folder
        if not d.exists():
            continue
        for p in d.glob("*.md"):
            try:
                st = p.stat()
                mday = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d")
                if mday == day and (slug in p.name or folder == "inbox"):
                    counts[key] += 1
            except OSError:
                pass
    return counts


def _worklog_hits(name: str, day: str, cfg: dict[str, Any] | None) -> int:
    try:
        from .agent_worklog import list_worklog

        n = 0
        for r in list_worklog(cfg, limit=200):
            if str(r.get("agent") or "") != name:
                continue
            at = str(r.get("at") or "")
            if at.startswith(day):
                n += 1
        return n
    except Exception:  # noqa: BLE001
        return 0


def _capability_base(kind: str, role: str) -> int:
    """能力基线 /30 —— 对公司进销存 IT 工作的硬实力。"""
    table = {
        "ide": 28,  # Cursor
        "cli": 24,  # Codex / Hermes
        "gateway": 22,  # OpenClaw / QClaw
        "local_llm": 20,  # Claude local
        "app": 16,  # Marvis / WorkBuddy / ChatGPT app
        "patrol": 18,  # Kodee
        "strategy": 17,  # ChatGPT strategy
        "infra": 19,  # oMLX
    }
    base = table.get(kind, 15)
    if role == "commander":
        base = min(30, base + 2)
    return base


def _usability(kind: str, has_app: bool, *, agent_id: str = "") -> int:
    """老板好不好用 /10。"""
    if agent_id == "codex" and has_app:
        return 9  # Codex 桌面端：老板可直接用 App，不必 CLI
    if kind == "ide" and has_app:
        return 10
    if kind in {"app", "strategy"} and has_app:
        return 9
    if kind == "gateway" and has_app:
        return 7
    if kind == "local_llm" and has_app:
        return 8
    if kind == "cli":
        return 4  # 老板不习惯命令行
    if kind == "patrol":
        return 5
    if kind == "infra":
        return 3
    return 5


def _grade(total: int) -> str:
    if total >= 90:
        return "S"
    if total >= 80:
        return "A"
    if total >= 70:
        return "B"
    if total >= 60:
        return "C"
    return "D"


def score_one(meta: dict[str, Any], *, day: str, cfg: dict[str, Any] | None) -> ScoreRow:
    bins_ok = [b for b in (meta.get("bins") or []) if _which(b)]
    apps_ok = [a for a in (meta.get("apps") or []) if _app_exists(a)]
    ports = meta.get("ports") or []
    ports_ok = [p for p in ports if _port_up(p)]
    la_ok = False
    for pref in meta.get("launchagents") or []:
        if _launchagent_loaded(pref):
            la_ok = True
            break
    home = meta.get("home")
    home_ok = False
    if home:
        home_ok = Path(os.path.expanduser(str(home))).exists()

    # Presence /15
    presence = 0
    if bins_ok or apps_ok or home_ok or la_ok:
        presence += 8
    if apps_ok:
        presence += 3
    if bins_ok:
        presence += 2
    if ports and ports_ok:
        presence += 2
    elif ports and not ports_ok:
        presence = max(0, presence - 2)
    if la_ok:
        presence += 1
    presence = min(15, presence)

    capability = _capability_base(str(meta.get("kind")), str(meta.get("role")))

    # Contribution /30 — 今日施工日志 + mailbox + 客观产出探测
    wl = _worklog_hits(str(meta["name"]), day, cfg)
    mb = _mailbox_activity(str(meta.get("mailbox") or ""), day)
    activity_bonus = 0
    activity_notes: list[str] = []
    try:
        from .agent_activity import probe as activity_probe

        ap = activity_probe(str(meta["id"]), day)
        activity_bonus = int(ap.get("contribution_bonus") or 0)
        activity_notes = list(ap.get("notes") or [])
    except Exception:  # noqa: BLE001
        pass
    contribution = 0
    contribution += min(18, wl * 6)
    contribution += min(8, mb["inbox"] * 2 + mb["archive"] * 2)
    contribution += min(12, activity_bonus)
    if meta.get("role") == "commander":
        # 总指挥保底：今日有开工就算在线指挥
        contribution = max(contribution, 12 if presence >= 10 else contribution)
    if meta.get("role") == "infra" and ports_ok:
        contribution = max(contribution, 10)  # 底座在线算贡献
    contribution = min(30, contribution)

    # Reliability /15
    reliability = 6
    if presence >= 12:
        reliability += 5
    elif presence >= 8:
        reliability += 3
    if ports and ports_ok:
        reliability += 3
    if meta.get("id") == "hermes":
        reliability -= 1  # CLI 易闲置
    if meta.get("id") == "omlx" and not ports_ok:
        reliability = 4
    reliability = max(0, min(15, reliability))

    usability = _usability(str(meta.get("kind")), bool(apps_ok), agent_id=str(meta.get("id") or ""))

    # Coordination /10 — 有邮箱且今日有动静 / 或已建操作员账号
    coordination = 3
    if meta.get("mailbox"):
        coordination += 3
        if mb["inbox"] or mb["archive"]:
            coordination += 3
    if wl:
        coordination += 2
    if activity_notes:
        coordination += 2
    if meta.get("role") == "commander":
        coordination = min(10, coordination + 2)
    coordination = min(10, coordination)

    total = presence + capability + contribution + reliability + usability + coordination
    total = max(0, min(100, int(total)))

    notes = []
    if not (bins_ok or apps_ok or home_ok):
        notes.append("本机未检出安装")
    if ports and not ports_ok:
        notes.append(f"端口未开:{ports}")
    if ports_ok:
        notes.append(f"服务在线:{ports_ok}")
    if wl:
        notes.append(f"今日日志×{wl}")
    if activity_notes:
        notes.append("；".join(activity_notes[:3]))
    if meta.get("role") == "commander":
        notes.append("总指挥")
    if meta.get("id") == "hermes":
        notes.append("老板少用CLI")

    return ScoreRow(
        id=str(meta["id"]),
        name=str(meta["name"]),
        account=str(meta["account"]),
        role=str(meta["role"]),
        blurb=str(meta.get("blurb") or ""),
        total=total,
        presence=presence,
        capability=capability,
        contribution=contribution,
        reliability=reliability,
        usability=usability,
        coordination=coordination,
        grade=_grade(total),
        note="；".join(notes) or "—",
        probes={
            "bins": bins_ok,
            "apps": apps_ok,
            "ports_up": ports_ok,
            "launchagent": la_ok,
            "worklog_today": wl,
            "mailbox_today": mb,
            "activity": activity_notes,
        },
    )


def render_md(day: str, rows: list[ScoreRow]) -> str:
    lines = [
        f"# 本机 AI 强度日报 · {day}",
        "",
        "> Cursor 总指挥评比 · 总分 100 · 本机 AI = 公司 IT 部",
        "",
        "计分：在线15 + 能力30 + 今日贡献30 + 稳定15 + 好用10 + 协同10",
        "",
        "| 排名 | 姓名 | 账号 | 角色 | 总分 | 档 | 在线 | 能力 | 贡献 | 稳定 | 好用 | 协同 | 备注 |",
        "|------|------|------|------|------|----|------|------|------|------|------|------|------|",
    ]
    for i, r in enumerate(rows, 1):
        role_zh = {"commander": "总指挥", "assist": "协助", "infra": "底座"}.get(r.role, r.role)
        lines.append(
            f"| {i} | {r.name} | `{r.account}` | {role_zh} | **{r.total}** | {r.grade} "
            f"| {r.presence} | {r.capability} | {r.contribution} | {r.reliability} "
            f"| {r.usability} | {r.coordination} | {r.note} |"
        )
    lines += [
        "",
        "## 一句话",
        f"- 第一名：**{rows[0].name}**（{rows[0].total}）— {rows[0].blurb}",
        f"- 需加油：{'、'.join(x.name for x in rows[-3:][::-1])}（贡献/在线偏低）",
        "",
        f"生成：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
    ]
    return "\n".join(lines)


def run(*, write_worklog: bool = True) -> dict[str, Any]:
    try:
        from .config import load_config
    except ImportError:
        from zezong.config import load_config  # type: ignore

    cfg = load_config()
    day = date.today().isoformat()
    rows = [score_one(m, day=day, cfg=cfg) for m in ROSTER]
    rows.sort(key=lambda r: (-r.total, r.name))

    out_dir = _hub(cfg) / "_系统" / "ai_daily_scores"
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "day": day,
        "at": datetime.now().isoformat(timespec="seconds"),
        "scorer": "AI·Cursor",
        "scale": {
            "presence": 15,
            "capability": 30,
            "contribution": 30,
            "reliability": 15,
            "usability": 10,
            "coordination": 10,
            "total": 100,
        },
        "rows": [asdict(r) for r in rows],
    }
    json_path = out_dir / f"{day}.json"
    md_path = out_dir / f"{day}.md"
    latest_md = out_dir / "latest.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = render_md(day, rows)
    md_path.write_text(md, encoding="utf-8")
    latest_md.write_text(md, encoding="utf-8")

    # 仓库副本方便 Cursor 打开
    repo_copy = Path(__file__).resolve().parents[1] / "docs" / "AI_DAILY_SCORE_LATEST.md"
    try:
        repo_copy.write_text(md, encoding="utf-8")
    except OSError:
        pass

    if write_worklog:
        try:
            from .agent_worklog import append_worklog

            top = "、".join(f"{r.name}{r.total}" for r in rows[:3])
            append_worklog(
                agent="AI·Cursor",
                title=f"AI强度日报 {day}",
                detail=f"前三：{top}。全文见资料库 _系统/ai_daily_scores/{day}.md",
                area="IT评比",
                status="done",
                cfg=cfg,
            )
        except Exception:  # noqa: BLE001
            pass

    payload["paths"] = {"json": str(json_path), "md": str(md_path), "latest": str(latest_md)}
    return payload


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-worklog", action="store_true")
    args = ap.parse_args()
    payload = run(write_worklog=not args.no_worklog)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(Path(payload["paths"]["latest"]).read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
