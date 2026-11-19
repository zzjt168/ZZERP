#!/usr/bin/env python3
"""降级只读缓存演示入口（包 M）。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["readonly-cache", *sys.argv[1:]]))
