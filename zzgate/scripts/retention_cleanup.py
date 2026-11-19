#!/usr/bin/env python3
"""审计/死信保留期清理入口（包 H；默认 dry-run）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "src"
if str(src) not in sys.path:
    sys.path.insert(0, str(src))

from zzgate.services.retention_cleanup import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
