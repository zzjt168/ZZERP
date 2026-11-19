#!/usr/bin/env python3
"""发布检查清单（包 O）：pytest + 迁移 + OpenAPI 漂移。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["release-check", *sys.argv[1:]]))
