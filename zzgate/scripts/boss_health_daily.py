#!/usr/bin/env python3
"""老板白话健康日报（包 O）：水位/缺号/死信 → 一段中文。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["boss-health-daily", *sys.argv[1:]]))
