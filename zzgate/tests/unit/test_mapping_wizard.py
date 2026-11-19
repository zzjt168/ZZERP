"""管家婆字段映射向导：探测 → 校验。"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from zzgate.api.app import create_app
from zzgate.api.auth import (
    DEMO_API_KEY,
    DEMO_API_SECRET,
    build_canonical,
    clear_nonce_cache,
    sign_canonical,
)
from zzgate.cli import main as cli_main
from zzgate.services.mapping_wizard import run_mapping_wizard

ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "examples" / "gjp_mock_schema.json"
ALIGNED = ROOT / "config" / "mapping.gjp.aligned.example.yaml"
GAPPED = ROOT / "config" / "mapping.gjp.example.yaml"


def setup_function() -> None:
    clear_nonce_cache()


def test_aligned_mapping_passes() -> None:
    report = run_mapping_wizard(mapping_path=ALIGNED, probe_path=PROBE)
    assert report.ok is True
    assert report.as_dict()["error_count"] == 0
    assert report.checked_fields >= 3


def test_gapped_mapping_reports_unknown_columns() -> None:
    report = run_mapping_wizard(mapping_path=GAPPED, probe_path=PROBE)
    assert report.ok is False
    codes = {i.code for i in report.issues}
    assert "unknown_column" in codes


def test_cli_mapping_wizard_json(capsys, tmp_path: Path) -> None:
    out = tmp_path / "wizard.json"
    rc = cli_main(
        [
            "mapping-wizard",
            "--probe",
            str(PROBE),
            "--mapping",
            str(ALIGNED),
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["ok"] is True


def test_mapping_validate_api() -> None:
    client = TestClient(create_app())
    catalog = json.loads(PROBE.read_text(encoding="utf-8"))
    mapping = {
        "adapter_type": "gjp",
        "version": 1,
        "entities": {
            "md_product": {
                "source": "Ptype",
                "fields": {"sku_code": "usercode", "name": "fullname"},
            }
        },
    }
    body = json.dumps({"mapping": mapping, "probe_catalog": catalog}).encode()
    path = "/api/v1/ops/mapping/validate"
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canon = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method="POST",
        path_with_query=path,
        body=body,
    )
    headers = {
        "Api-Key": DEMO_API_KEY,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(DEMO_API_SECRET, canon),
        "Content-Type": "application/json",
    }
    resp = client.post(path, headers=headers, content=body)
    assert resp.status_code == 200
    assert resp.json()["data"]["ok"] is True
