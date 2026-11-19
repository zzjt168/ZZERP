"""发布检查清单自动化（必做包 O）：pytest + 迁移 + OpenAPI 漂移门禁。

门禁项：
1. pytest — 子进程跑 ``pytest -q``（可 ``skip_pytest`` 仅结构检查）
2. 迁移 — ``db/sql/*.sql`` 与 Alembic versions 对齐、revision 链完整
3. OpenAPI 漂移 — 当前 ``create_app().openapi()`` 与 ``publish/openapi.json`` 比对

旁路只读；无真实密钥。CLI：``python -m zzgate release-check``。
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

__all__ = [
    "RELEASE_CHECKLIST_VERSION",
    "GateResult",
    "ReleaseChecklistReport",
    "default_zzgate_root",
    "check_migrations",
    "check_openapi_drift",
    "check_pytest",
    "run_release_checklist",
    "report_to_json",
    "report_to_markdown",
]

RELEASE_CHECKLIST_VERSION = "2026.11.19.o1"


@dataclass
class GateResult:
    id: str
    title: str
    ok: bool
    detail: str = ""
    extras: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "ok": self.ok,
            "detail": self.detail,
            "extras": dict(self.extras),
        }


@dataclass
class ReleaseChecklistReport:
    version: str
    ok: bool
    gates: list[GateResult]
    root: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "release_checklist",
            "version": self.version,
            "ok": self.ok,
            "root": self.root,
            "passed": sum(1 for g in self.gates if g.ok),
            "failed": sum(1 for g in self.gates if not g.ok),
            "gates": [g.as_dict() for g in self.gates],
        }


def default_zzgate_root() -> Path:
    # services/release_checklist.py → zzgate/
    return Path(__file__).resolve().parents[3]


def check_migrations(*, root: Path | None = None) -> GateResult:
    """SQL 文件存在 + Alembic versions 链完整（down_revision 可解析）。"""
    base = root or default_zzgate_root()
    sql_dir = base / "db" / "sql"
    ver_dir = base / "db" / "alembic" / "versions"
    sql_files = sorted(sql_dir.glob("*.sql")) if sql_dir.is_dir() else []
    ver_files = sorted(ver_dir.glob("*.py")) if ver_dir.is_dir() else []
    ver_files = [p for p in ver_files if p.name != "__init__.py"]

    if not sql_files:
        return GateResult(
            id="migrations",
            title="迁移与 SQL 对齐",
            ok=False,
            detail=f"no sql files under {sql_dir}",
        )
    if not ver_files:
        return GateResult(
            id="migrations",
            title="迁移与 SQL 对齐",
            ok=False,
            detail=f"no alembic versions under {ver_dir}",
        )

    revisions: dict[str, str | None] = {}
    errors: list[str] = []
    for path in ver_files:
        text = path.read_text(encoding="utf-8")
        if "revision" not in text:
            errors.append(f"{path.name}: missing revision")
            continue
        # 轻量解析 revision / down_revision 赋值
        rev = None
        down = None
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("revision") and "=" in stripped and "down_" not in stripped:
                rev = stripped.split("=", 1)[1].strip().strip("'\"")
            if stripped.startswith("down_revision") and "=" in stripped:
                raw = stripped.split("=", 1)[1].strip()
                if raw in {"None", "none"}:
                    down = None
                else:
                    down = raw.strip("'\"")
        if not rev:
            errors.append(f"{path.name}: could not parse revision")
            continue
        revisions[rev] = down

    # 链：恰好一个 head（无后继）与一个 root（down is None）
    pointed = {d for d in revisions.values() if d}
    roots = [r for r, d in revisions.items() if d is None]
    heads = [r for r in revisions if r not in pointed]
    if len(roots) != 1:
        errors.append(f"expected 1 alembic root, got {len(roots)}: {roots}")
    if len(heads) != 1:
        errors.append(f"expected 1 alembic head, got {len(heads)}: {heads}")
    # down_revision 必须指向已有 revision（或 None）
    for rev, down in revisions.items():
        if down is not None and down not in revisions:
            errors.append(f"{rev}: down_revision {down!r} not found")

    # SQL 编号应覆盖到最新迁移意图（至少与 versions 数量同量级）
    if len(sql_files) < len(ver_files):
        errors.append(
            f"sql files ({len(sql_files)}) < alembic versions ({len(ver_files)})"
        )

    ok = not errors
    return GateResult(
        id="migrations",
        title="迁移与 SQL 对齐",
        ok=ok,
        detail="; ".join(errors) if errors else (
            f"{len(sql_files)} sql + {len(ver_files)} alembic revisions, chain ok"
        ),
        extras={
            "sql_count": len(sql_files),
            "alembic_count": len(ver_files),
            "heads": heads,
            "roots": roots,
        },
    )


def _canonicalize_openapi(doc: dict[str, Any]) -> dict[str, Any]:
    """去掉易变字段后做稳定比对（info.version 允许包版本 bump）。"""
    clone = json.loads(json.dumps(doc, ensure_ascii=False, sort_keys=True))
    info = clone.get("info")
    if isinstance(info, dict):
        info.pop("version", None)
    return clone


def check_openapi_drift(
    *,
    root: Path | None = None,
    published: dict[str, Any] | None = None,
    live: dict[str, Any] | None = None,
) -> GateResult:
    """当前 OpenAPI 与 publish/openapi.json 漂移门禁。"""
    base = root or default_zzgate_root()
    pub_path = base / "publish" / "openapi.json"

    if published is None:
        if not pub_path.is_file():
            return GateResult(
                id="openapi_drift",
                title="OpenAPI 漂移门禁",
                ok=False,
                detail=f"missing {pub_path}; run export-openapi",
            )
        published = json.loads(pub_path.read_text(encoding="utf-8"))

    if live is None:
        from zzgate.services.openapi_export import build_openapi_dict

        live = build_openapi_dict()

    left = _canonicalize_openapi(published)
    right = _canonicalize_openapi(live)
    identical = left == right

    # 附带 path 集合差，便于排障
    pub_paths = set((published.get("paths") or {}).keys())
    live_paths = set((live.get("paths") or {}).keys())
    added = sorted(live_paths - pub_paths)
    removed = sorted(pub_paths - live_paths)

    if identical:
        detail = f"publish/openapi.json matches live ({len(live_paths)} paths)"
    else:
        bits = []
        if added:
            bits.append(f"added={added[:8]}")
        if removed:
            bits.append(f"removed={removed[:8]}")
        if not bits:
            bits.append("body drifted (paths set equal; schemas/params changed)")
        detail = "; ".join(bits) + " — run: python -m zzgate export-openapi"

    return GateResult(
        id="openapi_drift",
        title="OpenAPI 漂移门禁",
        ok=identical,
        detail=detail,
        extras={
            "published_paths": len(pub_paths),
            "live_paths": len(live_paths),
            "added_paths": added,
            "removed_paths": removed,
        },
    )


def check_pytest(
    *,
    root: Path | None = None,
    run: bool = True,
    timeout_seconds: int = 300,
) -> GateResult:
    """跑 pytest -q；``run=False`` 时仅检查 tests 目录存在。"""
    base = root or default_zzgate_root()
    tests = base / "tests"
    if not tests.is_dir():
        return GateResult(
            id="pytest",
            title="pytest 绿",
            ok=False,
            detail=f"missing tests dir: {tests}",
        )
    if not run:
        n = len(list(tests.rglob("test_*.py")))
        return GateResult(
            id="pytest",
            title="pytest 绿",
            ok=n > 0,
            detail=f"skipped run; found {n} test modules under tests/",
            extras={"skipped_run": True, "test_modules": n},
        )

    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=no"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(base),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return GateResult(
            id="pytest",
            title="pytest 绿",
            ok=False,
            detail=f"pytest timed out after {timeout_seconds}s",
        )
    out = (proc.stdout or "") + (proc.stderr or "")
    tail = "\n".join(out.strip().splitlines()[-8:])
    ok = proc.returncode == 0
    return GateResult(
        id="pytest",
        title="pytest 绿",
        ok=ok,
        detail=tail or f"exit={proc.returncode}",
        extras={"returncode": proc.returncode},
    )


def run_release_checklist(
    *,
    root: Path | None = None,
    run_pytest: bool = True,
    pytest_timeout_seconds: int = 300,
    published_openapi: dict[str, Any] | None = None,
    live_openapi: dict[str, Any] | None = None,
) -> ReleaseChecklistReport:
    base = (root or default_zzgate_root()).resolve()
    gates = [
        check_pytest(root=base, run=run_pytest, timeout_seconds=pytest_timeout_seconds),
        check_migrations(root=base),
        check_openapi_drift(
            root=base,
            published=published_openapi,
            live=live_openapi,
        ),
    ]
    return ReleaseChecklistReport(
        version=RELEASE_CHECKLIST_VERSION,
        ok=all(g.ok for g in gates),
        gates=gates,
        root=str(base),
    )


def report_to_json(report: ReleaseChecklistReport, *, indent: int = 2) -> str:
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=indent)


def report_to_markdown(report: ReleaseChecklistReport) -> str:
    status = "✅ 通过" if report.ok else "❌ 未通过"
    lines = [
        f"# ZZGate 发布检查清单 · {report.version}",
        "",
        f"- 结果：**{status}**",
        f"- 根目录：`{report.root}`",
        f"- 通过/失败：{sum(1 for g in report.gates if g.ok)} / {sum(1 for g in report.gates if not g.ok)}",
        "",
        "| 门禁 | 结果 | 说明 |",
        "|------|------|------|",
    ]
    for g in report.gates:
        mark = "PASS" if g.ok else "FAIL"
        detail = g.detail.replace("|", "\\|").replace("\n", " ")
        if len(detail) > 120:
            detail = detail[:117] + "..."
        lines.append(f"| {g.title} | {mark} | {detail} |")
    lines.append("")
    lines.append("旁路只读；无真实密钥。OpenAPI 漂移时执行 `python -m zzgate export-openapi`。")
    lines.append("")
    return "\n".join(lines)
