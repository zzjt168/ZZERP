#!/usr/bin/env python3
"""同步健康日报 + 一键补跑入口（包 AH · 精髓 #4）。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["sync-health-daily", *sys.argv[1:]]))
