#!/usr/bin/env python3
"""兼容入口 — 委托 `python3 -m zzharness status`（模块实现见 zzharness/panel.py）。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# 旧脚本仅作为服务入口；主实现已迁移到 zzharness.panel
raise SystemExit(
    subprocess.call([sys.executable, "-m", "zzharness", "panel", *sys.argv[1:]], cwd=ROOT)
)
