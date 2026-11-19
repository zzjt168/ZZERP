#!/usr/bin/env python3
"""死信聚合 → 同步失败摘要工单（包 L）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["sync-failure-ticket", *sys.argv[1:]]))
