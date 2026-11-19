"""客户接入 M0 勘查 10 项勾选报告。"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

import pytest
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
from zzgate.services.m0_checklist import (
    M0_ITEMS,
    build_m0_checklist_report,
    report_to_markdown,
)


def setup_function() -> None:
    clear_nonce_cache()


def test_exactly_ten_items() -> None:
    assert len(M0_ITEMS) == 10
    ids = [i["id"] for i in M0_ITEMS]
    assert ids == [f"m0-{n:02d}" for n in range(1, 11)]


def test_partial_and_full_ready() -> None:
    partial = build_m0_checklist_report(checked_ids=["m0-01", "m0-02"])
    assert partial.as_dict()["checked_count"] == 2
    assert partial.ready_for_m1 is False
    md = report_to_markdown(partial)
    assert "[x]" in md and "[ ]" in md
    assert "`m0-01`" in md

    full_ids = [i["id"] for i in M0_ITEMS]
    full = build_m0_checklist_report(checked_ids=full_ids, tenant_code="acme-demo")
    assert full.ready_for_m1 is True
    assert full.as_dict()["checked_count"] == 10


def test_unknown_id_rejected() -> None:
    with pytest.raises(ValueError, match="unknown M0"):
        build_m0_checklist_report(checked_ids=["m0-99"])


def test_cli_m0(tmp_path: Path) -> None:
    out = tmp_path / "m0.md"
    rc = cli_main(
        [
            "m0-checklist",
            "--checked",
            "m0-01,m0-03",
            "--format",
            "markdown",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "M0" in text
    assert "m0-01" in text


def test_m0_api_report() -> None:
    client = TestClient(create_app())
    body = json.dumps(
        {
            "tenant_code": "demo-tenant",
            "checked_ids": ["m0-01", "m0-02"],
            "notes": {"m0-01": "管家婆辉煌版样例"},
        }
    ).encode()
    path = "/api/v1/ops/m0-checklist/report?format=json"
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
    data = resp.json()["data"]
    assert data["total"] == 10
    assert data["checked_count"] == 2
    assert data["ready_for_m1"] is False
