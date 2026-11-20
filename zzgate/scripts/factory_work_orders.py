#!/usr/bin/env python3
"""工厂工序卡只读清单（包 AD）。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["factory-work-orders", *sys.argv[1:]]))
