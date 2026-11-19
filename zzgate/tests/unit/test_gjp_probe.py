"""GjpProbe against mock schema."""

from __future__ import annotations

import json
from pathlib import Path

from zzgate.adapters.gjp_probe import GjpProbe, main

ROOT = Path(__file__).resolve().parents[2]
MOCK = ROOT / "examples" / "gjp_mock_schema.json"


def test_probe_mock_tables() -> None:
    report = GjpProbe.from_json_file(MOCK).probe()
    assert report.adapter_hint == "gjp"
    names = [t.table_name for t in report.tables]
    assert names == ["Btype", "DlySale", "Ptype"]
    ptype = next(t for t in report.tables if t.table_name == "Ptype")
    assert ptype.row_count == 120
    col_names = [c.name for c in ptype.columns]
    assert "typeid" in col_names
    assert "fullname" in col_names


def test_probe_text_and_json() -> None:
    report = GjpProbe.from_json_file(MOCK).probe()
    text = report.to_text()
    assert "Ptype" in text
    assert "rows=120" in text
    payload = report.to_dict()
    assert payload["tables"][0]["table_name"]


def test_cli_json(capsys) -> None:
    rc = main(["--mock", str(MOCK), "--format", "json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["source"] == "mock-gjp-sample"
    assert len(out["tables"]) == 3
