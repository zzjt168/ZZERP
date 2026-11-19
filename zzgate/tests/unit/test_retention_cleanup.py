"""包 H · 审计/死信保留期清理（默认 dry-run）。"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from zzgate.cli import main as cli_main
from zzgate.repo.udm_store import MemoryDeadLetterStore
from zzgate.services.audit import MemoryAuditSink
from zzgate.services.retention_cleanup import (
    RetentionSettings,
    run_retention_cleanup,
)


def test_dry_run_default_does_not_delete() -> None:
    audit = MemoryAuditSink()
    dlq = MemoryDeadLetterStore()
    now = datetime(2026, 11, 19, 12, 0, 0)

    old = audit.append(
        event_type="api.call",
        tenant_id="t1",
        created_at=now - timedelta(days=200),
    )
    fresh = audit.append(
        event_type="api.call",
        tenant_id="t1",
        created_at=now - timedelta(days=10),
    )
    dlq.write(
        tenant_id="t1",
        entity="doc_header",
        payload={"doc_no": "OLD"},
        error_message="stale",
    )
    dlq.items[0].created_at = now - timedelta(days=120)
    dlq.write(
        tenant_id="t1",
        entity="doc_header",
        payload={"doc_no": "NEW"},
        error_message="fresh",
    )
    dlq.items[1].created_at = now - timedelta(days=5)

    report = run_retention_cleanup(
        audit_store=audit,
        dead_letter_store=dlq,
        settings=RetentionSettings(audit_days=180, dead_letter_days=90, dry_run=True),
        now=now,
    )
    assert report.dry_run is True
    assert report.audit.matched == 1
    assert report.audit.deleted == 0
    assert report.dead_letters.matched == 1
    assert report.dead_letters.deleted == 0
    assert old.audit_id in {e.audit_id for e in audit.items}
    assert fresh.audit_id in {e.audit_id for e in audit.items}
    assert len(dlq.items) == 2


def test_apply_deletes_old_only() -> None:
    audit = MemoryAuditSink()
    dlq = MemoryDeadLetterStore()
    now = datetime(2026, 11, 19, tzinfo=timezone.utc)

    audit.append(
        event_type="sync.fail",
        tenant_id="t1",
        created_at=now - timedelta(days=400),
    )
    keep = audit.append(
        event_type="sync.end",
        tenant_id="t1",
        created_at=now - timedelta(days=1),
    )
    dlq.write(
        tenant_id="t1",
        entity="md_product",
        payload={},
        error_message="old",
    )
    dlq.items[0].created_at = (now - timedelta(days=100)).replace(tzinfo=None)

    report = run_retention_cleanup(
        audit_store=audit,
        dead_letter_store=dlq,
        settings=RetentionSettings(audit_days=180, dead_letter_days=90, dry_run=False),
        dry_run=False,
        now=now,
    )
    assert report.dry_run is False
    assert report.audit.deleted == 1
    assert report.dead_letters.deleted == 1
    assert [e.audit_id for e in audit.items] == [keep.audit_id]
    assert dlq.items == []


def test_cli_retention_cleanup_dry_run(tmp_path: Path) -> None:
    out = tmp_path / "ret.json"
    rc = cli_main(
        [
            "retention-cleanup",
            "--audit-days",
            "180",
            "--dead-letter-days",
            "90",
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["dry_run"] is True
    assert payload["ok"] is True
    assert "password" not in out.read_text(encoding="utf-8").lower()
