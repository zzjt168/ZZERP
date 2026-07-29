#!/usr/bin/env python3
"""AI Center · Organization Runtime Dispatcher（TASK-CHATGPT-0001/0002）

Markdown 给人；runtime/*.json 给 AI。

用法：
  PYTHONPATH=. python scripts/ai_center.py board      # 自动重生 BOARD.md + board.json
  PYTHONPATH=. python scripts/ai_center.py sync       # 全量同步 runtime JSON
  PYTHONPATH=. python scripts/ai_center.py context    # AI 启动：Context Engine
  PYTHONPATH=. python scripts/ai_center.py guard      # Architecture Guard
  PYTHONPATH=. python scripts/ai_center.py graph --topic overview
  PYTHONPATH=. python scripts/ai_center.py impact --of zezong/gjp_kpi.py
  PYTHONPATH=. python scripts/ai_center.py new|claim|finish|review-done|test-done
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENTER = ROOT / "ai-center"
TASKS = CENTER / "tasks"
STAGES = ("open", "claimed", "review", "testing", "done")
MAILBOX = Path("/Users/admin/.qclaw/workspace/mailbox")

AGENT_SLUG = {
    "cursor": "cursor",
    "codex": "codex",
    "chatgpt": "chatgpt",
    "workbuddy": "workbuddy",
    "marvis": "marvis",
    "openclaw": "openclaw",
    "qclaw": "qclaw",
    "hermes": "hermes",
    "claude": "claude",
    "kodee": "kodee",
}

KIND_DEFAULT_OWNER = {
    "code": "cursor",
    "docs": "chatgpt",
    "review": "chatgpt",
    "test": "codex",
    "knowledge": "chatgpt",
    "org": "cursor",
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _day() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _ensure_dirs() -> None:
    for s in STAGES:
        (TASKS / s).mkdir(parents=True, exist_ok=True)
    for d in (
        "reviews",
        "reviews/objects",
        "knowledge",
        "decisions",
        "risks",
        "risk",
        "memory",
        "memory/lessons",
        "templates",
        "architecture",
        "runtime",
    ):
        (CENTER / d).mkdir(parents=True, exist_ok=True)


def _sync_runtime(snap: dict[str, str] | None = None) -> None:
    try:
        from zezong.ai_org_runtime import sync_all

        counts = {s: _count_tasks(s) for s in STAGES}
        sync_all(lightweight=False, snap=snap, counts=counts)
    except Exception as e:  # noqa: BLE001
        print(f"[ai-center] runtime sync warn: {e}", file=sys.stderr)


def _count_tasks(stage: str) -> int:
    return len(list((TASKS / stage).glob("TASK-*.md")))


def _engineering_snapshot() -> dict[str, str]:
    """尽量读现成 JSON，失败则标 n/a（board 永不因缺数而崩）。"""
    hub = Path("/Users/admin/ai-hq/泽众人效管理系统/_系统")
    out = {
        "replace_ready": "n/a",
        "menu_live_pct": "n/a",
        "smoke": "n/a",
        "tests": "n/a",
        "coverage": "n/a",
        "commits": "n/a",
    }
    try:
        import json

        audit = hub / "capability_audit_latest.json"
        if audit.is_file():
            j = json.loads(audit.read_text(encoding="utf-8"))
            scores = j.get("scores") or {}
            out["replace_ready"] = str(scores.get("replace_ready", "n/a"))
            out["menu_live_pct"] = str(scores.get("menu_live_pct", "n/a"))
        smoke = hub / "cutover_smoke_latest.json"
        if smoke.is_file():
            j = json.loads(smoke.read_text(encoding="utf-8"))
            out["smoke"] = f"{j.get('pass', '?')}/{j.get('total', '?')} ok={j.get('ok')}"
        cov = hub / "gjp_coverage_latest.json"
        if not cov.is_file():
            cov = ROOT / "tmp" / "logs" / "cutover_absorb_latest.json"
        if cov.is_file():
            j = json.loads(cov.read_text(encoding="utf-8"))
            c = j.get("coverage") or j
            out["coverage"] = str(c.get("summary") or c.get("cover_pct") or "见文件")[:80]
    except Exception:  # noqa: BLE001
        pass
    try:
        import subprocess

        log = subprocess.check_output(
            ["git", "-C", str(ROOT), "log", "--oneline", "-5", "--since=midnight"],
            text=True,
            timeout=5,
        ).strip()
        out["commits"] = log.replace("\n", " · ") if log else "（今日无提交）"
    except Exception:  # noqa: BLE001
        pass
    # pytest 最近结果：不强制跑，只读标记文件
    try:
        marker = ROOT / "tmp" / "ai-center" / "last_pytest.txt"
        if marker.is_file():
            out["tests"] = marker.read_text(encoding="utf-8").strip()[:80]
    except Exception:  # noqa: BLE001
        pass
    return out


def _write_board() -> None:
    snap = _engineering_snapshot()
    open_n = _count_tasks("open")
    review_n = _count_tasks("review")
    testing_n = _count_tasks("testing")
    claimed_n = _count_tasks("claimed")
    done_n = _count_tasks("done")
    risk_path = CENTER / "risk" / "RISK_REGISTER.md"
    high_risks = []
    if risk_path.is_file():
        for line in risk_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("| R-") and "| open |" in line:
                high_risks.append(line.strip())
    lines = [
        f"# AI Organization BOARD · {_day()}",
        "",
        "> ⚠️ **AUTO-GENERATED · 禁止手改**",
        f"> 刷新：`PYTHONPATH=. python scripts/ai_center.py board` · {_now()}",
        "> 机器可读：`ai-center/runtime/board.json`",
        "",
        "## 工程状态（一眼）",
        "",
        f"| 指标 | 值 |",
        f"|------|-----|",
        f"| Replace Ready | **{snap['replace_ready']}** |",
        f"| Menu live % | {snap['menu_live_pct']} |",
        f"| Smoke | {snap['smoke']} |",
        f"| Tests | {snap['tests']} |",
        f"| Coverage | {snap['coverage']} |",
        f"| Open Tasks | {open_n} |",
        f"| Claimed | {claimed_n} |",
        f"| Review Waiting | **{review_n}** |",
        f"| Testing | {testing_n} |",
        f"| Done | {done_n} |",
        f"| High Risks (open) | {len(high_risks)} |",
        "",
        "## Today's Commits",
        "",
        snap["commits"] or "—",
        "",
        "## High Risks",
        "",
    ]
    if high_risks:
        lines.extend(f"- `{r}`" for r in high_risks[:12])
    else:
        lines.append("- （无 open 风险行，或见 risk/RISK_REGISTER.md）")
    lines.append("")
    for s in STAGES:
        files = sorted((TASKS / s).glob("TASK-*.md"))
        lines.append(f"## Tasks · {s} ({len(files)})")
        if not files:
            lines.append("- （空）")
        else:
            for p in files:
                meta = _parse_front(p.read_text(encoding="utf-8"))
                title = meta.get("title") or p.stem
                owner = meta.get("owner") or "—"
                pri = meta.get("priority") or ""
                lines.append(f"- `{p.name}` · {pri} · {title} · owner={owner}")
        lines.append("")
    (CENTER / "BOARD.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    _sync_runtime(snap)


def _notify(slug: str, title: str, body: str) -> None:
    if slug not in AGENT_SLUG.values():
        return
    inbox = MAILBOX / "inbox" / slug
    inbox.mkdir(parents=True, exist_ok=True)
    path = inbox / f"{_day()}_from-ai-center_{title}.md"
    path.write_text(body, encoding="utf-8")


def _parse_front(text: str) -> dict[str, str]:
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        m2 = re.search(r"```yaml\n(.*?)\n```", text, re.S)
        raw = m2.group(1) if m2 else ""
    else:
        raw = m.group(1)
    out: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def _find_task(task_id: str) -> tuple[Path, str] | None:
    for s in STAGES:
        for p in (TASKS / s).glob(f"{task_id}*.md"):
            return p, s
    return None


def _next_id() -> str:
    nums: list[int] = []
    for s in STAGES:
        for p in (TASKS / s).glob("TASK-*.md"):
            m = re.match(r"TASK-(\d+)", p.name)
            if m:
                nums.append(int(m.group(1)))
    n = max(nums) + 1 if nums else 1001
    return f"TASK-{n:04d}"


def cmd_status(_: argparse.Namespace) -> int:
    _ensure_dirs()
    _write_board()
    print((CENTER / "BOARD.md").read_text(encoding="utf-8"))
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    _ensure_dirs()
    tid = args.id or _next_id()
    kind = (args.kind or "code").strip()
    owner = (args.owner or KIND_DEFAULT_OWNER.get(kind, "cursor")).strip()
    title = (args.title or "未命名任务").strip()
    created_by = (args.by or "dispatcher").strip()
    body = f"""---
