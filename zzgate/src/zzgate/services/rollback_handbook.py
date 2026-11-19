"""变更回滚手册生成（必做包 R）：最近迁移 / 配置 diff → Markdown。

旁路只读；扫描 Alembic 修订链与配置漂移，输出可执行回滚步骤。
无真实密钥。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from zzgate.services.config_drift import ConfigDriftReport, detect_config_drift

__all__ = [
    "MigrationInfo",
    "RollbackHandbook",
    "list_alembic_migrations",
    "build_rollback_handbook",
    "handbook_to_markdown",
    "handbook_to_json",
]

_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_VERSIONS = _ROOT / "db" / "alembic" / "versions"

_REV_RE = re.compile(r'^revision:\s*str\s*=\s*["\']([^"\']+)["\']', re.M)
_DOWN_RE = re.compile(
    r'^down_revision:\s*(?:Union\[[^\]]+\]|str\s*\|\s*None)\s*=\s*(None|["\']([^"\']+)["\'])',
    re.M,
)
_DOC_RE = re.compile(r'^"""(.*?)"""', re.S)


@dataclass
class MigrationInfo:
    revision: str
    down_revision: str | None
    filename: str
    summary: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "revision": self.revision,
            "down_revision": self.down_revision,
            "filename": self.filename,
            "summary": self.summary,
        }


@dataclass
class RollbackHandbook:
    generated_at: str
    head_revision: str | None
    migrations: list[MigrationInfo]
    config_identical: bool
    config_drift_count: int
    config_drifts: list[dict[str, Any]]
    steps: list[str]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "rollback_handbook",
            "generated_at": self.generated_at,
            "head_revision": self.head_revision,
            "migrations": [m.as_dict() for m in self.migrations],
            "config_identical": self.config_identical,
            "config_drift_count": self.config_drift_count,
            "config_drifts": list(self.config_drifts),
            "steps": list(self.steps),
            "notes": list(self.notes),
            "read_only": True,
        }


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_migration(path: Path) -> MigrationInfo | None:
    text = path.read_text(encoding="utf-8")
    m_rev = _REV_RE.search(text)
    if not m_rev:
        return None
    revision = m_rev.group(1)
    m_down = _DOWN_RE.search(text)
    down: str | None = None
    if m_down:
        if m_down.group(1) == "None":
            down = None
        else:
            down = m_down.group(2)
    summary = ""
    m_doc = _DOC_RE.search(text)
    if m_doc:
        summary = " ".join(m_doc.group(1).strip().split())[:160]
    return MigrationInfo(
        revision=revision,
        down_revision=down,
        filename=path.name,
        summary=summary or path.stem,
    )


def list_alembic_migrations(
    versions_dir: Path | str | None = None,
    *,
    limit: int = 8,
) -> list[MigrationInfo]:
    """按修订链从 head 往回取最近 ``limit`` 条。"""
    root = Path(versions_dir) if versions_dir else DEFAULT_VERSIONS
    if not root.is_dir():
        return []
    parsed = [_parse_migration(p) for p in sorted(root.glob("*.py"))]
    by_rev = {m.revision: m for m in parsed if m is not None}
    # find head: revision never referenced as down_revision
    downs = {m.down_revision for m in by_rev.values() if m.down_revision}
    heads = [r for r in by_rev if r not in downs]
    if not heads:
        # fallback: sort by filename
        ordered = sorted(by_rev.values(), key=lambda m: m.filename, reverse=True)
        return ordered[:limit]

    # walk back from first head (linear chain expected)
    head = sorted(heads)[-1]
    chain: list[MigrationInfo] = []
    cur: str | None = head
    seen: set[str] = set()
    while cur and cur in by_rev and cur not in seen:
        seen.add(cur)
        info = by_rev[cur]
        chain.append(info)
        cur = info.down_revision
    return chain[:limit]


def build_rollback_handbook(
    *,
    versions_dir: Path | str | None = None,
    migration_limit: int = 5,
    archive_path: Path | str | None = None,
    drift: ConfigDriftReport | None = None,
) -> RollbackHandbook:
    migrations = list_alembic_migrations(versions_dir, limit=migration_limit)
    head = migrations[0].revision if migrations else None
    report = drift or detect_config_drift(archive_path=archive_path)
    drifts = [
        {"key": i.key, "archive": i.archive, "runtime": i.runtime}
        for i in report.items
        if i.status == "drift" and i.key not in {"has_master_key", "db_url_configured"}
    ]

    steps: list[str] = [
        "确认维护窗口已开启告警静默（silence-window set）",
        "备份当前库（backup-drill --dry-run 预检；生产另按运维规程 pg_dump）",
    ]
    if migrations:
        target = migrations[0].down_revision or "(base)"
        steps.append(
            f"数据库：`cd zzgate/db && alembic downgrade {target}`"
            f"（从 head `{head}` 回退一轮）"
        )
        if len(migrations) > 1:
            steps.append(
                "如需再退：按修订链逐级 `alembic downgrade <down_revision>`；"
                f"下一目标 `{migrations[1].revision}` → `{migrations[1].down_revision}`"
            )
    else:
        steps.append("未发现 Alembic 修订文件；跳过 DB 回退")

    if drifts:
        steps.append("配置：将运行时漂移键改回档案值（见下表），或恢复 settings.local.yaml")
        for d in drifts[:10]:
            steps.append(f"  - `{d['key']}`: runtime=`{d['runtime']}` → archive=`{d['archive']}`")
    else:
        steps.append("配置：与档案一致，无需回滚配置")

    steps.extend(
        [
            "重启 API / 调度进程后跑 `login-probe` 与 `release-check --skip-pytest`",
            "关闭静默窗口（silence-window clear）并观察 webhook",
        ]
    )

    return RollbackHandbook(
        generated_at=_utc_now(),
        head_revision=head,
        migrations=migrations,
        config_identical=report.identical,
        config_drift_count=len(drifts),
        config_drifts=drifts,
        steps=steps,
        notes=[
            "旁路只读手册；不自动执行 downgrade",
            "无真实密钥；DSN/主密钥仅环境变量",
            "Customer Zero 维护期优先开静默窗口再回滚",
        ],
    )


def handbook_to_markdown(book: RollbackHandbook) -> str:
    lines = [
        "# ZZGate 变更回滚手册",
        "",
        f"- generated_at: {book.generated_at}",
        f"- head_revision: `{book.head_revision or 'n/a'}`",
        f"- config_identical: **{book.config_identical}**"
        f"（drift={book.config_drift_count}）",
        "",
        "## 最近迁移",
        "",
    ]
    if not book.migrations:
        lines.append("_无迁移记录_")
        lines.append("")
    else:
        lines.append("| revision | down_revision | file | summary |")
        lines.append("|----------|---------------|------|---------|")
        for m in book.migrations:
            down = m.down_revision or "∅"
            lines.append(
                f"| `{m.revision}` | `{down}` | `{m.filename}` | {m.summary} |"
            )
        lines.append("")

    if book.config_drifts:
        lines.append("## 配置漂移")
        lines.append("")
        lines.append("| key | archive | runtime |")
        lines.append("|-----|---------|---------|")
        for d in book.config_drifts:
            lines.append(f"| `{d['key']}` | `{d['archive']}` | `{d['runtime']}` |")
        lines.append("")

    lines.append("## 回滚步骤")
    lines.append("")
    for i, s in enumerate(book.steps, 1):
        lines.append(f"{i}. {s}")
    lines.append("")
    lines.append("## 注意")
    lines.append("")
    for n in book.notes:
        lines.append(f"- {n}")
    lines.append("")
    return "\n".join(lines)


def handbook_to_json(book: RollbackHandbook) -> str:
    return json.dumps(book.as_dict(), ensure_ascii=False, indent=2)
