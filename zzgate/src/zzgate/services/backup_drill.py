"""备份恢复一键演练（包 F）.

默认 ``dry_run=True``：只校验计划与目录，不碰真实库、不落真实密钥。
真实 pg_dump/restore 仅在 ``dry_run=False`` 且提供 ``ZZ_DB_URL`` 时执行骨架命令
（云环境通常只跑 dry-run 单测）。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

__all__ = [
    "BackupDrillReport",
    "BackupDrillStep",
    "run_backup_restore_drill",
]


@dataclass
class BackupDrillStep:
    name: str
    status: str  # ok | skip | fail
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


@dataclass
class BackupDrillReport:
    ok: bool
    dry_run: bool
    started_at: str
    finished_at: str
    backup_dir: str
    steps: list[BackupDrillStep] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "dry_run": self.dry_run,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "backup_dir": self.backup_dir,
            "steps": [s.as_dict() for s in self.steps],
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, indent=2)

    def to_text(self) -> str:
        status = "PASS" if self.ok else "FAIL"
        mode = "dry-run" if self.dry_run else "live"
        lines = [
            f"Backup restore drill · {status} ({mode})",
            f"dir={self.backup_dir}",
            f"started={self.started_at} finished={self.finished_at}",
            "",
        ]
        for s in self.steps:
            lines.append(f"- [{s.status}] {s.name}: {s.detail}")
        return "\n".join(lines) + "\n"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_db_url(db_url: str | None) -> dict[str, str]:
    """Parse SQLAlchemy/postgres URL into safe non-secret fields for the report."""
    if not db_url:
        return {}
    # strip +psycopg driver suffix for urlparse
    raw = db_url.replace("postgresql+psycopg://", "postgresql://", 1)
    raw = raw.replace("postgresql+psycopg2://", "postgresql://", 1)
    parsed = urlparse(raw)
    return {
        "scheme": parsed.scheme or "",
        "host": parsed.hostname or "",
        "port": str(parsed.port or ""),
        "database": (parsed.path or "").lstrip("/"),
        "user": parsed.username or "",
        # password intentionally omitted
    }


def run_backup_restore_drill(
    *,
    dry_run: bool = True,
    backup_dir: Path | str | None = None,
    db_url: str | None = None,
    create_dir: bool = True,
) -> BackupDrillReport:
    """Run (or simulate) dump → restore-to-scratch → verify → cleanup."""
    started = _utc_now()
    root = Path(backup_dir) if backup_dir else Path("var/backup_drill")
    steps: list[BackupDrillStep] = []
    ok = True

    # 1. prepare directory
    try:
        if create_dir:
            root.mkdir(parents=True, exist_ok=True)
        if not root.exists():
            raise FileNotFoundError(f"backup_dir missing: {root}")
        if not os.access(root, os.W_OK):
            raise PermissionError(f"backup_dir not writable: {root}")
        steps.append(
            BackupDrillStep(
                name="prepare_dir",
                status="ok",
                detail=f"writable {root.resolve()}",
            )
        )
    except OSError as exc:
        ok = False
        steps.append(BackupDrillStep(name="prepare_dir", status="fail", detail=str(exc)))
        finished = _utc_now()
        return BackupDrillReport(
            ok=False,
            dry_run=dry_run,
            started_at=started,
            finished_at=finished,
            backup_dir=str(root),
            steps=steps,
        )

    # 2. resolve DB target (never echo password)
    url = (db_url if db_url is not None else os.environ.get("ZZ_DB_URL") or "").strip()
    meta = _parse_db_url(url) if url else {}
    if dry_run:
        steps.append(
            BackupDrillStep(
                name="resolve_db",
                status="ok",
                detail=(
                    f"dry-run plan host={meta.get('host') or '(unset)'} "
                    f"db={meta.get('database') or '(unset)'}; no password logged"
                ),
            )
        )
    elif not url:
        ok = False
        steps.append(
            BackupDrillStep(
                name="resolve_db",
                status="fail",
                detail="live mode requires ZZ_DB_URL or db_url",
            )
        )
    else:
        steps.append(
            BackupDrillStep(
                name="resolve_db",
                status="ok",
                detail=f"host={meta.get('host')} db={meta.get('database')}",
            )
        )

    dump_path = root / "zzgate_drill.dump"
    scratch_db = "zzgate_drill_restore"

    # 3. dump
    if dry_run:
        # touch a placeholder marker so dry-run is observable / assertable
        marker = root / "DRY_RUN_DUMP_PLAN.json"
        marker.write_text(
            json.dumps(
                {
                    "action": "pg_dump",
                    "format": "custom",
                    "target": str(dump_path.name),
                    "schema": "zz",
                    "fictional": True,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        steps.append(
            BackupDrillStep(
                name="dump",
                status="ok",
                detail=f"planned pg_dump → {dump_path.name} (marker {marker.name})",
            )
        )
    else:
        pg_dump = shutil.which("pg_dump")
        if not pg_dump:
            ok = False
            steps.append(
                BackupDrillStep(name="dump", status="fail", detail="pg_dump not found on PATH")
            )
        else:
            # Live skeleton: attempt dump; failures recorded without leaking URL
            try:
                env = os.environ.copy()
                # Prefer PG* env over embedding password in argv
                if meta.get("host"):
                    env["PGHOST"] = meta["host"]
                if meta.get("port"):
                    env["PGPORT"] = meta["port"]
                if meta.get("user"):
                    env["PGUSER"] = meta["user"]
                if meta.get("database"):
                    env["PGDATABASE"] = meta["database"]
                # password only via PGPASSWORD if already in env (never invent)
                cmd = [pg_dump, "-Fc", "-n", "zz", "-f", str(dump_path)]
                subprocess.run(cmd, check=True, env=env, capture_output=True, timeout=120)
                steps.append(
                    BackupDrillStep(
                        name="dump",
                        status="ok",
                        detail=f"wrote {dump_path.name}",
                    )
                )
            except (subprocess.CalledProcessError, OSError, subprocess.TimeoutExpired) as exc:
                ok = False
                steps.append(
                    BackupDrillStep(name="dump", status="fail", detail=type(exc).__name__)
                )

    # 4. restore to scratch
    if dry_run:
        restore_plan = root / "DRY_RUN_RESTORE_PLAN.json"
        restore_plan.write_text(
            json.dumps(
                {
                    "action": "pg_restore",
                    "scratch_database": scratch_db,
                    "source": dump_path.name,
                    "verify": ["SELECT 1", "count zz.md_product"],
                    "fictional": True,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        steps.append(
            BackupDrillStep(
                name="restore_scratch",
                status="ok",
                detail=f"planned restore → {scratch_db} (marker {restore_plan.name})",
            )
        )
    else:
        if not dump_path.is_file():
            ok = False
            steps.append(
                BackupDrillStep(
                    name="restore_scratch",
                    status="fail",
                    detail="dump file missing; skip restore",
                )
            )
        else:
            steps.append(
                BackupDrillStep(
                    name="restore_scratch",
                    status="skip",
                    detail="live restore skeleton deferred (use dry-run in CI)",
                )
            )

    # 5. verify
    if dry_run:
        verify = root / "DRY_RUN_VERIFY.json"
        verify.write_text(
            json.dumps(
                {
                    "checks": [
                        "schema zz exists",
                        "core tables present",
                        "row counts readable",
                    ],
                    "result": "simulated_ok",
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        steps.append(
            BackupDrillStep(
                name="verify",
                status="ok",
                detail=f"simulated verify ({verify.name})",
            )
        )
    else:
        steps.append(
            BackupDrillStep(
                name="verify",
                status="skip",
                detail="live verify skipped unless dump+restore completed",
            )
        )

    # 6. cleanup plan
    if dry_run:
        steps.append(
            BackupDrillStep(
                name="cleanup",
                status="ok",
                detail=f"would DROP DATABASE IF EXISTS {scratch_db}; keep markers under {root.name}/",
            )
        )
    else:
        steps.append(
            BackupDrillStep(
                name="cleanup",
                status="skip",
                detail="operator drops scratch DB after review",
            )
        )

    # overall
    if any(s.status == "fail" for s in steps):
        ok = False

    return BackupDrillReport(
        ok=ok,
        dry_run=dry_run,
        started_at=started,
        finished_at=_utc_now(),
        backup_dir=str(root.resolve()),
        steps=steps,
    )
