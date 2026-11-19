"""Demo tenant pack — fictional only."""

from __future__ import annotations

import json
from pathlib import Path

from zzgate.core.demo_credentials import DEMO_TENANT_CODE, DEMO_TENANT_ID
from zzgate.services.demo_tenant import (
    build_demo_pack,
    load_demo_pack,
    write_demo_pack,
)


def test_demo_pack_fictional_and_masked(tmp_path: Path) -> None:
    pack = build_demo_pack(include_quality_issues=True)
    assert pack.tenant_id == str(DEMO_TENANT_ID)
    assert pack.tenant_code == DEMO_TENANT_CODE
    assert pack.meta.get("fictional") is True
    for partner in pack.partners:
        phone = partner.get("phone_masked") or ""
        assert "****" in phone or phone == ""
        assert "13800138000" not in phone
    out = write_demo_pack(tmp_path / "demo.json", pack)
    loaded = load_demo_pack(out)
    assert loaded.tenant_code == DEMO_TENANT_CODE
    raw = json.loads(out.read_text(encoding="utf-8"))
    blob = json.dumps(raw)
    assert "password" not in blob.lower()
    assert "graspishop" not in blob.lower()


def test_seed_script_via_cli(tmp_path: Path) -> None:
    from zzgate.cli import main

    out = tmp_path / "pack.json"
    assert main(["seed-demo", "--out", str(out)]) == 0
    assert out.is_file()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["tenant_code"] == DEMO_TENANT_CODE
    assert data["meta"]["fictional"] is True
