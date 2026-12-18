#!/usr/bin/env python3
"""兼容入口 — 委托 `python3 -m zzharness health`。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
raise SystemExit(
    subprocess.call([sys.executable, "-m", "zzharness", "health", *sys.argv[1:]], cwd=ROOT)
)