id: {tid}
title: {title}
status: open
kind: {kind}
owner: {owner}
created_by: {created_by}
created_at: {_day()}
priority: {args.priority or 'P1'}
depends_on: []
knowledge: []
---

## 目标

{args.goal or title}

## 验收

- [ ] 功能可用 / 文档落盘 / 测试绿（按 kind）

## 施工日志

- {_now()} 创建 · by {created_by} · 建议 owner={owner}

## Diff

## Review

## Test log
"""
    path = TASKS / "open" / f"{tid}.md"
    path.write_text(body, encoding="utf-8")
    _write_board()
    _notify(
        owner,
        tid.lower(),
        f"# 新任务 {tid}\n\n**{title}**\n\n请 `claim`：\n```bash\nPYTHONPATH=. python scripts/ai_center.py claim {tid} --agent {owner}\n```\n\n文件：`ai-center/tasks/open/{tid}.md`\n",
    )
    print(f"created {path}")
    return 0


def _move(task_id: str, to_stage: str, *, agent: str, note: str) -> Path:
    found = _find_task(task_id)
    if not found:
        raise SystemExit(f"找不到任务 {task_id}")
    src, cur = found
    dst_dir = TASKS / to_stage
    dst = dst_dir / src.name
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^status:.*$", f"status: {to_stage}", text, count=1)
    if agent:
        if re.search(r"(?m)^owner:", text):
            text = re.sub(r"(?m)^owner:.*$", f"owner: {agent}", text, count=1)
        else:
            text = text.replace("---\n", f"---\nowner: {agent}\n", 1)
    text += f"\n- {_now()} → {to_stage} · agent={agent} · {note}\n"
    if cur == to_stage and src.resolve() == dst.resolve():
        src.write_text(text, encoding="utf-8")
        _write_board()
        return src
    dst.write_text(text, encoding="utf-8")
    if dst.resolve() != src.resolve():
        src.unlink()
    _write_board()
    return dst


def cmd_claim(args: argparse.Namespace) -> int:
    agent = args.agent.strip()
    found = _find_task(args.task)
    if not found:
        raise SystemExit(f"找不到任务 {args.task}")
    _src, cur = found
    # open → claimed；testing 保持 testing（只改 owner）；其它阶段禁止乱认领
    if cur == "open":
        p = _move(args.task, "claimed", agent=agent, note="认领")
    elif cur == "testing":
        p = _move(args.task, "testing", agent=agent, note="认领测试")
    elif cur == "claimed":
        p = _move(args.task, "claimed", agent=agent, note="改认领")
    else:
        raise SystemExit(f"任务在 {cur}，不能 claim（请走 finish / review-done / test-done）")
    print(f"claimed {p}")
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    agent = args.agent.strip()
    found = _find_task(args.task)
    if not found:
        raise SystemExit(f"找不到任务 {args.task}")
    _src, cur = found
    if cur not in {"claimed", "open"}:
        raise SystemExit(f"任务在 {cur}，不能 finish")
    if cur == "open":
        _move(args.task, "claimed", agent=agent, note="自动认领后完工")
    p = _move(args.task, "review", agent=agent, note="施工完成，送审")
    _notify(
        "chatgpt",
        f"review-{args.task.lower()}",
        f"# 待审 {args.task}\n\n施工方：**{agent}**\n\n请读 `ai-center/tasks/review/{p.name}`，写 `ai-center/reviews/{args.task}.md`，然后：\n\n```bash\nPYTHONPATH=. python scripts/ai_center.py review-done {args.task} --agent chatgpt --verdict pass\n# 或 --verdict revise\n```\n",
    )
    print(f"sent to review {p}")
    return 0


def cmd_review_done(args: argparse.Namespace) -> int:
    agent = args.agent.strip()
    verdict = (args.verdict or "pass").strip().lower()
    review_path = CENTER / "reviews" / f"{args.task}.md"
    if not review_path.is_file():
        review_path.write_text(
            f"""---
