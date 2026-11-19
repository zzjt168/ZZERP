"""审计 / 死信按保留期清理（包 H）。

可配置天数；**默认 dry-run**（只统计将删条数，不真正删除）。
旁路只读不碰源 ERP；无真实密钥。
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

DEFAULT_AUDIT_RETENTION_DAYS = 180
DEFAULT_DEAD_LETTER_RETENTION_DAYS = 90


def _utc_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if now.tzinfo is not None:
        return now.astimezone(timezone.utc).replace(tzinfo=None)
    return now


@dataclass(frozen=True)
class RetentionSettings:
    """保留期配置（可从 YAML retention.* 加载）。"""

    audit_days: int = DEFAULT_AUDIT_RETENTION_DAYS
    dead_letter_days: int = DEFAULT_DEAD_LETTER_RETENTION_DAYS
    dry_run: bool = True  # 默认只预演

    def __post_init__(self) -> None:
        if self.audit_days < 1:
            raise ValueError("audit_days must be >= 1")
        if self.dead_letter_days < 1:
            raise ValueError("dead_letter_days must be >= 1")


@dataclass
class CleanupBucketResult:
    kind: str
    retention_days: int
    cutoff: str
    matched: int
    deleted: int
    dry_run: bool
    sample_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "retention_days": self.retention_days,
            "cutoff": self.cutoff,
            "matched": self.matched,
            "deleted": self.deleted,
            "dry_run": self.dry_run,
            "sample_ids": list(self.sample_ids),
        }


@dataclass
class RetentionCleanupReport:
    dry_run: bool
    audit: CleanupBucketResult
    dead_letters: CleanupBucketResult
    ok: bool = True
    note: str = "旁路只读；默认 dry-run；无真实密钥"

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "dry_run": self.dry_run,
            "note": self.note,
            "audit": self.audit.as_dict(),
            "dead_letters": self.dead_letters.as_dict(),
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, indent=2) + "\n"

    def to_text(self) -> str:
        mode = "DRY-RUN" if self.dry_run else "APPLY"
        lines = [
            f"ZZGate retention cleanup [{mode}]",
            f"  audit: matched={self.audit.matched} deleted={self.audit.deleted} "
            f"(>{self.audit.retention_days}d, cutoff {self.audit.cutoff})",
            f"  dead_letters: matched={self.dead_letters.matched} "
            f"deleted={self.dead_letters.deleted} "
            f"(>{self.dead_letters.retention_days}d, cutoff {self.dead_letters.cutoff})",
            f"  note: {self.note}",
        ]
        return "\n".join(lines) + "\n"


class AuditRetentionStore(Protocol):
    def purge_older_than(
        self, cutoff: datetime, *, dry_run: bool = True
    ) -> tuple[int, list[str]]: ...


class DeadLetterRetentionStore(Protocol):
    def purge_older_than(
        self, cutoff: datetime, *, dry_run: bool = True
    ) -> tuple[int, list[str]]: ...


def purge_audit_events(
    store: AuditRetentionStore,
    *,
    retention_days: int = DEFAULT_AUDIT_RETENTION_DAYS,
    dry_run: bool = True,
    now: datetime | None = None,
) -> CleanupBucketResult:
    if retention_days < 1:
        raise ValueError("retention_days must be >= 1")
    now_naive = _utc_now(now)
    cutoff = now_naive - timedelta(days=retention_days)
    matched, sample = store.purge_older_than(cutoff, dry_run=dry_run)
    deleted = 0 if dry_run else matched
    return CleanupBucketResult(
        kind="audit",
        retention_days=retention_days,
        cutoff=cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
        matched=matched,
        deleted=deleted,
        dry_run=dry_run,
        sample_ids=sample[:10],
    )


def purge_dead_letters(
    store: DeadLetterRetentionStore,
    *,
    retention_days: int = DEFAULT_DEAD_LETTER_RETENTION_DAYS,
    dry_run: bool = True,
    now: datetime | None = None,
) -> CleanupBucketResult:
    if retention_days < 1:
        raise ValueError("retention_days must be >= 1")
    now_naive = _utc_now(now)
    cutoff = now_naive - timedelta(days=retention_days)
    matched, sample = store.purge_older_than(cutoff, dry_run=dry_run)
    deleted = 0 if dry_run else matched
    return CleanupBucketResult(
        kind="dead_letter",
        retention_days=retention_days,
        cutoff=cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
        matched=matched,
        deleted=deleted,
        dry_run=dry_run,
        sample_ids=sample[:10],
    )


def run_retention_cleanup(
    *,
    audit_store: AuditRetentionStore,
    dead_letter_store: DeadLetterRetentionStore,
    settings: RetentionSettings | None = None,
    dry_run: bool | None = None,
    now: datetime | None = None,
) -> RetentionCleanupReport:
    cfg = settings or RetentionSettings()
    effective_dry = cfg.dry_run if dry_run is None else dry_run
    audit = purge_audit_events(
        audit_store,
        retention_days=cfg.audit_days,
        dry_run=effective_dry,
        now=now,
    )
    dlq = purge_dead_letters(
        dead_letter_store,
        retention_days=cfg.dead_letter_days,
        dry_run=effective_dry,
        now=now,
    )
    return RetentionCleanupReport(
        dry_run=effective_dry,
        audit=audit,
        dead_letters=dlq,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ZZGate audit/dead-letter retention cleanup (default dry-run)"
    )
    parser.add_argument(
        "--audit-days",
        type=int,
        default=DEFAULT_AUDIT_RETENTION_DAYS,
        help=f"audit retention days (default {DEFAULT_AUDIT_RETENTION_DAYS})",
    )
    parser.add_argument(
        "--dead-letter-days",
        type=int,
        default=DEFAULT_DEAD_LETTER_RETENTION_DAYS,
        help=f"dead letter retention days (default {DEFAULT_DEAD_LETTER_RETENTION_DAYS})",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="actually delete (default is dry-run)",
    )
    parser.add_argument("--format", choices=("json", "text"), default="text")
    parser.add_argument("--out", default="")
    args = parser.parse_args(argv)

    from zzgate.api.deps import get_ops_runtime
    from zzgate.services.audit import get_audit_sink

    rt = get_ops_runtime()
    settings = RetentionSettings(
        audit_days=args.audit_days,
        dead_letter_days=args.dead_letter_days,
        dry_run=not args.apply,
    )
    report = run_retention_cleanup(
        audit_store=get_audit_sink(),
        dead_letter_store=rt.dead_letters,
        settings=settings,
    )
    text = report.to_json() if args.format == "json" else report.to_text()
    if args.out:
        from pathlib import Path

        Path(args.out).write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    else:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DEFAULT_AUDIT_RETENTION_DAYS",
    "DEFAULT_DEAD_LETTER_RETENTION_DAYS",
    "CleanupBucketResult",
    "RetentionCleanupReport",
    "RetentionSettings",
    "purge_audit_events",
    "purge_dead_letters",
    "run_retention_cleanup",
]
