"""一键客户演示剧本（包 L）：演示租户 + 固定 5 步。

全部虚构数据；旁路只读；无真实密钥。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from zzgate.services.data_health import (
    assert_report_desensitized,
    build_data_health_report,
    report_to_json as health_to_json,
)
from zzgate.services.demo_tenant import DemoPack, build_demo_pack, write_demo_pack
from zzgate.services.m0_checklist import build_m0_checklist_report
from zzgate.services.metric_schema import METRIC_SCHEMA_VERSION, build_metric_schema

PLAYBOOK_VERSION = "2026.11.19.l1"
PLAYBOOK_STEPS = (
    "seed_demo",
    "data_health",
    "meta_schema",
    "sync_dry_run",
    "m0_checklist",
)


@dataclass
class PlaybookStepResult:
    step: str
    index: int
    ok: bool
    summary: str
    detail: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "index": self.index,
            "ok": self.ok,
            "summary": self.summary,
            "detail": dict(self.detail),
        }


@dataclass
class DemoPlaybookResult:
    playbook_version: str
    tenant_id: str
    tenant_code: str
    steps: list[PlaybookStepResult]
    ok: bool
    pack_path: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "playbook_version": self.playbook_version,
            "tenant_id": self.tenant_id,
            "tenant_code": self.tenant_code,
            "ok": self.ok,
            "pack_path": self.pack_path,
            "steps": [s.as_dict() for s in self.steps],
            "step_names": list(PLAYBOOK_STEPS),
        }

    def to_text(self) -> str:
        lines = [
            f"ZZGate 客户演示剧本 v{self.playbook_version}",
            f"tenant: {self.tenant_code} ({self.tenant_id})",
            f"ok: {self.ok}",
            "",
        ]
        for s in self.steps:
            mark = "OK" if s.ok else "FAIL"
            lines.append(f"  [{s.index}/5] {s.step}: {mark} — {s.summary}")
        if self.pack_path:
            lines.append(f"pack: {self.pack_path}")
        lines.append("")
        return "\n".join(lines)


def _step_seed(pack: DemoPack, out: Path | None) -> PlaybookStepResult:
    path: str | None = None
    if out is not None:
        path = str(write_demo_pack(out, pack))
    return PlaybookStepResult(
        step="seed_demo",
        index=1,
        ok=True,
        summary=f"演示包 products={len(pack.products)} docs={len(pack.docs)}",
        detail={
            "products": len(pack.products),
            "partners": len(pack.partners),
            "docs": len(pack.docs),
            "dead_letters": len(pack.dead_letters),
            "path": path,
            "fictional": True,
        },
    )


def _step_health(pack: DemoPack) -> PlaybookStepResult:
    report = build_data_health_report(
        tenant_code=pack.tenant_code,
        products=pack.products,
        partners=pack.partners,
        docs=pack.docs,
        lines=pack.lines,
        stock=pack.stock,
        dead_letters=pack.dead_letters,
        quality=pack.quality,
    )
    assert_report_desensitized(report)
    snap = report.as_dict()
    score = snap.get("score")
    return PlaybookStepResult(
        step="data_health",
        index=2,
        ok=True,
        summary=f"健康分 {score}（{snap.get('grade')}）",
        detail={
            "score": score,
            "grade": snap.get("grade"),
            "issues": len(snap.get("issues") or []),
            # 完整 JSON 可单独跑 data-health；剧本只带摘要
            "report_bytes": len(health_to_json(report)),
        },
    )


def _step_schema() -> PlaybookStepResult:
    schema = build_metric_schema()
    return PlaybookStepResult(
        step="meta_schema",
        index=3,
        ok=True,
        summary=f"口径版本 {METRIC_SCHEMA_VERSION}",
        detail={
            "metric_schema_version": schema.get("metric_schema_version"),
            "metrics": len(schema.get("metrics") or []),
            "fields": len(schema.get("fields") or []),
            "endpoints": len(schema.get("endpoints") or []),
        },
    )


def _step_sync_dry_run(tenant_id: str) -> PlaybookStepResult:
    from zzgate.adapters.gjp_sqlserver import GjpSqlServerAdapter
    from zzgate.repo.udm_store import MemoryUdmStore
    from zzgate.services.sync_dry_run import run_sync_dry_run

    root = Path(__file__).resolve().parents[3]
    mapping = root / "config" / "mapping.gjp.example.yaml"
    fixture = root / "examples" / "gjp_mock_rows.json"
    adapter = GjpSqlServerAdapter(mapping, mock_fixture=fixture)
    result = run_sync_dry_run(
        adapter=adapter,
        tenant_id=tenant_id,
        entity="doc_header",
        store=MemoryUdmStore(),
        sample_limit=3,
    )
    d = result.as_dict() if hasattr(result, "as_dict") else dict(result)
    return PlaybookStepResult(
        step="sync_dry_run",
        index=4,
        ok=True,
        summary=(
            f"dry-run insert={d.get('would_insert')} "
            f"update={d.get('would_update')} skip={d.get('would_skip')}"
        ),
        detail=d,
    )


def _step_m0(tenant_code: str) -> PlaybookStepResult:
    report = build_m0_checklist_report(
        tenant_code=tenant_code,
        checked_ids=["m0-01", "m0-02", "m0-03"],
        notes={"m0-01": "演示剧本预勾选"},
    )
    d = report.as_dict()
    return PlaybookStepResult(
        step="m0_checklist",
        index=5,
        ok=bool(d.get("ok") or d.get("checked_count", 0) >= 1),
        summary=f"M0 已勾选 {d.get('checked_count', 0)}/{d.get('total', 10)}",
        detail={
            "checked_count": d.get("checked_count"),
            "total": d.get("total"),
            "version": d.get("version") or d.get("checklist_version"),
        },
    )


def run_demo_playbook(
    *,
    out_pack: str | Path | None = None,
    include_quality_issues: bool = True,
    stop_on_error: bool = True,
    step_hooks: dict[str, Callable[[], None]] | None = None,
) -> DemoPlaybookResult:
    """执行固定 5 步客户演示剧本。"""
    pack = build_demo_pack(include_quality_issues=include_quality_issues)
    out_path = Path(out_pack) if out_pack else None
    steps: list[PlaybookStepResult] = []
    pack_path: str | None = None

    runners: list[tuple[str, Callable[[], PlaybookStepResult]]] = [
        ("seed_demo", lambda: _step_seed(pack, out_path)),
        ("data_health", lambda: _step_health(pack)),
        ("meta_schema", lambda: _step_schema()),
        ("sync_dry_run", lambda: _step_sync_dry_run(pack.tenant_id)),
        ("m0_checklist", lambda: _step_m0(pack.tenant_code)),
    ]

    ok_all = True
    for name, fn in runners:
        if step_hooks and name in step_hooks:
            step_hooks[name]()
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001 — 剧本要吞并记录
            result = PlaybookStepResult(
                step=name,
                index=len(steps) + 1,
                ok=False,
                summary=f"error: {exc}",
                detail={"error": str(exc)},
            )
        steps.append(result)
        if name == "seed_demo":
            pack_path = result.detail.get("path")
        if not result.ok:
            ok_all = False
            if stop_on_error:
                break

    return DemoPlaybookResult(
        playbook_version=PLAYBOOK_VERSION,
        tenant_id=pack.tenant_id,
        tenant_code=pack.tenant_code,
        steps=steps,
        ok=ok_all and len(steps) == 5 and all(s.ok for s in steps),
        pack_path=pack_path,
    )


__all__ = [
    "PLAYBOOK_VERSION",
    "PLAYBOOK_STEPS",
    "PlaybookStepResult",
    "DemoPlaybookResult",
    "run_demo_playbook",
]