task: {args.task}
reviewer: AI·ChatGPT
at: {_now()}
verdict: {verdict}
---

## 结论

{args.note or verdict}

## 问题清单

（无则写无）

## 知识库是否需更新

- [ ] 否
""",
            encoding="utf-8",
        )
    # Review Object（机器可读）
    try:
        from zezong.ai_org_runtime import write_review_object

        write_review_object(
            {
                "task": args.task,
                "files": [],
                "risk": [],
                "impact": [],
                "need_tests": ["cutover_smoke"] if verdict == "pass" else [],
                "verdict": verdict,
                "reviewer": agent,
                "note": args.note or "",
                "updated_at": _now(),
            }
        )
    except Exception as e:  # noqa: BLE001
        print(f"[ai-center] review object warn: {e}", file=sys.stderr)
    if verdict == "pass":
        # 送测：owner 固定建议 Codex
        p = _move(args.task, "testing", agent="codex", note=f"review {verdict} by {agent}")
        _notify(
            "codex",
            f"test-{args.task.lower()}",
            f"# 待测 {args.task}\n\nReview 已通过。请：\n\n```bash\nPYTHONPATH=. python scripts/ai_center.py claim {args.task} --agent codex\n# 测完\nPYTHONPATH=. python scripts/ai_center.py test-done {args.task} --agent codex\n```\n",
        )
        print(f"passed review → testing {p}")
    elif verdict == "revise":
        p = _move(args.task, "open", agent="cursor", note="review revise → 回 open")
        _notify("cursor", f"revise-{args.task.lower()}", f"# 需返工 {args.task}\n\n见 `ai-center/reviews/{args.task}.md`\n")
        print(f"revise → open {p}")
    else:
        p = _move(args.task, "open", agent="cursor", note=f"review {verdict}")
        print(f"blocked → open {p}")
    return 0


def cmd_sync(_: argparse.Namespace) -> int:
    _ensure_dirs()
    from zezong.ai_org_runtime import sync_all

    snap = _engineering_snapshot()
    out = sync_all(lightweight=False, snap=snap, counts={s: _count_tasks(s) for s in STAGES})
    _write_board()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_context(args: argparse.Namespace) -> int:
    from zezong.ai_org_runtime import build_context

    ctx = build_context(agent=(args.agent or "").strip())
    print(json.dumps(ctx, ensure_ascii=False, indent=2))
    return 0


def cmd_guard(args: argparse.Namespace) -> int:
    from zezong.ai_org_runtime import architecture_guard

    files = [x.strip() for x in (args.files or "").split(",") if x.strip()] or None
    result = architecture_guard(files=files)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 2


def cmd_graph(args: argparse.Namespace) -> int:
    from zezong.ai_org_runtime import graph_search

    print(json.dumps(graph_search(args.topic or ""), ensure_ascii=False, indent=2))
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    from zezong.ai_org_runtime import impact_of

    print(json.dumps(impact_of(args.of or ""), ensure_ascii=False, indent=2))
    return 0


def cmd_brain(_: argparse.Namespace) -> int:
    from zezong.ai_native import build_brain, append_timeline

    brain = build_brain()
    append_timeline({"agent": "system", "action": "brain_read", "detail": "Project Brain refreshed"})
    print(json.dumps(brain, ensure_ascii=False, indent=2))
    return 0


def cmd_entity(args: argparse.Namespace) -> int:
    from zezong.ai_native import lookup_entity

    print(json.dumps(lookup_entity(args.id or ""), ensure_ascii=False, indent=2))
    return 0


def cmd_semantic_review(args: argparse.Namespace) -> int:
    from zezong.ai_native import semantic_review

    files = [x.strip() for x in (args.files or "").split(",") if x.strip()] or None
    result = semantic_review(files, agent=(args.agent or "cursor").strip())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 2


def cmd_impact_score(args: argparse.Namespace) -> int:
    from zezong.ai_native import change_impact_score

    files = [x.strip() for x in (args.files or "").split(",") if x.strip()] or None
    print(json.dumps(change_impact_score(files), ensure_ascii=False, indent=2))
    return 0


def cmd_timeline(args: argparse.Namespace) -> int:
    from zezong.ai_native import load_timeline, append_timeline

    if args.note:
        append_timeline(
            {
                "agent": args.agent or "system",
                "action": args.action or "note",
                "detail": args.note,
                "entity": args.entity or None,
            }
        )
    print(json.dumps({"ok": True, "events": load_timeline(limit=int(args.limit or 40))}, ensure_ascii=False, indent=2))
    return 0


def cmd_product(_: argparse.Namespace) -> int:
    from zezong.productization import build_product_snapshot

    print(json.dumps(build_product_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_feature(args: argparse.Namespace) -> int:
    from zezong.productization import feature_lookup, load_feature_registry

    if args.id:
        print(json.dumps(feature_lookup(args.id), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(load_feature_registry(), ensure_ascii=False, indent=2))
    return 0


def cmd_roi(_: argparse.Namespace) -> int:
    from zezong.customer_zero import build_metrics

    print(json.dumps(build_metrics(), ensure_ascii=False, indent=2))
    return 0


def cmd_customer_zero(_: argparse.Namespace) -> int:
    from zezong.customer_zero import build_metrics

    m = build_metrics()
    print(json.dumps(m, ensure_ascii=False, indent=2))
    return 0


def cmd_replace(_: argparse.Namespace) -> int:
    from zezong.customer_zero import build_replace_snapshot

    print(json.dumps(build_replace_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_wartime(args: argparse.Namespace) -> int:
    from zezong.ai_wartime import (
        build_wartime_snapshot,
        ensure_daily_stubs,
        idle_check,
        next_backlog_item,
        claim_backlog_item,
    )

    if args.hardware:
        import subprocess
        from pathlib import Path

        script = Path(__file__).resolve().parents[1] / "scripts" / "local_ai_wartime_boot.sh"
        r = subprocess.run(["bash", str(script)], capture_output=True, text=True)
        print(r.stdout or "")
        if r.stderr:
            print(r.stderr, file=__import__("sys").stderr)
        # also dump capacity pointer
        print(json.dumps({"ok": r.returncode == 0, "doc": "ai-center/HARDWARE_CAPACITY.md"}, ensure_ascii=False))
        return r.returncode
    if args.ensure_daily:
        created = ensure_daily_stubs()
        print(json.dumps({"ok": True, "created": created}, ensure_ascii=False, indent=2))
        return 0
    if args.next:
        agent = (args.agent or "cursor").strip()
        item = next_backlog_item(agent)
        print(json.dumps({"ok": True, "agent": agent, "next": item}, ensure_ascii=False, indent=2))
        return 0
    if args.claim:
        print(json.dumps(claim_backlog_item(args.claim, (args.agent or "cursor").strip()), ensure_ascii=False, indent=2))
        return 0
    if args.idle_check:
        print(json.dumps(idle_check(auto_claim=bool(args.auto_claim)), ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(build_wartime_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_factory(args: argparse.Namespace) -> int:
    from zezong.ai_factory import (
        build_factory_snapshot,
        hardware_daily_report,
        collect_logs,
        benchmark_stub,
        aiops_metrics,
    )

    if args.hardware_report:
        print(json.dumps(hardware_daily_report(), ensure_ascii=False, indent=2))
        return 0
    if args.collect_logs:
        print(json.dumps(collect_logs(), ensure_ascii=False, indent=2))
        return 0
    if args.benchmark:
        print(json.dumps(benchmark_stub(), ensure_ascii=False, indent=2))
        return 0
    if args.aiops:
        print(json.dumps(aiops_metrics(), ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(build_factory_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_group(args: argparse.Namespace) -> int:
    from zezong.group_business import build_group_snapshot, route_preview

    if args.route_customer:
        print(json.dumps(route_preview(args.route_customer, args.proposed or ""), ensure_ascii=False, indent=2))
        return 0
    print(json.dumps(build_group_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_test_done(args: argparse.Namespace) -> int:
    agent = args.agent.strip()
    found = _find_task(args.task)
    if not found:
        raise SystemExit(f"找不到任务 {args.task}")
    _src, cur = found
    if cur not in {"testing", "claimed"}:
        raise SystemExit(f"任务在 {cur}，不能 test-done")
    p = _move(args.task, "done", agent=agent, note="测试完成归档")
    print(f"done {p}")
    return 0


def cmd_suggest(_: argparse.Namespace) -> int:
    """简单建议：open 任务按 kind 派默认 owner。"""
    _ensure_dirs()
    print("## 建议分配\n")
    for p in sorted((TASKS / "open").glob("TASK-*.md")):
        meta = _parse_front(p.read_text(encoding="utf-8"))
        kind = meta.get("kind") or "code"
        owner = meta.get("owner") or KIND_DEFAULT_OWNER.get(kind, "cursor")
        print(f"- {p.name}: kind={kind} → claim --agent {owner}")
    review_n = len(list((TASKS / "review").glob("TASK-*.md")))
    test_n = len(list((TASKS / "testing").glob("TASK-*.md")))
    print(f"\n待审={review_n}（ChatGPT） · 待测={test_n}（Codex）")
    return 0


def cmd_seed_bootstrap(_: argparse.Namespace) -> int:
    """首批组织任务。"""
    seeds = [
        {
            "title": "维护 knowledge 组织记忆（首周）",
            "kind": "knowledge",
            "owner": "chatgpt",
            "goal": "补全 inventory/purchase/sales/permission/api/cutover；每周对照手册纠偏；写 memory 短摘要。",
            "priority": "P0",
            "by": "dispatcher",
        },
        {
            "title": "审计单据编号进详情 + 订单详情页",
            "kind": "review",
            "owner": "chatgpt",
            "goal": "对照管家婆截图审计 Cursor 已落的单据编号蓝链与订单详情布局；写 reviews；缺口回 knowledge/purchase.md。",
            "priority": "P0",
            "by": "dispatcher",
        },
        {
            "title": "停租真人试用周跟踪一页纸",
            "kind": "docs",
            "owner": "chatgpt",
            "goal": "基于 CUTOVER_LIVE_WEEK 与 capability 真相，维护老板可懂进度；产出 docs/CHATGPT_BOSS_BRIEF_*.md。",
            "priority": "P1",
            "by": "dispatcher",
        },
        {
            "title": "cutover_forward 日检 + 冒烟回归",
            "kind": "test",
            "owner": "codex",
            "goal": "跑 bash scripts/cutover_forward.sh 与 pytest；红则开 bug 任务给 Cursor。",
            "priority": "P1",
            "by": "dispatcher",
        },
        {
            "title": "UI 无感切换剩余差距（P1 列表）",
            "kind": "code",
            "owner": "cursor",
            "goal": "按 GJP_PARITY_GAP_AUDIT 与管家婆对拍，继续抹平按钮/布局差异；读 knowledge 后再改。",
            "priority": "P1",
            "by": "dispatcher",
        },
    ]
    for s in seeds:
        ns = argparse.Namespace(
            id=None,
            title=s["title"],
            kind=s["kind"],
            owner=s["owner"],
            by=s["by"],
            goal=s["goal"],
            priority=s["priority"],
        )
        cmd_new(ns)
    # 把 knowledge / review 类直接推到 claimed 或 review 视 kind
    print("bootstrap tasks created")
    return 0


def cmd_board(_: argparse.Namespace) -> int:
    """工程一眼板（Replace Ready / Smoke / Tasks / Risks / Commits）。"""
    _ensure_dirs()
    _write_board()
    print((CENTER / "BOARD.md").read_text(encoding="utf-8"))
    return 0


def cmd_review(_: argparse.Namespace) -> int:
    """列出待审任务 + reviews 目录。"""
    _ensure_dirs()
    waiting = sorted((TASKS / "review").glob("TASK-*.md"))
    print(f"## Review Waiting ({len(waiting)})\n")
    for p in waiting:
        meta = _parse_front(p.read_text(encoding="utf-8"))
        print(f"- `{p.name}` · {meta.get('title') or p.stem} · owner={meta.get('owner')}")
    revs = sorted((CENTER / "reviews").glob("*.md"))
    print(f"\n## reviews/ ({len(revs)})\n")
    for p in revs:
        print(f"- `{p.name}`")
    return 0


def cmd_memory(_: argparse.Namespace) -> int:
    path = CENTER / "memory" / "INDEX.md"
    if not path.is_file():
        path.write_text(f"# Memory\n\n## {_day()}\n\n- （空）\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
    return 0


def cmd_risk(_: argparse.Namespace) -> int:
    path = CENTER / "risk" / "RISK_REGISTER.md"
    if not path.is_file():
        print("missing risk/RISK_REGISTER.md")
        return 1
    print(path.read_text(encoding="utf-8"))
    return 0


def cmd_from_git_diff(args: argparse.Namespace) -> int:
    """post-commit 用：把最近 diff 写成待审。"""
    _ensure_dirs()
    tid = _next_id()
    diff = args.diff_file
    diff_text = Path(diff).read_text(encoding="utf-8", errors="replace")[:12000] if diff else "(no diff file)"
    title = args.title or "git commit 自动送审"
    body = f"""---
