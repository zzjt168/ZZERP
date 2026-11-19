#!/usr/bin/env python3
"""演示租户一键刷新种子（包 X；只写演示库）。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from zzgate.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main(["refresh-demo-seed", *sys.argv[1:]]))
