#!/usr/bin/env python3
"""生成演示租户样例包（无真实客户信息）。

示例：
  python scripts/seed_demo_tenant.py
  python scripts/seed_demo_tenant.py --out examples/demo_tenant_pack.json --clean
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
    argv = ["seed-demo", *sys.argv[1:]]
    raise SystemExit(main(argv))
