"""ZZGate CLI — 数据健康报告 / 演示样例包。

用法：
  python -m zzgate.cli data-health --format json
  python -m zzgate.cli data-health --format markdown
  python -m zzgate.cli seed-demo --out examples/demo_tenant_pack.json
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

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
