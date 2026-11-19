#!/usr/bin/env python3
"""多环境配置档案（包 O）：dev/demo/prod。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["env-profile", *sys.argv[1:]]))
