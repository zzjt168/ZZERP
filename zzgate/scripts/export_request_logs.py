#!/usr/bin/env python3
"""按 request_id 导出结构化请求日志（包 L）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["export-request-logs", *sys.argv[1:]]))
