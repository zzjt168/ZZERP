#!/usr/bin/env python3
"""兼容入口 — 委托 `python3 -m zzharness task`。

旧用法：
  checkpoint.py save TASK-001 --goal ... --done ... --file ... --state ...
  checkpoint.py list
  checkpoint.py show TASK-001
  checkpoint.py status TASK-001 待测试
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def call(args: list[str]) -> int:
    return subprocess.call([sys.executable, "-m", "zzharness", *args], cwd=ROOT)


def main(argv: list[str]) -> int:
    if not argv:
        return call(["task", "list"])
    cmd = argv[0]
    if cmd in ("save", "show"):
        return call(["task", cmd, *argv[1:]])
    if cmd == "list":
        return call(["task", "list"])
    if cmd == "status" and len(argv) >= 3:
        return call(["task", "state", argv[1], argv[2], *argv[3:]])
    return call(["task", *argv])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
