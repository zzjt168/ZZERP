#!/usr/bin/env python3
"""一键客户演示剧本（包 L）：演示租户 + 固定 5 步。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["demo-playbook", *sys.argv[1:]]))
