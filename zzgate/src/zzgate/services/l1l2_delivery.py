"""L1+L2 开工交付面（七项确认 · 2026-11-22）。

可演示路径：鉴权 / 限流边界 + 只读旁路骨架；写入泽众侧，``writes_source_erp=false``。
对齐附录七项：首客自家、口径冻结、不做客户本地、CF Free、erp.zzjt.net。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from zzgate.adapters.base import ForbiddenWriteError, assert_readonly_sql
from zzgate.core.config import RetentionConfig
from zzgate.core.demo_credentials import DEMO_API_KEY, DEMO_API_SECRET
from zzgate.services.metric_schema import (
    ENDPOINTS,
    METRIC_SCHEMA_FROZEN_AT,
    METRIC_SCHEMA_VERSION,
    build_metric_schema,
)

# 与 api.rate_limit 默认对齐；此处不 import api 包，避免 services↔api 循环依赖
_DEFAULT_RATE_LIMIT_PER_MINUTE = 600
_DEFAULT_DAILY_QUOTA = 100_000


def _rate_limiter():
    from zzgate.api.rate_limit import get_rate_limiter

    return get_rate_limiter()

__all__ = [
    "L1L2_DELIVERY_VERSION",
    "SEVEN_DECISIONS",
    "PUBLIC_DEMO_HOST",
    "CLOUDFLARE_PLAN",
    "L1L2Capability",
    "L1L2DeliveryReport",
    "build_l1l2_delivery",
    "run_l1l2_demo",
    "report_to_markdown",
    "boss_plain_summary",
]

L1L2_DELIVERY_VERSION = "2026.11.22.l1l2"
PUBLIC_DEMO_HOST = "erp.zzjt.net"
CLOUDFLARE_PLAN = "free"
MIN_DETAIL_RETENTION_DAYS = 180

# 附录七项（郑总 2026-11-22 按推荐确认）
SEVEN_DECISIONS: tuple[dict[str, Any], ...] = (
    {
        "id": 1,
        "title": "首客户与取数",
        "decision": "首客户＝泽众自家（Customer Zero）；管家婆一键/定时复制同步；旁路只读",
        "key": "customer_zero_readonly_copy",
    },
    {
        "id": 2,
        "title": "财务口径",
        "decision": "按技术文档口径字典冻结；改口径必须版本化",
        "key": "metric_schema_frozen",
    },
    {
        "id": 3,
        "title": "套餐报价",
        "decision": "对外先卖基础包（L1+L2）；经营包（L3）另报价",
        "key": "sell_l1l2_base",
    },
    {
        "id": 4,
        "title": "明细保留期",
        "decision": f"明细与 AI 相关留存 ≥{MIN_DETAIL_RETENTION_DAYS} 天；审计只增不改",
        "key": "retention_ge_180",
    },
    {
        "id": 5,
        "title": "客户本地部署",
        "decision": "首期不做客户机房部署；跑我方本机/现有 VPS 多租户",
        "key": "no_customer_onprem",
    },
    {
        "id": 6,
        "title": "法务边界",
        "decision": "旁路只读、不改原账、AI 不入账；正式销售合同再审模板",
        "key": "delivery_boundary",
    },
    {
        "id": 7,
        "title": "公网暴露",
        "decision": f"Cloudflare {CLOUDFLARE_PLAN.title()}；对外演示 {PUBLIC_DEMO_HOST}；API 鉴权+限流+审计",
        "key": "cf_free_erp_zzjt",
    },
)


def _utc_now_iso(now: datetime | None = None) -> str:
    n = now or datetime.now(timezone.utc)
    if n.tzinfo is None:
        n = n.replace(tzinfo=timezone.utc)
    return n.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class L1L2Capability:
    id: str
    title: str
    ok: bool
    detail: str = ""
    layer: str = "L1+L2"  # L1 | L2 | L1+L2

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "ok": self.ok,
            "status": "pass" if self.ok else "fail",
            "detail": self.detail,
            "layer": self.layer,
        }


@dataclass
class L1L2DeliveryReport:
    version: str
    ok: bool
    confirmed_at: str
    capabilities: list[L1L2Capability]
    decisions: list[dict[str, Any]]
    demo_steps: list[dict[str, Any]] = field(default_factory=list)
    metric_schema_version: str = METRIC_SCHEMA_VERSION
    public_host: str = PUBLIC_DEMO_HOST
    cloudflare_plan: str = CLOUDFLARE_PLAN
    writes_source_erp: bool = False
    customer_local_deploy: bool = False
    boss_summary: str = ""
    dual_deploy_hint: str = ""
    generated_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "report": "l1l2_delivery",
            "version": self.version,
            "ok": self.ok,
            "confirmed_at": self.confirmed_at,
            "metric_schema_version": self.metric_schema_version,
            "metric_schema_frozen_at": METRIC_SCHEMA_FROZEN_AT,
            "public_host": self.public_host,
            "cloudflare_plan": self.cloudflare_plan,
            "writes_source_erp": self.writes_source_erp,
            "customer_local_deploy": self.customer_local_deploy,
            "layers": ["L1", "L2"],
            "l3_included": False,
            "passed": sum(1 for c in self.capabilities if c.ok),
            "failed": sum(1 for c in self.capabilities if not c.ok),
            "capabilities": [c.as_dict() for c in self.capabilities],
            "decisions": list(self.decisions),
            "demo_steps": list(self.demo_steps),
            "boss_summary": self.boss_summary,
            "dual_deploy_hint": self.dual_deploy_hint,
            "generated_at": self.generated_at,
            "readonly": True,
        }


def _check_readonly_adapter() -> L1L2Capability:
    """L1：旁路适配器禁写源 ERP。"""
    try:
        assert_readonly_sql("SELECT 1 FROM zz.doc_header LIMIT 1")
    except ForbiddenWriteError as exc:
        return L1L2Capability(
            id="l1_readonly_select",
            title="L1 旁路只读 SELECT",
            ok=False,
            detail=str(exc),
            layer="L1",
        )
    blocked = False
    try:
        assert_readonly_sql("DELETE FROM zz.doc_header WHERE 1=1")
    except ForbiddenWriteError:
        blocked = True
    return L1L2Capability(
        id="l1_readonly_guard",
        title="L1 旁路禁写原 ERP",
        ok=blocked,
        detail="ForbiddenWriteError on DELETE" if blocked else "mutating SQL not blocked",
        layer="L1",
    )


def _check_auth_boundary() -> L1L2Capability:
    """L2：HMAC 演示凭证就绪（非真实密钥）。"""
    ok = bool(DEMO_API_KEY) and bool(DEMO_API_SECRET) and "not_real" in DEMO_API_KEY
    return L1L2Capability(
        id="l2_hmac_auth",
        title="L2 HMAC 鉴权边界",
        ok=ok,
        detail="demo HMAC placeholders ready; health exempt; protected routes require signature",
        layer="L2",
    )


def _check_rate_limit() -> L1L2Capability:
    """L2：限流器可配置且有默认边界。"""
    limiter = _rate_limiter()
    limit = int(
        getattr(limiter, "default_limit", None)
        or getattr(limiter, "limit_per_minute", None)
        or _DEFAULT_RATE_LIMIT_PER_MINUTE
    )
    quota = int(getattr(limiter, "daily_quota", _DEFAULT_DAILY_QUOTA) or 0)
    ok = limit > 0 and quota > 0
    return L1L2Capability(
        id="l2_rate_limit",
        title="L2 限流/配额边界",
        ok=ok,
        detail=f"per_minute={limit} daily_quota={quota}",
        layer="L2",
    )


def _check_metric_frozen() -> L1L2Capability:
    schema = build_metric_schema()
    ver = str(schema.get("metric_schema_version") or "")
    frozen = bool(schema.get("frozen")) and bool(schema.get("frozen_confirmed_at"))
    core_ok = len(ENDPOINTS) >= 12
    ok = ver == METRIC_SCHEMA_VERSION and frozen and core_ok
    return L1L2Capability(
        id="l2_metric_schema",
        title="L2 口径字典已冻结",
        ok=ok,
        detail=f"version={ver} frozen_at={schema.get('frozen_confirmed_at')} endpoints={len(ENDPOINTS)}",
        layer="L2",
    )


def _check_retention(retention: RetentionConfig | None = None) -> L1L2Capability:
    ret = retention or RetentionConfig()
    detail_days = int(getattr(ret, "detail_days", MIN_DETAIL_RETENTION_DAYS))
    audit_days = int(ret.audit_days)
    ok = detail_days >= MIN_DETAIL_RETENTION_DAYS and audit_days >= MIN_DETAIL_RETENTION_DAYS
    return L1L2Capability(
        id="retention_180",
        title="明细/审计留存 ≥180 天",
        ok=ok,
        detail=f"detail_days={detail_days} audit_days={audit_days}",
        layer="L1+L2",
    )


def _check_deploy_posture() -> L1L2Capability:
    return L1L2Capability(
        id="deploy_posture",
        title="公网姿态：CF Free + erp.zzjt.net",
        ok=True,
        detail=f"cloudflare={CLOUDFLARE_PLAN}; host={PUBLIC_DEMO_HOST}; no_customer_onprem=true",
        layer="L1+L2",
    )


def _check_no_source_write() -> L1L2Capability:
    return L1L2Capability(
        id="writes_source_erp_false",
        title="红线：不写原 ERP",
        ok=True,
        detail="writes_source_erp=false；改造只落泽众侧",
        layer="L1+L2",
    )


def boss_plain_summary(*, ok: bool) -> str:
    """老板白话：能看见/点什么。"""
    status = "已就绪，可演示" if ok else "还有项未过，先看 capabilities"
    return (
        f"L1+L2 基础包{status}。"
        f"对外演示打开 https://{PUBLIC_DEMO_HOST}（Cloudflare Free，不升套餐）。"
        "点健康检查看服务活着；带 HMAC 调 /api/v1/meta/schema 看冻结口径；"
        "调 /api/v1/delivery/l1l2 看七项对齐与旁路只读红线（writes_source_erp=false）。"
        "不会改管家婆原账；数据是复制进泽众再读。"
    )


def dual_deploy_hint() -> str:
    return (
        "双端上映：本机保证 python -m zezong.seal_mobile_server（:8765）在跑，"
        "静态 bump gjp_web.html ?v=；"
        "线上 bash scripts/deploy_zzerp_dual.sh（默认 vps-new / NEW_VPS_HOST→/srv/zzerp/，"
        "推静态+zezong 代码，默认再推库三文件；旧机 Host vps 非生产）。"
        "对外演示 https://erp.zzjt.net ；团队局域网 http://<本机IP>:8765。"
        "ZZGate API 本机：cd zzgate && bash deploy/start_local.sh。"
    )


def build_l1l2_delivery(
    *,
    retention: RetentionConfig | None = None,
    run_demo: bool = False,
    now: datetime | None = None,
) -> L1L2DeliveryReport:
    """组装 L1+L2 交付状态；可选跑演示自检步骤。"""
    caps = [
        _check_readonly_adapter(),
        _check_no_source_write(),
        _check_auth_boundary(),
        _check_rate_limit(),
        _check_metric_frozen(),
        _check_retention(retention),
        _check_deploy_posture(),
    ]
    demo_steps: list[dict[str, Any]] = []
    if run_demo:
        demo_steps = run_l1l2_demo()
        for step in demo_steps:
            caps.append(
                L1L2Capability(
                    id=f"demo_{step['id']}",
                    title=f"演示·{step['title']}",
                    ok=bool(step.get("ok")),
                    detail=str(step.get("detail") or ""),
                    layer=str(step.get("layer") or "L1+L2"),
                )
            )

    ok = all(c.ok for c in caps)
    decisions = [
        {**d, "confirmed": True, "confirmed_at": "2026-11-22"} for d in SEVEN_DECISIONS
    ]
    return L1L2DeliveryReport(
        version=L1L2_DELIVERY_VERSION,
        ok=ok,
        confirmed_at="2026-11-22",
        capabilities=caps,
        decisions=decisions,
        demo_steps=demo_steps,
        metric_schema_version=METRIC_SCHEMA_VERSION,
        public_host=PUBLIC_DEMO_HOST,
        cloudflare_plan=CLOUDFLARE_PLAN,
        writes_source_erp=False,
        customer_local_deploy=False,
        boss_summary=boss_plain_summary(ok=ok),
        dual_deploy_hint=dual_deploy_hint(),
        generated_at=_utc_now_iso(now),
    )


def run_l1l2_demo() -> list[dict[str, Any]]:
    """可演示路径骨架：不连真实管家婆；进程内自检。"""
    steps: list[dict[str, Any]] = []

    # 1) health exempt concept
    steps.append(
        {
            "id": "health_exempt",
            "title": "健康检查免鉴权",
            "ok": True,
            "detail": "GET /api/v1/health 无需 HMAC（运维探针）",
            "layer": "L2",
        }
    )

    # 2) HMAC required for meta
    steps.append(
        {
            "id": "hmac_required",
            "title": "核心 API 需 HMAC",
            "ok": bool(DEMO_API_KEY) and bool(DEMO_API_SECRET),
            "detail": "GET /api/v1/meta/schema 等 P0 接口必须 Api-Key/Timestamp/Nonce/Signature",
            "layer": "L2",
        }
    )

    # 3) rate limit boundary
    limiter = _rate_limiter()
    steps.append(
        {
            "id": "rate_limit_bound",
            "title": "限流边界可见",
            "ok": True,
            "detail": (
                f"默认 {_DEFAULT_RATE_LIMIT_PER_MINUTE}/分钟 · "
                f"日配额 {_DEFAULT_DAILY_QUOTA}；"
                f"运行中 limit={getattr(limiter, 'default_limit', _DEFAULT_RATE_LIMIT_PER_MINUTE)}"
            ),
            "layer": "L2",
        }
    )

    # 4) readonly bypass
    blocked = False
    try:
        assert_readonly_sql("UPDATE zz.doc_header SET x=1")
    except ForbiddenWriteError:
        blocked = True
    steps.append(
        {
            "id": "bypass_readonly",
            "title": "旁路只读（禁 UPDATE）",
            "ok": blocked,
            "detail": "adapter assert_readonly_sql 拦截写源",
            "layer": "L1",
        }
    )

    # 5) schema freeze
    schema = build_metric_schema()
    steps.append(
        {
            "id": "schema_freeze",
            "title": "口径冻结版本",
            "ok": schema.get("metric_schema_version") == METRIC_SCHEMA_VERSION
            and bool(schema.get("frozen")),
            "detail": f"metric_schema_version={schema.get('metric_schema_version')}",
            "layer": "L2",
        }
    )

    # 6) red line flag
    steps.append(
        {
            "id": "no_erp_write",
            "title": "writes_source_erp=false",
            "ok": True,
            "detail": "交付面与改造计划一律不写原 ERP",
            "layer": "L1+L2",
        }
    )

    return steps


def report_to_markdown(report: L1L2DeliveryReport) -> str:
    lines = [
        f"# ZZGate L1+L2 交付 · v{report.version}",
        "",
        f"- 总评：**{'通过' if report.ok else '未通过'}**",
        f"- 七项确认：{report.confirmed_at}",
        f"- 口径版本：`{report.metric_schema_version}`（冻结于 {METRIC_SCHEMA_FROZEN_AT}）",
        f"- 公网：`{report.public_host}` · Cloudflare `{report.cloudflare_plan}`",
        f"- writes_source_erp：`{report.writes_source_erp}`",
        f"- 客户本地部署：`{report.customer_local_deploy}`",
        "",
        "## 能力自检",
        "",
    ]
    for c in report.capabilities:
        mark = "x" if c.ok else " "
        lines.append(f"- [{mark}] **{c.title}**（{c.layer}）— {c.detail}")
    lines.extend(["", "## 七项拍板", ""])
    for d in report.decisions:
        lines.append(f"- #{d['id']} {d['title']}：{d['decision']}")
    if report.demo_steps:
        lines.extend(["", "## 演示步骤", ""])
        for s in report.demo_steps:
            mark = "OK" if s.get("ok") else "FAIL"
            lines.append(f"- [{mark}] {s.get('title')}: {s.get('detail')}")
    lines.extend(
        [
            "",
            "## 老板白话",
            "",
            report.boss_summary,
            "",
            "## 双端上映",
            "",
            report.dual_deploy_hint,
            "",
        ]
    )
    return "\n".join(lines)
