"""备份恢复一键演练 · dry-run 可测。"""

from __future__ import annotations

import json
from pathlib import Path

from zzgate.cli import main as cli_main
from zzgate.services.backup_drill import run_backup_restore_drill


def test_dry_run_writes_markers(tmp_path: Path) -> None:
    report = run_backup_restore_drill(dry_run=True, backup_dir=tmp_path / "drill")
    assert report.ok is True
    assert report.dry_run is True
    names = [s.name for s in report.steps]
    assert names == [
        "prepare_dir",
        "resolve_db",
        "dump",
        "restore_scratch",
        "verify",
        "cleanup",
    ]
    assert all(s.status == "ok" for s in report.steps)
    root = Path(report.backup_dir)
    assert (root / "DRY_RUN_DUMP_PLAN.json").is_file()
    assert (root / "DRY_RUN_RESTORE_PLAN.json").is_file()
    assert (root / "DRY_RUN_VERIFY.json").is_file()
    dump_plan = json.loads((root / "DRY_RUN_DUMP_PLAN.json").read_text(encoding="utf-8"))
    assert dump_plan["fictional"] is True
    # 报告可提 "no password logged"，但不得出现口令值字段
    payload = report.to_json().lower()
    assert "pgpassword" not in payload
    assert '"password"' not in payload


def test_cli_backup_drill(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    rc = cli_main(
        [
            "backup-drill",
            "--dir",
            str(tmp_path / "cli-drill"),
            "--format",
            "json",
            "--out",
            str(out),
        ]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["ok"] is True
    assert payload["dry_run"] is True


def test_script_entry(tmp_path: Path) -> None:
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "backup_restore_drill.py"
    spec = importlib.util.spec_from_file_location("backup_restore_drill_script", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path / "script.json"
    rc = mod.main(["--dir", str(tmp_path / "s"), "--format", "json", "--out", str(out)])
    assert rc == 0
    assert json.loads(out.read_text(encoding="utf-8"))["ok"] is True
