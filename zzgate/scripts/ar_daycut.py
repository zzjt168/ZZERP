#!/usr/bin/env python3
"""应收日切快照入口（包 J）。

用法：
  python scripts/ar_daycut.py freeze --as-of 2026-11-19
  python scripts/ar_daycut.py recall --as-of 2026-11-19
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["ar-daycut", *sys.argv[1:]]))
