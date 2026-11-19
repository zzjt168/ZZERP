#!/usr/bin/env python3
"""备份恢复一键演练入口（默认 dry-run，可测、无真实密钥）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running without install: add src/
_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.services.backup_drill import run_backup_restore_drill  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ZZGate backup/restore drill")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="plan only (default)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="attempt live pg_dump skeleton (needs ZZ_DB_URL + pg_dump)",
    )
    parser.add_argument(
        "--dir",
        default="var/backup_drill",
        help="working directory for markers / dump",
    )
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--out", default="", help="write report to file")
    args = parser.parse_args(argv)

    dry_run = not args.live
    report = run_backup_restore_drill(dry_run=dry_run, backup_dir=args.dir)
    text = report.to_json() if args.format == "json" else report.to_text()
    if args.out:
        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
