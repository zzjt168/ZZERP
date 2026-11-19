#!/usr/bin/env python3
"""导出 OpenAPI JSON 到 publish/openapi.json（必做包 I）。

用法：
  python scripts/export_openapi.py
  python scripts/export_openapi.py --out publish/openapi.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from zzgate.services.openapi_export import export_openapi_json  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export ZZGate OpenAPI JSON")
    parser.add_argument(
        "--out",
        default=str(ROOT / "publish" / "openapi.json"),
        help="output path (default publish/openapi.json)",
    )
    args = parser.parse_args(argv)
    path = export_openapi_json(args.out)
    print(f"wrote {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
