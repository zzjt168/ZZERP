"""ZZGate CLI — 数据健康 / 演示包 / 每日同步 / 包 F 交付运维。

用法：
  python -m zzgate.cli data-health --format json
  python -m zzgate.cli seed-demo --out examples/demo_tenant_pack.json
  python -m zzgate.cli sync-once --config config/settings.example.yaml
  python -m zzgate.cli sync-status --config config/settings.example.yaml
  python -m zzgate.cli mapping-wizard --probe examples/gjp_mock_schema.json \\
      --mapping config/mapping.gjp.aligned.example.yaml
  python -m zzgate.cli backup-drill --dry-run
  python -m zzgate.cli m0-checklist --format markdown
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from zzgate.services.backup_drill import run_backup_restore_drill
from zzgate.services.data_health import (
    assert_report_desensitized,
    build_data_health_report,
    report_to_json,
    report_to_markdown,
)
from zzgate.services.demo_tenant import build_demo_pack, write_demo_pack
from zzgate.services.m0_checklist import (
    build_m0_checklist_report,
    report_to_json as m0_to_json,
    report_to_markdown as m0_to_markdown,
)
from zzgate.services.mapping_wizard import run_mapping_wizard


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


def _cmd_mapping_wizard(args: argparse.Namespace) -> int:
    report = run_mapping_wizard(
        mapping_path=args.mapping,
        probe_path=args.probe,
    )
    if args.format == "text":
        text = report.to_text()
    else:
        text = json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_backup_drill(args: argparse.Namespace) -> int:
    dry_run = not args.live
    report = run_backup_restore_drill(dry_run=dry_run, backup_dir=args.dir)
    text = report.to_json() if args.format == "json" else report.to_text()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


def _cmd_m0_checklist(args: argparse.Namespace) -> int:
    checked_ids: list[str] = []
    notes: dict[str, str] = {}
    checked_map: dict[str, bool] | None = None
    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        checked_ids = list(payload.get("checked_ids") or [])
        notes = dict(payload.get("notes") or {})
        if payload.get("checked_map") is not None:
            checked_map = {str(k): bool(v) for k, v in payload["checked_map"].items()}
    if args.checked.strip():
        checked_ids.extend(x.strip() for x in args.checked.split(",") if x.strip())
    report = build_m0_checklist_report(
        tenant_code=args.tenant,
        checked_ids=checked_ids,
        notes=notes,
        checked_map=checked_map,
    )
    text = m0_to_markdown(report) if args.format == "markdown" else m0_to_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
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

    p_map = sub.add_parser(
        "mapping-wizard",
        help="管家婆字段映射向导：探测报告 → 映射校验",
    )
    p_map.add_argument("--probe", required=True, help="GjpProbe mock schema JSON")
    p_map.add_argument("--mapping", required=True, help="mapping YAML")
    p_map.add_argument("--format", choices=("json", "text"), default="text")
    p_map.add_argument("--out", default="", help="写入文件；默认 stdout")
    p_map.set_defaults(func=_cmd_mapping_wizard)

    p_drill = sub.add_parser("backup-drill", help="备份恢复一键演练（默认 dry-run）")
    p_drill.add_argument("--dir", default="var/backup_drill")
    p_drill.add_argument("--live", action="store_true", help="尝试 live dump（需 ZZ_DB_URL）")
    p_drill.add_argument("--format", choices=("json", "text"), default="text")
    p_drill.add_argument("--out", default="")
    p_drill.set_defaults(func=_cmd_backup_drill)

    p_m0 = sub.add_parser("m0-checklist", help="客户接入 M0 勘查 10 项勾选报告")
    p_m0.add_argument("--tenant", default="demo-tenant")
    p_m0.add_argument("--checked", default="", help="逗号分隔已勾选 id")
    p_m0.add_argument("--input", default="", help="JSON 勾选输入")
    p_m0.add_argument("--format", choices=("json", "markdown"), default="markdown")
    p_m0.add_argument("--out", default="")
    p_m0.set_defaults(func=_cmd_m0_checklist)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
