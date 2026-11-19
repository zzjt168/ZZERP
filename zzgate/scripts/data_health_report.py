#!/usr/bin/env python3
"""输出数据健康报告 JSON/Markdown（脱敏）。

示例：
  python scripts/data_health_report.py --format json
  python scripts/data_health_report.py --format markdown --out /tmp/health.md
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    argv = ["data-health", *sys.argv[1:]]
    raise SystemExit(main(argv))
