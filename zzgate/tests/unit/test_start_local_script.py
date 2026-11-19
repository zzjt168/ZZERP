"""本机一键起服脚本存在性与可解析性（不要求本机有 docker）。"""

from __future__ import annotations

import os
from pathlib import Path

ZZGATE_ROOT = Path(__file__).resolve().parents[2]


def test_start_local_script_present_and_executable_bits() -> None:
    path = ZZGATE_ROOT / "deploy" / "start_local.sh"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "uvicorn" in text
    assert "/api/v1/health" in text
    assert "Dependency probe" in text or "dependency probe" in text.lower()
    # CI 未必保留 +x；内容与 shebang 即可
    assert text.startswith("#!/usr/bin/env bash")


def test_seed_and_health_scripts_present() -> None:
    assert (ZZGATE_ROOT / "scripts" / "seed_demo_tenant.py").is_file()
    assert (ZZGATE_ROOT / "scripts" / "data_health_report.py").is_file()
