"""ZZHarness 系统服务管理 — macOS launchd。

管理的服务：
  com.zz.harness.watchdog   每 60s 执行 `python -m zzharness watchdog --once`
  com.zz.harness.panel      KeepAlive `python -m zzharness panel`

不接管推理服务本身（如 local.qwen3.coder.omlx），只读取其状态并在不可达时 kickstart。

用法：
  python3 -m zzharness service install
  python3 -m zzharness service uninstall
  python3 -m zzharness service status
"""
from __future__ import annotations

import os
import platform
import plistlib
import subprocess
import sys
from pathlib import Path

from . import config

UID = os.getuid()
PYTHON = sys.executable
REPO = str(config.REPO_ROOT)

SERVICES = {
    "com.zz.harness.watchdog": {
        "args": ["-m", "zzharness", "watchdog", "--once"],
        "keepalive": False,
        "interval": 60,
        "out": "watchdog.launchd.out",
        "err": "watchdog.launchd.err",
    },
    "com.zz.harness.panel": {
        "args": ["-m", "zzharness", "panel"],
        "keepalive": True,
        "interval": None,
        "out": "panel.launchd.out",
        "err": "panel.launchd.err",
    },
}


def plist_dict(label: str) -> dict:
    spec = SERVICES[label]
    d = {
        "Label": label,
        "ProgramArguments": [PYTHON, *spec["args"]],
        "WorkingDirectory": REPO,
        "RunAtLoad": True,
        "StandardOutPath": str(config.data_dir() / spec["out"]),
        "StandardErrorPath": str(config.data_dir() / spec["err"]),
        "EnvironmentVariables": {
            "HOME": str(Path.home()),
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "PYTHONPATH": REPO,
        },
        "ProcessType": "Background",
    }
    if spec["keepalive"]:
        d["KeepAlive"] = True
        d["ThrottleInterval"] = 30
    if spec["interval"]:
        d["StartInterval"] = int(spec["interval"])
    return d


def _plist_path(label: str) -> Path:
    return config.launch_agents_dir() / f"{label}.plist"


def install() -> int:
    if platform.system() != "Darwin":
        print("仅 macOS launchd 支持此命令", file=sys.stderr)
        return 2
    config.launch_agents_dir().mkdir(parents=True, exist_ok=True)
    rc = 0
    for label in SERVICES:
        p = _plist_path(label)
        if p.exists():
            bak = p.with_suffix(f".plist.bak.{__import__('time').strftime('%Y%m%d-%H%M%S')}")
            p.rename(bak)
        p.write_bytes(plistlib.dumps(plist_dict(label), fmt=plistlib.FMT_XML))
        subprocess.run(["launchctl", "bootout", f"gui/{UID}/{label}"],
                       capture_output=True)
        r = subprocess.run(["launchctl", "bootstrap", f"gui/{UID}", str(p)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"❌ {label} 加载失败: {r.stderr.strip()}", file=sys.stderr)
            rc = 1
        else:
            print(f"✅ {label} 已加载")
    return rc


def uninstall() -> int:
    rc = 0
    for label in SERVICES:
        r = subprocess.run(["launchctl", "bootout", f"gui/{UID}/{label}"],
                           capture_output=True, text=True)
        if r.returncode != 0 and "Could not find" not in r.stderr:
            print(f"⚠️ {label} bootout: {r.stderr.strip()}", file=sys.stderr)
        p = _plist_path(label)
        if p.exists():
            p.unlink()
        print(f"✅ {label} 已卸载")
    return rc


def status() -> int:
    rc = 0
    for label in SERVICES:
        loaded = False
        detail = ""
        try:
            txt = subprocess.check_output(
                ["launchctl", "print", f"gui/{UID}/{label}"],
                text=True, stderr=subprocess.DEVNULL,
            )
            loaded = True
            lines = [ln.strip() for ln in txt.splitlines()
                     if ln.strip().startswith(("state =", "pid =", "runs ="))]
            detail = "  ".join(lines[:3])
        except Exception:  # noqa: BLE001
            rc = 1
        mark = "✅" if loaded else "❌"
        print(f"{mark} {label}  {detail}")
    return rc


def reload_service(label: str) -> int:
    p = _plist_path(label)
    if not p.exists():
        print(f"plist 不存在: {p}", file=sys.stderr)
        return 1
    subprocess.run(["launchctl", "bootout", f"gui/{UID}/{label}"], capture_output=True)
    r = subprocess.run(["launchctl", "bootstrap", f"gui/{UID}", str(p)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip(), file=sys.stderr)
        return 1
    print(f"✅ {label} 已重载")
    return 0
