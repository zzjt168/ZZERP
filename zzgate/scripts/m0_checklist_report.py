#!/usr/bin/env python3
"""输出 M0 勘查 10 项勾选报告。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.services.m0_checklist import (  # noqa: E402
    build_m0_checklist_report,
    report_to_json,
    report_to_markdown,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate M0 onboarding checklist")
    parser.add_argument("--tenant", default="demo-tenant")
    parser.add_argument(
        "--checked",
        default="",
        help="comma-separated item ids already done, e.g. m0-01,m0-02",
    )
    parser.add_argument(
        "--input",
        default="",
        help="JSON file: {checked_ids:[], notes:{}, checked_map:{}}",
    )
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)

    checked_ids: list[str] = []
    notes: dict[str, str] = {}
    checked_map: dict[str, bool] | None = None
    if args.input:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        checked_ids = list(payload.get("checked_ids") or [])
        notes = dict(payload.get("notes") or {})
        if "checked_map" in payload and payload["checked_map"] is not None:
            checked_map = {str(k): bool(v) for k, v in payload["checked_map"].items()}
    if args.checked.strip():
        checked_ids.extend(x.strip() for x in args.checked.split(",") if x.strip())

    report = build_m0_checklist_report(
        tenant_code=args.tenant,
        checked_ids=checked_ids,
        notes=notes,
        checked_map=checked_map,
    )
    text = report_to_markdown(report) if args.format == "markdown" else report_to_json(report)
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
