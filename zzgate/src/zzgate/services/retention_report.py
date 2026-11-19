"""合规保留策略执行报告（包 U）。

封装包 H 清理预览（默认 dry-run）为可交付合规报告。
旁路只读；无真实密钥；默认不真正删除。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from zzgate.services.retention_cleanup import (
    DEFAULT_AUDIT_RETENTION_DAYS,
    DEFAULT_DEAD_LETTER_RETENTION_DAYS,
    RetentionCleanupReport,
    RetentionSettings,
    run_retention_cleanup,
)

RETENTION_REPORT_VERSION = "2026.11.19.u1"


@dataclass
class RetentionPolicyExecutionReport:
    """合规保留策略执行/预览报告。"""

    version: str
    policy: dict[str, Any]
    execution: dict[str, Any]
    compliant: bool
    dry_run: bool
    generated_at: str
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "policy": dict(self.policy),
            "execution": dict(self.execution),
            "compliant": self.compliant,
            "dry_run": self.dry_run,
            "generated_at": self.generated_at,
            "notes": list(self.notes),
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, indent=2) + "\n"

    def to_markdown(self) -> str:
        mode = "预览（dry-run）" if self.dry_run else "已执行删除"
        status = "合规" if self.compliant else "需关注"
        audit = self.execution.get("audit") or {}
        dlq = self.execution.get("dead_letters") or {}
        lines = [
            "# ZZGate 合规保留策略执行报告",
            "",
            f"- 版本：`{self.version}`",
            f"- 模式：{mode}",
            f"- 结论：**{status}**",
            f"- 生成：{self.generated_at}",
            "",
            "## 策略",
            "",
            f"- 审计保留：{self.policy.get('audit_days')} 天",
            f"- 死信保留：{self.policy.get('dead_letter_days')} 天",
            "",
            "## 清理结果",
            "",
            "| 桶 | 匹配 | 删除 | cutoff |",
            "|----|------|------|--------|",
            f"| audit | {audit.get('matched')} | {audit.get('deleted')} | {audit.get('cutoff')} |",
            f"| dead_letters | {dlq.get('matched')} | {dlq.get('deleted')} | {dlq.get('cutoff')} |",
            "",
        ]
        if self.notes:
            lines.append("## 说明")
            lines.append("")
            for n in self.notes:
                lines.append(f"- {n}")
            lines.append("")
        return "\n".join(lines)


def build_retention_policy_report(
    *,
    audit_store: Any,
    dead_letter_store: Any,
    settings: RetentionSettings | None = None,
    dry_run: bool | None = None,
    now: datetime | None = None,
    cleanup: RetentionCleanupReport | None = None,
) -> RetentionPolicyExecutionReport:
    """基于保留清理预览结果生成合规报告。"""
    cfg = settings or RetentionSettings()
    report = cleanup or run_retention_cleanup(
        audit_store=audit_store,
        dead_letter_store=dead_letter_store,
        settings=cfg,
        dry_run=dry_run,
        now=now,
    )
    effective_dry = report.dry_run
    now_dt = now or datetime.now(timezone.utc)
    generated = (
        now_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if now_dt.tzinfo
        else now_dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    # 策略执行「合规」：清理跑通 + 默认 dry-run 时 matched 可计；apply 时 deleted==matched
    audit_ok = (
        report.audit.matched == report.audit.deleted
        if not effective_dry
        else True
    )
    dlq_ok = (
        report.dead_letters.matched == report.dead_letters.deleted
        if not effective_dry
        else True
    )
    compliant = bool(report.ok and audit_ok and dlq_ok)

    notes = [
        "旁路只读；默认 dry-run 只预览不删",
        "无真实密钥 / 连接串",
        f"审计默认保留 {DEFAULT_AUDIT_RETENTION_DAYS} 天；"
        f"死信默认 {DEFAULT_DEAD_LETTER_RETENTION_DAYS} 天",
    ]
    if effective_dry:
        notes.append(
            f"预览将清理 audit={report.audit.matched}、"
            f"dead_letters={report.dead_letters.matched} 条"
        )
    else:
        notes.append(
            f"已删除 audit={report.audit.deleted}、"
            f"dead_letters={report.dead_letters.deleted} 条"
        )

    return RetentionPolicyExecutionReport(
        version=RETENTION_REPORT_VERSION,
        policy={
            "audit_days": report.audit.retention_days,
            "dead_letter_days": report.dead_letters.retention_days,
            "default_dry_run": True,
        },
        execution=report.as_dict(),
        compliant=compliant,
        dry_run=effective_dry,
        generated_at=generated,
        notes=notes,
    )


__all__ = [
    "RETENTION_REPORT_VERSION",
    "RetentionPolicyExecutionReport",
    "build_retention_policy_report",
]
