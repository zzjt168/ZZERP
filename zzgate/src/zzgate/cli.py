"""ZZGate CLI — 数据健康 / 演示包 / 每日同步补跑与状态。

用法：
  python -m zzgate.cli data-health --format json
  python -m zzgate.cli seed-demo --out examples/demo_tenant_pack.json
  python -m zzgate.cli sync-once --config config/settings.example.yaml
  python -m zzgate.cli sync-status --config config/settings.example.yaml
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from zzgate.services.data_health import (
    assert_report_desensitized,
    build_data_health_report,
    report_to_json,
    report_to_markdown,
)
from zzgate.services.demo_tenant import build_demo_pack, write_demo_pack


def _cmd_data_health(args: argparse.Namespace) -> int:
    pack = build_demo_pack(include_quality_issues=not args.clean)
    report = build_data_health_report(
        tenant_code=pack.tenant_code,
        products=pack.products,
        partners=pack.partners,
        docs=pack.docs,
        lines=pack.lines,
        stock=pack.stock,
        dead_letters=pack.dead_letters,
        quality=pack.quality,
    )
    assert_report_desensitized(report)
    if args.format == "markdown":
        text = report_to_markdown(report)
    else:
        text = report_to_json(report)
    if args.out:
        Path(args.out).write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8")
    else:
        sys.stdout.write(text + ("" if text.endswith("\n") else "\n"))
    return 0


def _cmd_seed_demo(args: argparse.Namespace) -> int:
    pack = build_demo_pack(include_quality_issues=not args.clean)
    out = write_demo_pack(args.out, pack)
    summary = {
        "path": str(out),
        "tenant_code": pack.tenant_code,
        "tenant_id": pack.tenant_id,
        "counts": {
            "products": len(pack.products),
            "partners": len(pack.partners),
            "docs": len(pack.docs),
            "stock": len(pack.stock),
            "dead_letters": len(pack.dead_letters),
        },
        "fictional": True,
    }
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return 0


def _cmd_sync_once(args: argparse.Namespace) -> int:
    from zzgate.core.config import load_settings
    from zzgate.services.daily_sync import DailyDocSyncRunner

    settings = load_settings(yaml_path=args.config or None)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=not args.live)
    # 进程内 runner 的 sync_log 仅本次有效；状态查询同进程需复用
    result = runner.run(args.tenant or None, force=args.force)
    sys.stdout.write(json.dumps(result.as_dict(), ensure_ascii=False, indent=2) + "\n")
    # 附带今天状态（同 runner）
    status = runner.status_today(args.tenant or None)
    sys.stdout.write(json.dumps({"today": status}, ensure_ascii=False, indent=2) + "\n")
    if result.skipped:
        return 0
    return 0 if result.status in {"success", "partial"} else 1


def _cmd_sync_status(args: argparse.Namespace) -> int:
    from zzgate.core.config import load_settings
    from zzgate.services.daily_sync import DailyDocSyncRunner

    settings = load_settings(yaml_path=args.config or None)
    runner = DailyDocSyncRunner.from_settings(settings, use_mock=True)
    # 无持久化时仅能反映本进程；运维看 launchd 日志 + 将来 PG sync_log
    status = runner.status_today(args.tenant or None)
    status["note"] = (
        "memory sync_log is process-local; after launchd run check "
        "/tmp/zzgate_daily_sync.out and zz.sync_log when PG is wired"
    )
    status["schedule_cron"] = settings.sync.schedule_cron
    status["enabled"] = settings.sync.enabled
    sys.stdout.write(json.dumps(status, ensure_ascii=False, indent=2) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zzgate", description="ZZGate CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_health = sub.add_parser("data-health", help="输出租户数据健康报告（脱敏）")
    p_health.add_argument("--format", choices=("json", "markdown"), default="json")
    p_health.add_argument("--out", help="写入文件；默认 stdout")
    p_health.add_argument(
        "--clean",
        action="store_true",
        help="使用无故意质量问题的干净演示包",
    )
    p_health.set_defaults(func=_cmd_data_health)

    p_seed = sub.add_parser("seed-demo", help="生成演示租户样例包 JSON")
    p_seed.add_argument(
        "--out",
        default="examples/demo_tenant_pack.json",
        help="输出路径（默认 examples/demo_tenant_pack.json）",
    )
    p_seed.add_argument(
        "--clean",
        action="store_true",
        help="不植入空值/负库存/死信等演示问题",
    )
    p_seed.set_defaults(func=_cmd_seed_demo)

    p_sync = sub.add_parser(
        "sync-once",
        help="手动补跑每日单据同步（默认 mock 管家婆；旁路只读）",
    )
    p_sync.add_argument("--config", default="", help="settings YAML（无密钥）")
    p_sync.add_argument("--tenant", default="", help="tenant UUID；默认演示租户")
    p_sync.add_argument(
        "--force",
        action="store_true",
        help="忽略 sync.enabled=false",
    )
    p_sync.add_argument(
        "--live",
        action="store_true",
        help="使用环境变量 ZZ_GJP_DSN（禁止把 DSN 写入 YAML）",
    )
    p_sync.set_defaults(func=_cmd_sync_once)

    p_status = sub.add_parser(
        "sync-status",
        help="查看今天是否已同步成功（Asia/Shanghai 自然日）",
    )
    p_status.add_argument("--config", default="", help="settings YAML（无密钥）")
    p_status.add_argument("--tenant", default="", help="tenant UUID；默认演示租户")
    p_status.set_defaults(func=_cmd_sync_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
