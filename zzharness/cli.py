"""ZZHarness 统一命令行入口 — 任何 AI 工具/脚本都通过这里使用同一套运行管理机制。

用法：
  python3 -m zzharness health [--json]
  python3 -m zzharness watchdog [--once]
  python3 -m zzharness guard [--stop] [--json]
  python3 -m zzharness panel [--port 18081]
  python3 -m zzharness service install|uninstall|status
  python3 -m zzharness task list|show|save|state
  python3 -m zzharness lock list|acquire|release
  python3 -m zzharness worker register|heartbeat|list|prune
  python3 -m zzharness init
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config


def _cmd_health(a) -> int:
    from . import health

    result = health.run_health(write=True)
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(health.format_status(result))
        print(f"  → {config.status_file()}")
    return 0 if result["overall"] == "ok" else (2 if result["overall"] == "down" else 1)


def _cmd_watchdog(a) -> int:
    from . import watchdog

    return watchdog.run_once()


def _cmd_guard(a) -> int:
    from . import guard

    report = guard.inspect()
    if a.stop:
        stopped = guard.stop_extras(report)
        report["stopped"] = stopped
        if not a.json:
            for pid in stopped:
                print(f"已停止 pid={pid}")
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(guard.format_report(report))
    return 0 if report["ok"] else 1


def _cmd_panel(a) -> int:
    from . import panel

    panel.serve(getattr(a, "port", None))
    return 0


def _cmd_service(a) -> int:
    from . import service

    return {"install": service.install, "uninstall": service.uninstall,
            "status": service.status}[a.action]()


def _cmd_task(a) -> int:
    from . import tasks

    if a.action == "list":
        rows = tasks.list_tasks()
        if not rows:
            print("（无任务）")
            return 0
        for t in rows:
            print(f"{t.get('state', ''):<6} {t.get('task_id', ''):<24} "
                  f"{t.get('updated_at', '')}  {(t.get('goal') or '')[:44]}")
        return 0
    if a.action == "show":
        p = tasks.task_path(a.task_id)
        if not p.exists():
            print(f"任务不存在: {p}", file=sys.stderr)
            return 1
        print(p.read_text())
        return 0
    if a.action == "save":
        t = tasks.load_task(a.task_id)
        tasks.record_save(
            t, goal=a.goal, done=a.done, files=a.file, commit=a.commit,
            test=a.test, todo=a.todo, next_step=a.next, blocker=a.blocker,
        )
        if a.state:
            try:
                tasks.set_state(t, a.state, actor=config.actor(),
                                evidence=a.evidence, reason=a.reason or "",
                                force=a.force)
            except tasks.GateError as e:
                print(f"❌ {e}", file=sys.stderr)
                return 2
        p = tasks.save_task(t)
        print(f"✅ 任务已保存: {p}")
        print(f"   状态={t['state']}  目标={t['goal'] or '(未设置)'}")
        print(f"   下一步={t['next_step'] or '(未设置)'}")
        return 0
    if a.action == "state":
        t = tasks.load_task(a.task_id)
        try:
            tasks.set_state(t, a.state, actor=config.actor(), evidence=a.evidence,
                            reason=a.reason or "", force=a.force)
        except tasks.GateError as e:
            print(f"❌ {e}", file=sys.stderr)
            return 2
        tasks.save_task(t)
        print(f"✅ {a.task_id} → {a.state}")
        return 0
    return 2


def _cmd_lock(a) -> int:
    from . import locks

    if a.action == "list":
        rows = locks.list_locks()
        if not rows:
            print("（无锁）")
            return 0
        for l in rows:
            print(f"{l.get('name', ''):<18} owner={l.get('owner')} pid={l.get('pid')} "
                  f"stale={l.get('stale')} age={l.get('age_s')}s")
        return 0
    if a.action == "acquire":
        try:
            info = locks.acquire(a.name, a.owner or config.actor(), ttl=a.ttl,
                                 watch_pid=a.watch_pid)
        except RuntimeError as e:
            print(f"❌ {e}", file=sys.stderr)
            return 1
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if a.action == "release":
        try:
            ok = locks.release(a.name, a.owner or config.actor(), force=a.force)
        except PermissionError as e:
            print(f"❌ {e}", file=sys.stderr)
            return 1
        print("✅ 已释放" if ok else "（锁不存在）")
        return 0
    return 2


def _cmd_worker(a) -> int:
    from . import workers

    if a.action == "register":
        info = workers.register(a.agent or config.actor(), a.name, a.task or "")
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if a.action == "heartbeat":
        info = workers.heartbeat(a.worker_id)
        if not info:
            print("会话不存在", file=sys.stderr)
            return 1
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if a.action == "list":
        for w in workers.list_workers():
            flag = " (过期)" if w.get("stale") else ""
            print(f"{w['id']:<28} task={w.get('task_id') or '-':<18} "
                  f"seen={w.get('last_seen')}{flag}")
        return 0
    if a.action == "prune":
        print(f"已清理 {workers.prune()} 个过期会话")
        return 0
    return 2


def _cmd_init(a) -> int:
    from . import providers

    created = providers.save_default_providers(force=a.force)
    print(f"providers.json: {'已写入' if created else '已存在（未覆盖）'} → {config.providers_file()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="zzharness", description="ZZHarness AI 运行管理基础设施")
    sub = ap.add_subparsers(dest="cmd", required=True)

    h = sub.add_parser("health", help="真实健康检查")
    h.add_argument("--json", action="store_true")
    h.set_defaults(func=_cmd_health)

    w = sub.add_parser("watchdog", help="运行一次守护检查")
    w.add_argument("--once", action="store_true")
    w.set_defaults(func=_cmd_watchdog)

    g = sub.add_parser("guard", help="模型驻留守卫")
    g.add_argument("--stop", action="store_true")
    g.add_argument("--json", action="store_true")
    g.set_defaults(func=_cmd_guard)

    p = sub.add_parser("panel", help="启动状态面板")
    p.add_argument("--port", type=int, default=None)
    p.set_defaults(func=_cmd_panel)

    s = sub.add_parser("service", help="launchd 服务管理")
    s.add_argument("action", choices=["install", "uninstall", "status"])
    s.set_defaults(func=_cmd_service)

    t = sub.add_parser("task", help="任务登记与状态机")
    tsub = t.add_subparsers(dest="action", required=True)
    tlist = tsub.add_parser("list")
    tlist.set_defaults(func=_cmd_task)
    tshow = tsub.add_parser("show")
    tshow.add_argument("task_id")
    tshow.set_defaults(func=_cmd_task)
    tsave = tsub.add_parser("save")
    tsave.add_argument("task_id")
    tsave.add_argument("--goal")
    tsave.add_argument("--done", action="append")
    tsave.add_argument("--file", "--files", dest="file", action="append")
    tsave.add_argument("--commit", action="append")
    tsave.add_argument("--test", action="append")
    tsave.add_argument("--todo", action="append")
    tsave.add_argument("--next", dest="next")
    tsave.add_argument("--blocker", action="append")
    tsave.add_argument("--state")
    tsave.add_argument("--evidence")
    tsave.add_argument("--reason")
    tsave.add_argument("--force", action="store_true")
    tsave.set_defaults(func=_cmd_task)
    tstate = tsub.add_parser("state")
    tstate.add_argument("task_id")
    tstate.add_argument("state")
    tstate.add_argument("--evidence")
    tstate.add_argument("--reason")
    tstate.add_argument("--force", action="store_true")
    tstate.set_defaults(func=_cmd_task)

    l = sub.add_parser("lock", help="跨进程互斥锁")
    lsub = l.add_subparsers(dest="action", required=True)
    llist = lsub.add_parser("list")
    llist.set_defaults(func=_cmd_lock)
    lacc = lsub.add_parser("acquire")
    lacc.add_argument("name")
    lacc.add_argument("--owner")
    lacc.add_argument("--ttl", type=float)
    lacc.add_argument("--watch-pid", action="store_true",
                      help="持有进程退出即视为过期（用于长驻 AI 会话）")
    lacc.set_defaults(func=_cmd_lock)
    lrel = lsub.add_parser("release")
    lrel.add_argument("name")
    lrel.add_argument("--owner")
    lrel.add_argument("--force", action="store_true")
    lrel.set_defaults(func=_cmd_lock)

    wk = sub.add_parser("worker", help="AI 会话登记")
    wksub = wk.add_subparsers(dest="action", required=True)
    wkreg = wksub.add_parser("register")
    wkreg.add_argument("--agent")
    wkreg.add_argument("--name", default="")
    wkreg.add_argument("--task", default="")
    wkreg.set_defaults(func=_cmd_worker)
    wkhb = wksub.add_parser("heartbeat")
    wkhb.add_argument("worker_id")
    wkhb.set_defaults(func=_cmd_worker)
    wklist = wksub.add_parser("list")
    wklist.set_defaults(func=_cmd_worker)
    wkprune = wksub.add_parser("prune")
    wkprune.set_defaults(func=_cmd_worker)

    i = sub.add_parser("init", help="写入默认 providers.json")
    i.add_argument("--force", action="store_true")
    i.set_defaults(func=_cmd_init)

    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
