"""必做包 G：租户一键开通 / 同步对账 / dry-run。"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
from zzgate.api.app import create_app
from zzgate.api.auth import clear_nonce_cache
from zzgate.cli import main as cli_main
from zzgate.core.crypto import SecretBox
from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.services.sync_dry_run import run_sync_dry_run
from zzgate.services.sync_pipeline import SyncPipeline
from zzgate.services.sync_reconcile import build_sync_reconcile_report
from zzgate.services.tenant_provision import (
    lookup_provisioned_credential,
    provision_tenant,
    reset_provision_store,
)
from tests.unit.ops_hmac import reset_auth, signed_json_post

ROOT = Path(__file__).resolve().parents[2]
MAPPING = ROOT / "config" / "mapping.gjp.example.yaml"
FIXTURE = ROOT / "examples" / "gjp_mock_rows.json"
TENANT = "00000000-0000-4000-8000-000000000001"
MASTER = "zzgate-dev-master-key-not-real"


def setup_function() -> None:
    clear_nonce_cache()
    reset_provision_store()
    reset_auth()


def test_provision_tenant_encrypts_slots_and_hooks_m0() -> None:
    result = provision_tenant(
        tenant_code="acme-g",
        name="包G演示商户",
        adapter_type="gjp",
        master_key=MASTER,
        db_dsn_placeholder="",
        m0_checked_ids=["m0-02"],
    )
    assert result.tenant.tenant_code == "acme-g"
    assert result.api_secret.startswith("zzg_hmac_")
    assert result.tenant.api_key.startswith("zzg_demo_")
    box = SecretBox(master_key=MASTER)
    assert box.decrypt_str(result.tenant.hmac_ciphertext) == result.api_secret
    assert box.decrypt_str(result.tenant.api_key_ciphertext) == result.tenant.api_key
    assert result.tenant.db_dsn_ciphertext is not None
    assert box.decrypt_str(result.tenant.db_dsn_ciphertext) == ""
    m0 = result.m0_checklist.as_dict()
    assert m0["total"] == 10
    assert m0["checked_count"] == 1
    assert m0["ready_for_m1"] is False
    # 明文不得出现在 public dict
    public = result.tenant.as_public_dict()
    assert "hmac_ciphertext" not in public
    assert result.api_secret not in json.dumps(public)

    cred = lookup_provisioned_credential(result.tenant.api_key)
    assert cred is not None
    assert cred.api_secret == result.api_secret


def test_provision_duplicate_code_rejected() -> None:
    provision_tenant(tenant_code="dup-1", name="A", master_key=MASTER)
    with pytest.raises(ValueError, match="already exists"):
        provision_tenant(tenant_code="dup-1", name="B", master_key=MASTER)


def test_cli_provision_tenant(tmp_path: Path) -> None:
    out = tmp_path / "prov.json"
    os.environ["ZZ_MASTER_KEY"] = MASTER
    rc = cli_main(
        [
            "provision-tenant",
            "--code",
            "cli-tenant-g",
            "--name",
            "CLI商户",
            "--m0-checked",
            "m0-01,m0-02",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["tenant"]["tenant_code"] == "cli-tenant-g"
    assert data["api_key"].startswith("zzg_demo_")
    assert data["m0_checklist"]["checked_count"] == 2


def test_provision_api_and_new_key_works() -> None:
    client = TestClient(create_app())
    path = "/api/v1/ops/tenants/provision"
    body, headers = signed_json_post(
        path,
        {
            "tenant_code": "api-tenant-g",
            "name": "API商户",
            "adapter_type": "csv",
            "m0_checked_ids": ["m0-02"],
        },
    )
    resp = client.post(path, headers=headers, content=body)
    assert resp.status_code == 200
    envelope = resp.json()
    assert envelope["code"] == 0
    assert "request_id" in envelope
    data = envelope["data"]
    api_key = data["api_key"]
    api_secret = data["api_secret"]
    assert data["tenant"]["has_encrypted_slots"]["hmac"] is True

    # 新 Key 可签名访问 list
    list_path = "/api/v1/ops/tenants"
    from zzgate.api.auth import build_canonical, sign_canonical
    import time
    import uuid

    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canon = build_canonical(
        timestamp=ts,
        nonce=nonce,
        method="GET",
        path_with_query=list_path,
        body=b"",
    )
    hdrs = {
        "Api-Key": api_key,
        "Timestamp": ts,
        "Nonce": nonce,
        "Signature": sign_canonical(api_secret, canon),
    }
    list_resp = client.get(list_path, headers=hdrs)
    assert list_resp.status_code == 200
    assert list_resp.json()["data"]["count"] >= 1


def test_sync_reconcile_matched_after_seed() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=store).run_entity(TENANT, "doc_header")
    report = build_sync_reconcile_report(tenant_id=TENANT, adapter=adapter, store=store)
    # 源端有效单据与 UDM 对齐（死信行不计入源端 good）
    assert report.matched is True
    assert report.source_total == store.count("doc_header", TENANT)
    assert report.as_dict()["diff_count"] == 0


def test_sync_reconcile_detects_missing() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    store = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=store).run_entity(TENANT, "doc_header")
    # 删掉一条模拟漏同步
    keys = [k for k in store.docs if k[0] == TENANT]
    assert keys
    del store.docs[keys[0]]
    report = build_sync_reconcile_report(tenant_id=TENANT, adapter=adapter, store=store)
    assert report.matched is False
    kinds = {d.kind for d in report.diffs}
    assert "missing_in_udm" in kinds or "count_mismatch" in kinds


def test_cli_sync_reconcile(tmp_path: Path) -> None:
    out = tmp_path / "recon.md"
    rc = cli_main(
        [
            "sync-reconcile",
            "--format",
            "markdown",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert "同步对账" in text
    assert "对齐" in text


def test_sync_dry_run_insert_then_skip() -> None:
    adapter = GjpSqlServerAdapter(MAPPING, mock_fixture=FIXTURE)
    empty = MemoryUdmStore()
    preview = run_sync_dry_run(
        adapter=adapter,
        tenant_id=TENANT,
        entity="doc_header",
        store=empty,
    )
    assert preview.dry_run is True
    assert preview.persisted is False if hasattr(preview, "persisted") else True
    assert preview.as_dict()["persisted"] is False
    assert preview.would_insert >= 1
    assert preview.would_reject >= 1  # fixture 含脏行
    assert empty.count("doc_header", TENANT) == 0  # 未落库

    # 灌库后再预演 → 多为 skip
    filled = MemoryUdmStore()
    SyncPipeline(adapter=adapter, store=filled).run_entity(TENANT, "doc_header")
    before = filled.count("doc_header", TENANT)
    again = run_sync_dry_run(
        adapter=adapter,
        tenant_id=TENANT,
        entity="doc_header",
        store=filled,
    )
    assert again.would_insert == 0
    assert again.would_skip >= 1
    assert filled.count("doc_header", TENANT) == before
    assert again.samples
    assert all(s.action in {"insert", "update", "skip", "reject"} for s in again.samples)


def test_cli_sync_dry_run(tmp_path: Path) -> None:
    out = tmp_path / "dry.json"
    rc = cli_main(["sync-dry-run", "--entity", "doc_header", "--out", str(out)])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["dry_run"] is True
    assert data["persisted"] is False
    assert "would_insert" in data


def test_sync_ops_api_reconcile_and_dry_run() -> None:
    client = TestClient(create_app())

    recon_path = "/api/v1/ops/sync/reconcile"
    body, headers = signed_json_post(recon_path, {"seed_from_mock": True})
    resp = client.post(recon_path, headers=headers, content=body)
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["report"] == "sync_reconcile"
    assert data["matched"] is True

    dry_path = "/api/v1/ops/sync/dry-run"
    body2, headers2 = signed_json_post(
        dry_path,
        {"entity": "doc_header", "sample_limit": 3},
    )
    resp2 = client.post(dry_path, headers=headers2, content=body2)
    assert resp2.status_code == 200
    dry = resp2.json()["data"]
    assert dry["dry_run"] is True
    assert dry["persisted"] is False
    assert "would_insert" in dry or "would_skip" in dry


def test_sync_ops_requires_hmac() -> None:
    client = TestClient(create_app())
    resp = client.post("/api/v1/ops/sync/dry-run", json={"entity": "doc_header"})
    assert resp.status_code == 401