id: {tid}
title: {title}
status: review
kind: review
owner: chatgpt
created_by: git-hook
created_at: {_day()}
priority: P2
depends_on: []
knowledge: []
---

## 目标

自动送审最近提交。ChatGPT 请审计后 `review-done`。

## Diff

```
{diff_text}
```

## 施工日志

- {_now()} git post-commit 生成

## Review

## Test log
"""
    path = TASKS / "review" / f"{tid}.md"
    path.write_text(body, encoding="utf-8")
    _write_board()
    pending = CENTER / "reviews" / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    (pending / f"{tid}_request.md").write_text(
        f"# Review request {tid}\n\n见 `ai-center/tasks/review/{tid}.md`\n",
        encoding="utf-8",
    )
    _notify("chatgpt", f"git-{tid.lower()}", f"# Git 自动送审 {tid}\n\n`ai-center/tasks/review/{tid}.md`\n")
    print(f"review task {path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="AI Center Dispatcher")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="打印看板")
    p_new = sub.add_parser("new", help="建任务")
    p_new.add_argument("--title", required=True)
    p_new.add_argument("--kind", default="code")
    p_new.add_argument("--owner", default="")
    p_new.add_argument("--by", default="dispatcher")
    p_new.add_argument("--goal", default="")
    p_new.add_argument("--priority", default="P1")
    p_new.add_argument("--id", default="")

    p_claim = sub.add_parser("claim", help="认领")
    p_claim.add_argument("task")
    p_claim.add_argument("--agent", required=True)

    p_fin = sub.add_parser("finish", help="施工完成→送审")
    p_fin.add_argument("task")
    p_fin.add_argument("--agent", required=True)

    p_rev = sub.add_parser("review-done", help="审计完成")
    p_rev.add_argument("task")
    p_rev.add_argument("--agent", default="chatgpt")
    p_rev.add_argument("--verdict", default="pass", choices=["pass", "revise", "block"])
    p_rev.add_argument("--note", default="")

    p_test = sub.add_parser("test-done", help="测试完成→归档")
    p_test.add_argument("task")
    p_test.add_argument("--agent", default="codex")

    sub.add_parser("suggest", help="建议分配")
    sub.add_parser("seed-bootstrap", help="首批组织任务")
    sub.add_parser("board", help="刷新并打印工程一眼板 BOARD.md（禁止手改）")
    sub.add_parser("review", help="列出 Review Waiting + reviews/")
    sub.add_parser("memory", help="打印 memory/INDEX.md")
    sub.add_parser("risk", help="打印 risk/RISK_REGISTER.md")
    sub.add_parser("sync", help="同步 runtime/*.json（机器可读组织层）")

    p_ctx = sub.add_parser("context", help="AI Context Engine（启动第一调用）")
    p_ctx.add_argument("--agent", default="", help="cursor|codex|chatgpt|…")

    p_guard = sub.add_parser("guard", help="Architecture Guard（违反则 exit 2）")
    p_guard.add_argument("--files", default="", help="逗号分隔相对路径；空=读 git diff")

    p_graph = sub.add_parser("graph", help="Knowledge graph 搜索")
    p_graph.add_argument("--topic", required=True)

    p_impact = sub.add_parser("impact", help="Dependency impact 查询")
    p_impact.add_argument("--of", required=True, help="文件或节点 id")

    sub.add_parser("brain", help="Project Brain（AI 启动第一步）")
    p_ent = sub.add_parser("entity", help="按 slug/uuid 查 Knowledge Entity")
    p_ent.add_argument("--id", required=True)

    p_sem = sub.add_parser("semantic-review", help="Semantic Review（非 Diff）")
    p_sem.add_argument("--files", default="")
    p_sem.add_argument("--agent", default="cursor")

    p_is = sub.add_parser("impact-score", help="CHANGE IMPACT SCORE")
    p_is.add_argument("--files", default="")

    p_tl = sub.add_parser("timeline", help="AI Timeline")
    p_tl.add_argument("--limit", default="40")
    p_tl.add_argument("--note", default="")
    p_tl.add_argument("--agent", default="system")
    p_tl.add_argument("--action", default="note")
    p_tl.add_argument("--entity", default="")

    sub.add_parser("product", help="Productization 快照（product/）")
    p_feat = sub.add_parser("feature", help="Feature Registry 查询")
    p_feat.add_argument("--id", default="")
    sub.add_parser("roi", help="Customer Zero · AI ROI Dashboard 指标")
    sub.add_parser("customer-zero", help="Customer Zero 汇总（同 roi）")
    sub.add_parser("replace", help="管家婆替代率 · Replace Checklist（老板主 KPI）")
    p_wt = sub.add_parser("wartime", help="AI 战时生产线 · Q3 Customer Zero")
    p_wt.add_argument("--idle-check", action="store_true", help="Rule-002 空闲检查")
    p_wt.add_argument("--auto-claim", action="store_true", help="空闲时自动领取 backlog")
    p_wt.add_argument("--next", action="store_true", help="查看某工位下一待办")
    p_wt.add_argument("--claim", default="", help="领取 backlog id，如 CZ-B-001")
    p_wt.add_argument("--agent", default="cursor", help="工位 id")
    p_wt.add_argument("--ensure-daily", action="store_true", help="创建当日日报 stub")
    p_wt.add_argument("--hardware", action="store_true", help="本机硬件车道开机（Marvis/Ollama）")
    p_fac = sub.add_parser("factory", help="AI 算力工厂 · Hardware Daily / AIOps")
    p_fac.add_argument("--hardware-report", action="store_true", help="生成 Hardware Daily Report")
    p_fac.add_argument("--collect-logs", action="store_true", help="汇总日志中心")
    p_fac.add_argument("--benchmark", action="store_true", help="写当日 Benchmark stub")
    p_fac.add_argument("--aiops", action="store_true", help="只输出 AIOps 四指标")
    p_grp = sub.add_parser("group", help="集团经营 Group Business Engine")
    p_grp.add_argument("--route-customer", default="", help="主体路由预览：客户名")
    p_grp.add_argument("--proposed", default="", help="拟选 legal_entity_id")

    p_gd = sub.add_parser("from-git-diff", help="从 diff 文件建送审任务")
    p_gd.add_argument("--diff-file", default="")
    p_gd.add_argument("--title", default="")

    args = ap.parse_args()
    handlers = {
        "status": cmd_status,
        "new": cmd_new,
        "claim": cmd_claim,
        "finish": cmd_finish,
        "review-done": cmd_review_done,
        "test-done": cmd_test_done,
        "suggest": cmd_suggest,
        "seed-bootstrap": cmd_seed_bootstrap,
        "from-git-diff": cmd_from_git_diff,
        "board": cmd_board,
        "review": cmd_review,
        "memory": cmd_memory,
        "risk": cmd_risk,
        "sync": cmd_sync,
        "context": cmd_context,
        "guard": cmd_guard,
        "graph": cmd_graph,
        "impact": cmd_impact,
        "brain": cmd_brain,
        "entity": cmd_entity,
        "semantic-review": cmd_semantic_review,
        "impact-score": cmd_impact_score,
        "timeline": cmd_timeline,
        "product": cmd_product,
        "feature": cmd_feature,
        "roi": cmd_roi,
        "customer-zero": cmd_customer_zero,
        "replace": cmd_replace,
        "wartime": cmd_wartime,
        "factory": cmd_factory,
        "group": cmd_group,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
