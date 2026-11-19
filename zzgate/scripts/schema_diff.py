#!/usr/bin/env python3
"""字段口径 meta/schema 版本对比（包 L）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["schema-diff", *sys.argv[1:]]))
