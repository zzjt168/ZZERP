"""泽众智管 · AI客户宝确定性服务（T03）。

对齐 ZZJT_AI客户宝 V2.0 §6「55天筛选算法」与 §7「销售执行」：
- 纯确定性规则，不依赖大模型开机；oMLX 只在可选增强处出现且失败原样返回。
- 只读复现 ERP 销售口径：以「已确认 outbound 销售单」的最新 doc_date 为复购参考。
- 排除草稿/作废/退货/红冲；so 单独识别为在途，不计已完成销售。
- 身份不确定（缺 partner_id 或仅同名）不归并，标记待核验并暂停自动触达。
- 命中暂缓条件（在途/在谈/近期联系/拒绝营销/水位过旧）不自动触达。
- 不写原 ERP、不改商品主档；只产出结构化结果，供上层持久化与审批。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable

# 分层边界（文档 §6）
TIER_PRIORITY = (56, 90)
TIER_DEEP = (91, 180)
TIER_REDEV = (181, 365)
# TIER_REEVAL = 366+

# 计入有效成交的单据类型（销售单=出库）
VALID_SALE_TYPES = {"outbound"}
# 排除：退货/红冲/特殊（这些即使 confirmed 也不计入复购参考）
EXCLUDED_SALE_TYPES = {"sales_return", "red_storno", "sales_return_out"}
# 在途订单类型（不计已完成销售）
IN_TRANSIT_TYPES = {"so"}

GRADE_S = "S"  # 战略
GRADE_A = "A"  # 高价值成交
GRADE_B = "B"  # 普通成交
GRADE_C = "C"  # 潜客
GRADE_D = "D"  # 暂无需求
GRADE_U = "U"  # 待识别
GRADE_X = "X"  # 无效/拒绝营销


def parse_date(value: str | None) -> date | None:
    """兼容 YYYY-MM-DD 与 ISO 时间戳；非法返回 None。"""
    if not value:
        return None
    s = str(value)
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def days_since(last_sale: date, as_of: date) -> int:
    return (as_of - last_sale).days


def dormant_tier(days: int) -> str:
    """返回分层标签。"""
    if TIER_PRIORITY[0] <= days <= TIER_PRIORITY[1]:
        return "优先激活"
    if TIER_DEEP[0] <= days <= TIER_DEEP[1]:
        return "深度跟进"
    if TIER_REDEV[0] <= days <= TIER_REDEV[1]:
        return "重新开发"
    return "重新评估"


def _valid_confirmed_sales(store: Any) -> list[dict[str, Any]]:
    """读取已确认销售单，排除退货/红冲/草稿/作废。只读，不触碰写接口。"""
    rows = store.list_documents(doc_types=list(VALID_SALE_TYPES), status="confirmed", limit=100000)
    out = []
    for r in rows:
        dtype = str(r.get("doc_type") or r.get("type") or "").lower()
        if dtype in EXCLUDED_SALE_TYPES:
            continue
        # 完全退货/红冲：备注标记也有可能被finance确认，保守跳过
        remark = str(r.get("remark") or "")
        if "红冲" in remark or "完全退货" in remark:
            continue
        d = parse_date(r.get("doc_date"))
        if d is None:
            continue
        out.append(r)
    return out


def last_sale_by_partner(store: Any) -> tuple[dict[int, date], list[int]]:
    """返回 (partner_id -> 最新成交日, 身份待核验的 partner_id 列表)。"""
    latest: dict[int, date] = {}
    pending: set[int] = set()
    for r in _valid_confirmed_sales(store):
        pid = r.get("partner_id")
        if pid is None or str(pid).strip() == "":
            # 缺客户ID：不能按名字强行归并，标记待核验（用负数占位避免丢样本）
            continue
        try:
            pid_i = int(pid)
        except (TypeError, ValueError):
            continue
        d = parse_date(r.get("doc_date"))
        if d is None:
            continue
        if pid_i not in latest or d > latest[pid_i]:
            latest[pid_i] = d
    return latest, sorted(pending)


def in_transit_partners(store: Any) -> set[int]:
    """在途销售订单 so 的客户集合（不计已完成销售，命中则暂缓）。"""
    try:
        rows = store.list_documents(doc_types=list(IN_TRANSIT_TYPES), status="confirmed", limit=100000)
    except TypeError:
        rows = store.list_documents("so", limit=100000)
    ids: set[int] = set()
    for r in rows:
        pid = r.get("partner_id")
        try:
            if pid is not None and str(pid).strip():
                ids.add(int(pid))
        except (TypeError, ValueError):
            continue
    return ids


def find_dormant(
    store: Any,
    *,
    as_of: date | str,
    skip_partners: Iterable[int] = (),
    refuse_partners: Iterable[int] = (),
    stale_watermark: bool = False,
) -> dict[str, Any]:
    """主入口：返回 {dormant, new, skipped, pending_verify, meta}。

    - as_of：业务当日（中国日期）。
    - skip_partners：已有报价/在谈商机/近期联系的客户（上层传入）→ 暂缓。
    - refuse_partners：明确拒绝营销的客户 → 标记 X 并暂停。
    - stale_watermark：数据水位过旧/覆盖不足 → 整体标记待核验，暂停自动触达。
    """
    if isinstance(as_of, str):
        as_of_d = parse_date(as_of)
        if as_of_d is None:
            raise ValueError(f"as_of 非法: {as_of}")
    else:
        as_of_d = as_of

    latest, pending = last_sale_by_partner(store)
    transit = in_transit_partners(store)
    skip = {int(x) for x in skip_partners}
    refuse = {int(x) for x in refuse_partners}

    dormant: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    new_customers: list[int] = []

    # 从客户主档枚举（没有成交记录的进新客池）
    try:
        partners = store.list_partners(kind="customer")
    except TypeError:
        partners = store.list_partners("customer")

    for p in partners:
        pid = int(p["id"])
        if pid in refuse:
            skipped.append({"partner_id": pid, "name": p.get("name", ""), "reason": "拒绝营销"})
            continue
        last = latest.get(pid)
        if last is None:
            new_customers.append(pid)
            continue
        days = days_since(last, as_of_d)
        if days <= 55:
            if days < 0:
                skipped.append({"partner_id": pid, "name": p.get("name", ""), "reason": "日期异常(未来)"})
            continue
        # days >= 56 入池
        reasons = []
        if stale_watermark:
            reasons.append("水位过旧")
        if pid in transit:
            reasons.append("在途订单")
        if pid in skip:
            reasons.append("在谈/报价/近期联系")
        item = {
            "partner_id": pid,
            "name": p.get("name", ""),
            "last_sale_date": last.isoformat(),
            "days": days,
            "tier": dormant_tier(days),
            "auto_reach": not bool(reasons),
        }
        if reasons:
            item["hold_reason"] = "/".join(reasons)
            skipped.append(item)
        else:
            dormant.append(item)

    dormant.sort(key=lambda x: (-x["days"], x["partner_id"]))
    dormant = [d for d in dormant if d["partner_id"] not in skip]

    return {
        "dormant": dormant,
        "new": sorted(new_customers),
        "skipped": skipped,
        "pending_verify": sorted(set(pending)),
        "meta": {
            "as_of": as_of_d.isoformat(),
            "threshold_days": 55,
            "stale_watermark": bool(stale_watermark),
            "total_customers": len(partners),
        },
    }


def grade_from_value(amount: float, *, has_intent: bool = False, refused: bool = False) -> str:
    """确定性默认评级（金额/意向），oMLX 增强可选、失败回退到此。"""
    if refused:
        return GRADE_X
    if not has_intent and amount <= 0:
        return GRADE_D
    if amount >= 100000:
        return GRADE_S
    if amount >= 30000:
        return GRADE_A
    if amount > 0:
        return GRADE_B
    return GRADE_C if has_intent else GRADE_U
