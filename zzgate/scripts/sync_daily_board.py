#!/usr/bin/env python3
"""17:30 日同步水位看板（包 X）。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["sync-daily-board", *sys.argv[1:]]))
