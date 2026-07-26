from __future__ import annotations

from typing import Any


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def compute_efficiency(
    hours: float,
    output_count: float,
    cfg: dict[str, Any],
    quality_hint: float = 0.7,
) -> float:
    """有效产出率 = (产出×质量) / 工时，并对过短工时打折。"""
    floor = float((cfg.get("efficiency") or {}).get("min_hours_floor") or 0.5)
    h = max(float(hours), floor)
    q = max(0.0, min(1.0, float(quality_hint)))
    effective_out = float(output_count) * q
    raw = effective_out / h
    if h < 4.0:
        raw *= h / 4.0
    return raw


def score_people(
    rows: list[dict[str, Any]],
    cfg: dict[str, Any],
    history_by_person: dict[str, list[float]] | None = None,
) -> list[dict[str, Any]]:
    """Compute efficiency, composite score, bonus share, and exit risk."""
    eff_cfg = cfg.get("efficiency") or {}
    weights = eff_cfg.get("weights") or {}
    w_eff = float(weights.get("efficiency", 0.35))
    w_out = float(weights.get("output_count", 0.35))
    w_q = float(weights.get("quality_hint", 0.15))
    w_c = float(weights.get("consistency", 0.15))

    bonus_cfg = cfg.get("bonus") or {}
    pool = float(bonus_cfg.get("monthly_pool_cny", 20000))
    min_score = float(bonus_cfg.get("min_score_to_bonus", 55))
    power = float(bonus_cfg.get("score_to_share_power", 1.2))

    term = cfg.get("termination") or {}
    warn_below = float(term.get("warn_score_below", 45))
    exit_below = float(term.get("suggest_exit_below", 30))
    min_reports = int(term.get("min_reports_for_exit", 3))

    history_by_person = history_by_person or {}

    enriched = []
    for r in rows:
        q = float(r.get("quality_hint") or 0.7)
        hours = float(r.get("hours") or 0)
        out = float(r.get("output_count") or 0)
        eff = compute_efficiency(hours, out, cfg, q)
        contribution = out * q
        enriched.append({**r, "efficiency": eff, "contribution": contribution, "quality_hint": q})

    max_eff = max((e["efficiency"] for e in enriched), default=1.0) or 1.0
    max_out = max((e["contribution"] for e in enriched), default=1.0) or 1.0

    scored = []
    for e in enriched:
        eff_n = e["efficiency"] / max_eff
        out_n = e["contribution"] / max_out
        q = e["quality_hint"]
        hist = history_by_person.get(e["person_name"]) or []
        if len(hist) >= 2:
            mean = sum(hist) / len(hist)
            var = sum((x - mean) ** 2 for x in hist) / len(hist)
            consistency = _clamp(1.0 - (var**0.5) / max(mean, 1.0), 0.0, 1.0)
        else:
            consistency = 0.7

        score = 100.0 * (w_eff * eff_n + w_out * out_n + w_q * q + w_c * consistency)
        # 质量过低直接封顶，避免「少报工时」挤进奖金池
        if q < 0.45:
            score = min(score, 38.0)
        # 有效工时过短且无高质量产出
        if float(e.get("hours") or 0) < 3 and q < 0.6:
            score = min(score, 35.0)
        score = _clamp(score)

        reports_n = len(hist) + 1
        if score < exit_below and reports_n >= min_reports:
            risk = "suggest_exit"
            advice = "连续人效偏低，建议约谈并评估是否不适合岗位；达到辞退观察线。"
        elif score < warn_below:
            risk = "warn"
            advice = "人效偏低，建议明确任务标准与复盘，暂不建议奖金。"
        else:
            risk = "normal"
            advice = "表现正常，可按贡献参与奖金分配。"

        scored.append(
            {
                "person_name": e["person_name"],
                "work_content": e.get("work_content") or "",
                "hours": float(e.get("hours") or 0),
                "output_count": float(e.get("output_count") or 0),
                "quality_hint": q,
                "efficiency": round(e["efficiency"], 3),
                "score": round(score, 1),
                "risk_level": risk,
                "advice": advice,
                "bonus_suggest": 0.0,
            }
        )

    eligible = [s for s in scored if s["score"] >= min_score and s["risk_level"] != "suggest_exit"]
    weights_share = [max(s["score"] - min_score, 0) ** power for s in eligible]
    total_w = sum(weights_share) or 1.0
    for s, w in zip(eligible, weights_share):
        s["bonus_suggest"] = round(pool * (w / total_w), 2)

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored
