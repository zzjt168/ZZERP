"""一键吸收管家婆：导出 + 落盘包 + 网页全量/增量 + 空明细补齐 + 订单状态重算。

给顶栏按钮 / API / 定时任务共用，返回老板可读摘要。
顶栏「吸收管家婆」默认 full_cover：把管家婆单据抬头与状态尽量完整覆盖进泽众。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import load_config


DEFAULT_LIVE_KINDS = [
    "outbound",
    "so",
    "inbound",
    "po",
    "sales_return",
    "purchase_return",
    "receipt",
    "payment",
    "other_expense",
    "other_in",
    "other_out",
]

DEFAULT_PENDING_KINDS = [
    "outbound",
    "sales_return",
    "purchase_return",
    "receipt",
    "payment",
    "other_expense",
    "other_in",
    "other_out",
]


def _sum_synced(block: dict[str, Any] | None) -> int:
    if not block:
        return 0
    n = 0
    for r in block.get("results") or []:
        if not isinstance(r, dict):
            continue
        n += int(r.get("synced") or r.get("headers") or r.get("details") or 0)
    return n


def boss_summary(result: dict[str, Any]) -> str:
    """给弹窗用的一句话。"""
    parts: list[str] = []
    snap = result.get("export") or {}
    erp = (snap.get("erp_import") or {}) if isinstance(snap, dict) else {}
    if erp:
        parts.append(f"导出商品 {erp.get('products', 0)}、往来 {erp.get('partners', 0)}")
    live = result.get("live") if isinstance(result.get("live"), dict) else None
    live_n = _sum_synced(live)
    if live_n:
        label = "全量单据" if result.get("full_cover") else "网页新单约"
        parts.append(f"{label} {live_n} 条")
    elif live and live.get("ok") and result.get("full_cover"):
        packs = live.get("results") or []
        hdr = sum(int(r.get("headers") or 0) for r in packs if isinstance(r, dict))
        if hdr:
            parts.append(f"全量覆盖抬头 {hdr} 条")
    pending_n = _sum_synced(result.get("pending") if isinstance(result.get("pending"), dict) else None)
    if pending_n:
        parts.append(f"补明细 {pending_n} 条")
    refresh = result.get("refresh") if isinstance(result.get("refresh"), dict) else None
    if refresh and refresh.get("ok"):
        parts.append(
            f"订单状态重算 {refresh.get('orders_refreshed') or refresh.get('refreshed') or 0}"
        )
    if result.get("session_ok") is False:
        parts.append("网页登录已过期，下次请再登一下管家婆")
    elif not parts:
        parts.append("没有新数据（已是最新）")
    cov = result.get("coverage") or []
    if isinstance(cov, list) and cov:
        bad = [c for c in cov if float(c.get("cover_pct") or 100) < 99.9]
        if bad:
            names = "、".join(str(c.get("kind")) for c in bad[:4])
            parts.append(f"还差明细：{names}")
        else:
            parts.append("进销退货费用明细齐了")
    return " · ".join(parts)


def coverage_rows(cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    from .erp_store import ErpStore

    cfg = cfg or load_config()
    store = ErpStore(cfg)
    kinds = [
        "po",
        "inbound",
        "so",
        "outbound",
        "sales_return",
        "purchase_return",
        "receipt",
        "payment",
        "other_expense",
        "other_in",
        "other_out",
    ]
    rows: list[dict[str, Any]] = []
    with store._conn() as con:  # noqa: SLF001
        for kind in kinds:
            total = con.execute(
                "SELECT COUNT(*) FROM documents WHERE doc_type=? AND status!='void'",
                (kind,),
            ).fetchone()[0]
            with_lines = con.execute(
                """
                SELECT COUNT(*) FROM documents d
                WHERE d.doc_type=? AND d.status!='void'
                  AND EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)
                """,
                (kind,),
            ).fetchone()[0]
            empty = int(total) - int(with_lines)
            pct = round(100.0 * with_lines / total, 1) if total else 100.0
            rows.append(
                {
                    "kind": kind,
                    "total": int(total),
                    "with_lines": int(with_lines),
                    "empty": empty,
                    "cover_pct": pct,
                }
            )
    return rows


def one_click_absorb(
    cfg: dict[str, Any] | None = None,
    *,
    do_export: bool = True,
    do_pull: bool = True,
    do_live: bool = True,
    do_pending: bool = True,
    do_refresh_states: bool = True,
    full_cover: bool = False,
    live_kinds: list[str] | None = None,
    pending_kinds: list[str] | None = None,
    pagesize: int = 40,
    detail_limit: int = 15,
    pending_limit: int = 120,
    workers: int = 6,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    """导出吸收 + 落盘包 + 网页列表 + 空明细补齐 + 订单状态重算。

    full_cover=True（顶栏按钮）：翻页拉全量列表覆盖单据状态，再大力补明细。
    """
    cfg = cfg or load_config()
    if full_cover:
        pagesize = max(int(pagesize or 40), 100)
        # 0 = live 阶段尽量多拉详情；其余靠 pending 扫空明细
        if detail_limit is None or int(detail_limit) < 40:
            detail_limit = 80
        pending_limit = max(int(pending_limit or 120), 800)
        date_from = date_from or "2020-01-01"
        date_to = date_to or "2035-01-01"
    else:
        date_from = date_from or "2026-01-01"
        date_to = date_to or "2035-01-01"

    out: dict[str, Any] = {
        "ok": True,
        "at": datetime.now().isoformat(timespec="seconds"),
        "session_ok": False,
        "full_cover": bool(full_cover),
    }

    from .gjp_web_client import load_session, sync_from_pull, sync_live, sync_pending_details

    sess = load_session(cfg)
    out["session_ok"] = bool(sess.get("token") and sess.get("esn"))

    if do_export:
        try:
            from .graspishop_bridge import absorb_graspishop_exports
            from .gjp_seed_cash_lines import seed_cash_doc_lines

            out["export"] = absorb_graspishop_exports(cfg)
            out["cash"] = seed_cash_doc_lines(cfg)
        except Exception as e:  # noqa: BLE001
            out["export"] = {"ok": False, "error": str(e)[:200]}

    if do_pull:
        try:
            out["pull"] = sync_from_pull(cfg)
        except Exception as e:  # noqa: BLE001
            out["pull"] = {"ok": False, "error": str(e)[:200]}

    if do_live and out["session_ok"]:
        try:
            out["live"] = sync_live(
                cfg,
                kinds=list(live_kinds or DEFAULT_LIVE_KINDS),
                pagesize=pagesize,
                detail_limit=detail_limit,
                date_from=date_from,
                date_to=date_to,
                full_cover=bool(full_cover),
            )
        except Exception as e:  # noqa: BLE001
            out["live"] = {"ok": False, "error": str(e)[:200]}
    elif do_live:
        out["live"] = {"ok": False, "skipped": True, "error": "无网页会话"}

    live_block = out.get("live") if isinstance(out.get("live"), dict) else {}
    session_dead = bool(live_block.get("session_expired")) or (
        "登录已经失效" in str(live_block.get("error") or "")
    )
    if session_dead:
        out["session_ok"] = False

    if do_pending and out["session_ok"] and not session_dead:
        try:
            out["pending"] = sync_pending_details(
                cfg,
                kinds=list(pending_kinds or DEFAULT_PENDING_KINDS),
                limit_per_kind=pending_limit,
                workers=workers,
            )
        except Exception as e:  # noqa: BLE001
            out["pending"] = {"ok": False, "error": str(e)[:200]}
    elif do_pending:
        out["pending"] = {
            "ok": False,
            "skipped": True,
            "error": "会话失效" if session_dead else "无网页会话",
            "session_expired": bool(session_dead),
        }

    # 会话已死时不要再重算上万订单状态（假成功路径曾在这里空转很久）
    if do_refresh_states and not session_dead:
        try:
            from .erp_store import ErpStore

            out["refresh"] = ErpStore(cfg).refresh_all_order_exec_states(limit=50000)
        except Exception as e:  # noqa: BLE001
            out["refresh"] = {"ok": False, "error": str(e)[:200]}
    elif do_refresh_states and session_dead:
        out["refresh"] = {"ok": False, "skipped": True, "error": "会话失效，跳过状态重算"}

    out["coverage"] = coverage_rows(cfg)
    out["summary"] = boss_summary(out)

    # 落盘最近一次一键结果（无密钥）
    try:
        hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        path = hub / "_系统" / "last_one_click_absorb.json"
        safe = {
            k: v
            for k, v in out.items()
            if k not in {"export"}  # export 可能很大
        }
        # 精简 export
        if isinstance(out.get("export"), dict):
            safe["export"] = {
                "ok": out["export"].get("ok", True),
                "erp_import": (out["export"].get("erp_import") or {}),
                "counts": out["export"].get("counts"),
                "files_n": len(out["export"].get("files") or []),
            }
        path.write_text(json.dumps(safe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out["report_path"] = str(path)
    except Exception:  # noqa: BLE001
        pass

    # 任一步致命失败才 ok=False；导出目录空不算失败
    # 新逻辑：只要导出成功就算成功（管家婆 iShop 不支持在线 API，live/pending 失败可接受）
    live = out.get("live") if isinstance(out.get("live"), dict) else {}
    pending = out.get("pending") if isinstance(out.get("pending"), dict) else {}
    export_ok = bool(out.get("export") and not out.get("export", {}).get("error"))
    
    # 导出成功即算成功（iShop 不支持在线 API 是已知限制）
    if export_ok:
        out["ok"] = True
        # 如果 session 失效，标记 session_ok=False，但不影响整体成功
        if live.get("session_expired") or pending.get("session_expired"):
            out["session_ok"] = False
        return out
    
    # 导出失败则需要 live/pending 至少有一个成功
    if live.get("session_expired") or pending.get("session_expired"):
        out["ok"] = False
        out["session_ok"] = False
    elif live.get("ok") is False and pending.get("ok") is False:
        out["ok"] = False
    return out


def incremental_sync(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """定时任务：跳过 Excel 导出，只做网页增量 + 空明细。"""
    out = one_click_absorb(
        cfg,
        do_export=False,
        do_pull=True,
        do_live=True,
        do_pending=True,
        do_refresh_states=True,
        full_cover=False,
        pagesize=30,
        detail_limit=12,
        pending_limit=80,
    )
    return _catch_up_sales_gaps(cfg, out)


def _catch_up_sales_gaps(cfg: dict[str, Any] | None, out: dict[str, Any]) -> dict[str, Any]:
    """增量只拉最新一页，历史缺口永远补不上；这里按单号流水号发现缺口并翻页补拉。"""
    if not out.get("session_ok"):
        return out
    try:
        from .gjp_gap_audit import catch_up, gap_summary

        res = catch_up(cfg)
        out["gap_catchup"] = {
            "ok": bool(res.get("ok")),
            "before": gap_summary(res.get("before") or {}),
            "after": gap_summary(res.get("after") or {}),
        }
        if res.get("session_expired"):
            out["session_ok"] = False
        elif out["gap_catchup"]["before"]:
            out["summary"] = f"{out.get('summary', '')} · 销售单缺口补拉：{out['gap_catchup']['before']}".strip(" ·")
        left = out["gap_catchup"]["after"]
        if left:
            out["summary"] = f"{out.get('summary', '')} · 仍缺：{left}".strip(" ·")
    except Exception as e:  # noqa: BLE001
        out["gap_catchup"] = {"ok": False, "error": str(e)[:200]}
    return out
