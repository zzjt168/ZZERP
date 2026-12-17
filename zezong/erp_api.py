"""泽众 ERP HTTP API —— 供手机端 / 外部应用调用。

路由（需登录，Header: X-Zezong-Token）：
  GET  /api/erp/search?q=           # 全局搜：单号/商品/客户
  GET  /api/erp/low-stock           # 库存预警列表
  POST /api/erp/webhooks/test       # Webhook 试推（骨架）
  GET  /api/erp/menu
  GET  /api/erp/warehouses
  GET  /api/erp/operators
  POST /api/erp/operators            # upsert
  POST /api/erp/operators/delete     {account}  # 所有权帐号委外审计不可删
  POST /api/erp/operators/reset-password {account}
  POST /api/erp/operators/enable     {account, enabled}
  GET  /api/erp/posts/{code}/permissions
  GET  /api/erp/salespeople?q=
  POST /api/erp/salespeople          {id?, code?, name, ...}
  POST /api/erp/salespeople/delete   {id}
  POST /api/erp/salespeople/move     {id, direction: up|down|top}
  GET  /api/erp/archives/{kind}?q=&category=   # settle|expense|income|acct|warehouse|logistics|address
  POST /api/erp/archives/{kind}                # upsert
  POST /api/erp/archives/{kind}/delete         {id}
  POST /api/erp/archives/{kind}/move           {id, direction}
  POST /api/erp/archives/{kind}/child          {parent_id, name?, code?}
  GET  /api/erp/partner-balances?kind=customer|supplier
  GET  /api/erp/order-exec?type=po|so
  GET  /api/erp/analysis?kind=sales|purchase&period=month
  GET  /api/erp/inventory?q=
  GET  /api/erp/partners?kind=customer|supplier
  GET  /api/erp/products?q=&category=&only_enabled=1&limit=&offset=
  GET  /api/erp/products/{id}
  GET  /api/erp/product-categories
  GET  /api/erp/item/{id}
  POST /api/erp/partners      {id?, name, kind?, contact?, phone?, note?}  # 有 id 则按 id 改档不串档
  POST /api/erp/warehouses    {name}
  POST /api/erp/products      商品新建/保存（含多单位/价格/预警）
  POST /api/erp/docs          {type, partner, warehouse?, lines?, amount?, note?}
  POST /api/erp/docs/update   {id, partner?, warehouse?, lines?, amount?, note?}  # 仅草稿
  POST /api/erp/docs/confirm  {id}
  POST /api/erp/docs/void     {id}
  POST /api/erp/docs/red-storno {id}  # 红冲：生成红字对冲单（≠退货≠删除）
  POST /api/erp/docs/return-from-order {id, convert_qtys?}  # 退货：开销退/进退（订单或销售/进货单）
  POST /api/erp/absorb        {}  # 一键：导出+pull+live+pending
  GET  /api/erp/stock/cost-recalc?dry=1
  POST /api/erp/stock/cost-recalc   {dry_run?}
  POST /api/erp/stock/closing       {}  # 结存快照
  GET  /api/erp/stock/closing       # 结存历史 + 最近明细 + 当前账面预览（只读）
  POST /api/erp/stock/cost-recalc   {dry_run?, backup?}  # backup=true：重算前自动打备份点
  GET  /api/erp/system/backups | restore-preview?id= | init-status | init-preview?mode=   # 仅老板（erp.operators）
  POST /api/erp/system/backups {label?} | /restore {id,confirm,ack} | /init {mode,confirm,db_name,ack_*}
  POST /api/erp/gjp/live_sync {mode:auto|pull|live|pending, kinds?, pagesize?}
  POST /api/erp/gjp/session   {token, esn}  # 本机保存网页会话（*.local.json）
  POST /api/erp/gjp/goods_list / goods_categories / goods_detail
"""
from __future__ import annotations

from typing import Any

from .erp_menu import company_name, find_item, menu_for_api
from .erp_store import DOC_TYPES, ErpStore, OrderHouseBlockError
from .goods_store import GoodsStore


def _store(cfg: dict[str, Any]) -> ErpStore:
    """进程内按库路径单例，避免每个请求都跑 _migrate（并发会踩 inventory_mw 竞态断连）。"""
    import threading

    from .erp_store import erp_db_path

    key = str(erp_db_path(cfg))
    cache: dict[str, ErpStore] | None = getattr(_store, "_cache", None)
    lock: threading.Lock | None = getattr(_store, "_lock", None)
    if cache is None or lock is None:
        cache = {}
        lock = threading.Lock()
        setattr(_store, "_cache", cache)
        setattr(_store, "_lock", lock)
    with lock:
        hit = cache.get(key)
        if hit is not None:
            return hit
        store = ErpStore(cfg)
        cache[key] = store
        return store


def _goods(cfg: dict[str, Any]) -> GoodsStore:
    return GoodsStore(cfg)


def _q1(query: dict[str, list[str]], key: str, default: str = "") -> str:
    return (query.get(key) or [default])[0]


def _system_owner_only(user: str) -> dict[str, Any] | None:
    from .erp_rbac import has_perm

    if not has_perm(user, "erp.operators"):
        return {"ok": False, "error": "仅老板可操作账套备份 / 还原 / 初始化", "need": "erp.operators"}
    return None


def _system_get(path: str, query: dict[str, list[str]], cfg: dict[str, Any], user: str) -> dict[str, Any]:
    from . import backup_store as bk

    denied = _system_owner_only(user)
    if denied:
        return denied
    try:
        if path == "/api/erp/system/backups":
            return {
                "ok": True,
                "rows": bk.list_backups(cfg),
                "current": bk.live_summary(cfg),
                "events": bk.recent_events(cfg, 20),
                "restore_confirm": bk.RESTORE_CONFIRM,
                "user": user,
            }
        if path == "/api/erp/system/backups/restore-preview":
            return {"ok": True, **bk.restore_preview(cfg, _q1(query, "id")), "restore_confirm": bk.RESTORE_CONFIRM, "user": user}
        if path == "/api/erp/system/init-status":
            return {"ok": True, **bk.init_status(cfg), "user": user}
        if path == "/api/erp/system/init-preview":
            return {"ok": True, **bk.init_preview(cfg, _q1(query, "mode", "business")), "user": user}
    except bk.BackupError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "未知系统接口"}


def _system_post(path: str, body: dict[str, Any], cfg: dict[str, Any], user: str) -> dict[str, Any]:
    from . import backup_store as bk

    denied = _system_owner_only(user)
    if denied:
        return denied
    try:
        if path == "/api/erp/system/backups":
            return {"ok": True, "backup": bk.create_backup(cfg, kind="manual", label=str(body.get("label") or ""), user=user), "user": user}
        if path == "/api/erp/system/backups/restore":
            out = bk.restore_backup(cfg, str(body.get("id") or ""), confirm=str(body.get("confirm") or ""), ack=bool(body.get("ack")), user=user)
            return {"ok": True, **out, "user": user}
        if path == "/api/erp/system/init":
            out = bk.system_init(
                cfg,
                str(body.get("mode") or ""),
                confirm=str(body.get("confirm") or ""),
                db_name=str(body.get("db_name") or ""),
                ack_business=bool(body.get("ack_business")),
                ack_archives=bool(body.get("ack_archives")),
                user=user,
            )
            return {"ok": True, **out, "user": user}
    except bk.BackupError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": False, "error": "未知系统接口"}


def handle_erp_get(
    path: str,
    query: dict[str, list[str]],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any]:
    from .erp_rbac import require_perm

    # AI Organization Center（只读 · 与业务解耦）
    if path.startswith("/api/erp/ai-center"):
        from .ai_center_api import handle_ai_center_get

        out = handle_ai_center_get(path, query, user)
        if out is not None:
            return out

    if path == "/api/erp/menu":
        return menu_for_api(cfg, user=user)

    if path == "/api/erp/rbac":
        from .erp_rbac import session_rbac

        return {"ok": True, "user": user, **session_rbac(user)}

    if path == "/api/erp/search":
        q = _q1(query, "q").strip()
        if len(q) < 1:
            return {"ok": True, "q": q, "docs": [], "products": [], "partners": [], "user": user}
        store = _store(cfg)
        ql = q.lower()
        all_docs = [
            r
            for r in store.list_documents(limit=200)
            if ql in str(r.get("doc_no") or "").lower()
            or ql in str(r.get("partner_name") or "").lower()
            or ql in str(r.get("remark") or "").lower()
        ]
        exact_doc = next(
            (r for r in all_docs if str(r.get("doc_no") or "").lower() == ql),
            None,
        )
        docs = all_docs[:12]
        if exact_doc:
            # 精确单号置顶
            docs = [exact_doc] + [r for r in docs if r.get("id") != exact_doc.get("id")]
            docs = docs[:12]
        products = []
        try:
            products = (_goods(cfg).list_products(q=q, limit=12, offset=0).get("rows") or [])[:12]
        except Exception:  # noqa: BLE001
            products = []
        partners = [
            r
            for r in store.list_partners(None)
            if ql in str(r.get("name") or "").lower()
            or ql in str(r.get("phone") or "").lower()
        ][:12]
        return {
            "ok": True,
            "q": q,
            "exact_doc": exact_doc,
            "docs": docs,
            "products": products,
            "partners": partners,
            "user": user,
        }

    if path == "/api/erp/last-price":
        store = _store(cfg)
        try:
            from .os_settings import bring_last_price_enabled

            if not bring_last_price_enabled(store):
                return {"ok": True, "enabled": False, "price": None, "note": "基础设置未启用「默认带入上次价格」"}
            side = _q1(query, "side", "sell") or "sell"
            partner_id = int(_q1(query, "partner_id", "0") or 0) or None
            product_id = int(_q1(query, "product_id", "0") or 0) or None
            data = store.last_trade_price(
                doc_side=side,
                partner_id=partner_id,
                partner_name=_q1(query, "partner", "") or "",
                product_id=product_id,
                sku=_q1(query, "sku", "") or "",
            )
            if isinstance(data, dict):
                data["enabled"] = True
            return data
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/price-history":
        store = _store(cfg)
        try:
            side = _q1(query, "side", "sell") or "sell"
            partner_id = int(_q1(query, "partner_id", "0") or 0) or None
            product_id = int(_q1(query, "product_id", "0") or 0) or None
            limit = int(_q1(query, "limit", "8") or 8)
            return store.trade_price_history(
                doc_side=side,
                partner_id=partner_id,
                partner_name=_q1(query, "partner", "") or "",
                product_id=product_id,
                sku=_q1(query, "sku", "") or "",
                limit=limit,
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/low-stock":
        limit = int(_q1(query, "limit", "50") or 50)
        store = _store(cfg)
        rows = store.low_stock_rows(limit=max(1, min(limit, 2000)))
        # 总数不能被 limit 截断（首页横幅要对齐管家婆「有 N 个商品低于预警线」）
        count = int(store._low_stock_count() or len(rows))
        return {"ok": True, "rows": rows, "count": count, "threshold": 10, "user": user}

    if path == "/api/erp/overview":
        store = _store(cfg)
        _PERIODS = {"all", "today", "yesterday", "week", "month", "quarter", "year"}
        period = _q1(query, "period", "all") or "all"
        if period not in _PERIODS:
            period = "all"
        recent_period = _q1(query, "recent_period", period) or period
        if recent_period not in _PERIODS:
            recent_period = period
        lite = (_q1(query, "lite", "") or "").strip() in ("1", "true", "yes")
        d = store.dashboard(period=period, lite=lite, user=user)
        revenue = float(d.get("sales_amt") or 0)
        sales_cost = float(d.get("sales_cost") or 0)
        expense_amt = float(d.get("expense_amt") or 0)
        profit_amt = float(d.get("profit_amt") or 0)
        kpi = {
            "draft": d.get("draft"),
            "stock_skus": d.get("stock_skus"),
            "stock_qty": d.get("stock_qty"),
            "doc_counts": d.get("counts"),
            "product_count": d.get("product_count"),
            # 管家婆首页四卡：收入 / 销售成本 / 费用 / 利润
            "sales_amt": revenue,
            "receipt_amt": float(d.get("receipt_amt") or 0),
            "expense_amt": expense_amt,
            "profit_amt": profit_amt,
            "revenue": revenue,
            "sales_cost": sales_cost,
            "expense": expense_amt,
            "profit": profit_amt,
            "mom": d.get("mom") or {},
            "yoy": d.get("yoy") or {},
            "cost_missing": bool(d.get("cost_missing")),
            "cost_basis": d.get("cost_basis") or "",
            "kpi_basis": d.get("kpi_basis") or "gjp_business_realtime_survey",
            "kpi_formula": d.get("kpi_formula") or "",
            "kpi_parts": d.get("kpi_parts") or {},
        }
        if lite:
            # 司令台等只需要 KPI/待办，跳过 recent/widgets 重查询
            return {
                "ok": True,
                "lite": True,
                "company": company_name(cfg),
                "period": period,
                "recent_period": recent_period,
                "kpi": kpi,
                "recent": [],
                "trend": [],
                "hot_products": [],
                "todos": d.get("todos") or {},
                "widgets": {},
                "hide_data": False,
                "user": user,
            }
        d0, d1 = store.period_date_range(recent_period)
        recent = store.list_documents(limit=50, d0=d0, d1=d1)
        return {
            "ok": True,
            "company": company_name(cfg),
            "period": period,
            "recent_period": recent_period,
            "kpi": kpi,
            "doc_prefix": "见 erp_docno",
            "doc_no_rule": "{前缀}{YYMMDD}{流水4位} 例 XSDD2607230012",
            "recent": recent,
            "trend": d.get("trend") or [],
            "hot_products": d.get("hot_products") or [],
            "todos": d.get("todos") or {},
            "widgets": store.overview_widgets(period=period),
            "hide_data": False,
            "user": user,
        }

    if path == "/api/erp/partner-balances":
        kind = _q1(query, "kind", "customer") or "customer"
        rows = _store(cfg).partner_balances(kind)
        return {
            "ok": True,
            "kind": "supplier" if kind == "supplier" else "customer",
            "label": "供应商对账" if kind == "supplier" else "客户对账",
            "rows": rows,
            "user": user,
        }

    if path == "/api/erp/partner-aging":
        kind = _q1(query, "kind", "customer") or "customer"
        days = int(_q1(query, "days", "30") or 30)
        view = (_q1(query, "view", "") or "").strip().lower()
        if view in {"bill", "bills", "doc", "docs"}:
            data = _store(cfg).overdue_bills(kind, days=days, limit=int(_q1(query, "limit", "500") or 500))
            data["user"] = user
            return data
        rows = _store(cfg).partner_aging(kind, overdue_days=days)
        overdue = [r for r in rows if r.get("overdue")]
        return {
            "ok": True,
            "kind": kind,
            "days": days,
            "rows": rows,
            "overdue_count": len(overdue),
            "all_count": len(rows),
            "label": "逾期应付" if kind == "supplier" else "逾期应收",
            "user": user,
        }

    if path == "/api/erp/overdue-bills":
        kind = _q1(query, "kind", "customer") or "customer"
        days = int(_q1(query, "days", "30") or 30)
        data = _store(cfg).overdue_bills(kind, days=days, limit=int(_q1(query, "limit", "500") or 500))
        data["user"] = user
        return data

    if path == "/api/erp/kitting-shortages":
        sku = (_q1(query, "sku", "") or "").strip() or None
        data = _store(cfg).kitting_shortage_report(
            limit=int(_q1(query, "limit", "50") or 50),
            sku=sku,
        )
        data["user"] = user
        return data

    if path == "/api/erp/ar-collection-list":
        data = _store(cfg).ar_collection_list(
            days=int(_q1(query, "days", "30") or 30),
            limit=int(_q1(query, "limit", "100") or 100),
        )
        data["user"] = user
        return data

    if path == "/api/erp/delivery-risks":
        data = _store(cfg).delivery_risk_report(
            due_soon_days=int(_q1(query, "due_soon_days", "3") or 3),
            limit=int(_q1(query, "limit", "50") or 50),
            risk=(_q1(query, "risk", "") or "").strip() or None,
            doc_no=(_q1(query, "doc_no", "") or "").strip() or None,
        )
        data["user"] = user
        return data

    if path == "/api/erp/customer-analysis":
        period = _q1(query, "period", "month") or "month"
        data = _store(cfg).customer_analysis(period=period, limit=int(_q1(query, "limit", "500") or 500))
        data["user"] = user
        return data

    if path == "/api/erp/biz-report":
        kind = _q1(query, "kind", "") or ""
        data = _store(cfg).biz_report(kind, limit=int(_q1(query, "limit", "200") or 200))
        data["user"] = user
        return data

    if path == "/api/erp/adjust-docs" or path.startswith("/api/erp/adjust-docs/"):
        # 调价单 / 成本调整单（泽众自管，草稿 + 确认两步；不碰管家婆）
        from .adjust_store import AdjustStore
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.products.write") or has_perm(user, "erp.inventory.view") or has_perm(user, "erp.inventory.write")):
            return {"ok": False, "error": "无查看权限", "need": "erp.inventory.view"}
        adj = AdjustStore(_store(cfg))
        tail = path[len("/api/erp/adjust-docs"):].strip("/")
        try:
            if tail:
                data = {"ok": True, "doc": adj.get(int(tail)), "user": user}
                return data
            kind = _q1(query, "kind", "price") or "price"
            rows = adj.list_docs(kind, status=_q1(query, "status", ""), q=_q1(query, "q", ""), limit=int(_q1(query, "limit", "500") or 500))
            return {"ok": True, "kind": kind, "rows": rows, "count": len(rows), "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/price-track":
        denied = require_perm(user, "erp.reports.view")
        if denied:
            return denied
        store = _store(cfg)
        data = store.price_track_list(
            side=_q1(query, "side", "buy") or "buy",
            partner=_q1(query, "partner", "") or "",
            product=_q1(query, "product", "") or "",
            page=int(_q1(query, "page", "1") or 1),
            page_size=int(_q1(query, "page_size", "50") or 50),
            hidden_only=(_q1(query, "hidden", "") or "").strip().lower() in {"1", "true", "yes"},
        )
        data["user"] = user
        return data

    if path == "/api/erp/price-track/detail":
        denied = require_perm(user, "erp.reports.view")
        if denied:
            return denied
        data = _store(cfg).price_track_detail(
            side=_q1(query, "side", "buy") or "buy",
            partner=_q1(query, "partner", "") or "",
            sku=_q1(query, "sku", "") or "",
            product_name=_q1(query, "product_name", "") or "",
            limit=int(_q1(query, "limit", "100") or 100),
        )
        data["user"] = user
        return data

    if path == "/api/erp/finance-statements":
        denied = require_perm(user, "erp.finance.view")
        if denied:
            return denied
        kind = _q1(query, "kind", "pl") or "pl"
        period = _q1(query, "period", "month") or "month"
        data = _store(cfg).finance_statements(kind, period=period)
        data["user"] = user
        return data

    if path == "/api/erp/voucher-ledger":
        denied = require_perm(user, "erp.finance.view")
        if denied:
            return denied
        data = _store(cfg).voucher_ledger(limit=int(_q1(query, "limit", "200") or 200))
        data["user"] = user
        return data

    if path == "/api/erp/warehouse-summary":
        data = _store(cfg).warehouse_summary()
        data["user"] = user
        return data

    if path == "/api/erp/stock/closing":
        from .erp_rbac import has_perm

        if not any(has_perm(user, p) for p in ("erp.inventory.view", "erp.inventory.write", "erp.stocktake.write")):
            return {"ok": False, "error": "无结存查看权限", "need": "erp.inventory.view"}
        data = _store(cfg).stock_closing_status()
        data["user"] = user
        return data

    if path.startswith("/api/erp/system/"):
        return _system_get(path, query, cfg, user)

    if path == "/api/erp/stock/cost-recalc":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.inventory.write") or has_perm(user, "erp.products.write")):
            return {"ok": False, "error": "无成本重算权限", "need": "erp.inventory.write"}
        dry = (_q1(query, "dry", "1") or "1") not in {"0", "false", "no"}
        data = _store(cfg).cost_recalc(dry_run=dry)
        data["user"] = user
        return data

    if path == "/api/erp/archive":
        kind = _q1(query, "kind", "settle") or "settle"
        data = _store(cfg).list_archive(kind)
        data["user"] = user
        return data

    if path == "/api/erp/address-book":
        data = _store(cfg).address_book(limit=int(_q1(query, "limit", "500") or 500))
        data["user"] = user
        return data

    if path == "/api/erp/doc-stats":
        data = _store(cfg).doc_type_stats()
        data["user"] = user
        return data

    if path == "/api/erp/profit-analysis":
        dim = _q1(query, "dim", "salesperson") or "salesperson"
        period = _q1(query, "period", "month") or "month"
        data = _store(cfg).profit_analysis(
            dim, period=period, limit=int(_q1(query, "limit", "500") or 500)
        )
        data["user"] = user
        return data

    if path == "/api/erp/partner-categories":
        from .partner_class_store import PartnerClassStore

        kind = _q1(query, "kind", "customer") or "customer"
        q = _q1(query, "q") or ""
        data = PartnerClassStore(_store(cfg)).list(kind, q=q)
        data["user"] = user
        return data

    if path == "/api/erp/order-exec":
        otype = _q1(query, "type", "so") or "so"
        rows = _store(cfg).order_exec(otype, limit=int(_q1(query, "limit", "200") or 200))
        return {
            "ok": True,
            "type": "po" if otype == "po" else "so",
            "label": "进货订单执行表" if otype == "po" else "销售订单执行表",
            "rows": rows,
            "user": user,
        }

    if path == "/api/erp/analysis":
        kind = _q1(query, "kind", "sales") or "sales"
        period = _q1(query, "period", "month") or "month"
        dim = _q1(query, "dim", "overview") or "overview"
        warehouse = _q1(query, "warehouse", "") or ""
        data = _store(cfg).analysis_summary(kind, period=period, dim=dim, warehouse=warehouse)
        return {"ok": True, **data, "user": user}

    if path == "/api/erp/legal-entities":
        from .group_business import load_entities, route_preview

        ents = load_entities()
        customer = _q1(query, "customer", "") or ""
        preview = route_preview(customer) if customer else None
        return {
            "ok": True,
            "group": ents.get("group"),
            "rows": ents.get("legal_entities") or [],
            "route_preview": preview,
            "user": user,
        }

    if path == "/api/erp/sales-report":
        kind = _q1(query, "kind", "daily") or "daily"
        period = _q1(query, "period", "month") or "month"
        limit = int(_q1(query, "limit", "500") or 500)
        biz_type = _q1(query, "biz_type", "") or ""
        granularity = _q1(query, "granularity", "day") or "day"
        rank_dim = _q1(query, "rank_dim", "product") or "product"
        order_by = _q1(query, "order_by", "amt") or "amt"
        data = _store(cfg).sales_report(
            kind,
            period=period,
            limit=limit,
            biz_type=biz_type,
            granularity=granularity,
            rank_dim=rank_dim,
            order_by=order_by,
        )
        data["user"] = user
        return data

    if path == "/api/erp/purchase-report":
        kind = _q1(query, "kind", "daily") or "daily"
        period = _q1(query, "period", "month") or "month"
        limit = int(_q1(query, "limit", "500") or 500)
        granularity = _q1(query, "granularity", "day") or "day"
        data = _store(cfg).purchase_report(kind, period=period, limit=limit, granularity=granularity)
        data["user"] = user
        return data

    if path == "/api/erp/flow-stats":
        dtype = _q1(query, "type", "inbound") or "inbound"
        dim = _q1(query, "dim", "product") or "product"
        period = _q1(query, "period", "month") or "month"
        tag = _q1(query, "tag", "") or ""
        data = _store(cfg).flow_stats(
            dtype,
            dim=dim,
            period=period,
            tag=tag,
            limit=int(_q1(query, "limit", "500") or 500),
        )
        data["user"] = user
        return data

    if path == "/api/erp/docs":
        dtype = _q1(query, "type", "")
        # other_io / 逗号多类型：由 store.list_documents 展开
        multi = bool(dtype) and (dtype == "other_io" or "," in dtype)
        if dtype and not multi and dtype not in DOC_TYPES:
            return {"ok": False, "error": f"未知单据类型 {dtype}"}
        status = _q1(query, "status", "") or None
        d0 = _q1(query, "d0", "") or None
        d1 = _q1(query, "d1", "") or None
        if "offset" in query:
            # 服务端分页（新）：带 offset 才走这里；返回 rows(一页) + total + sums。不带 offset 的老调用（limit 一把取）行为不变。
            try:
                page_offset = int(_q1(query, "offset", "0") or 0)
                page_limit = int(_q1(query, "limit", "50") or 50)
            except ValueError:
                return {"ok": False, "error": "offset / limit 必须是整数"}
            wh_in = [x.strip() for x in _q1(query, "warehouses", "").split(",") if x.strip()]
            page = _store(cfg).list_documents_page(
                dtype or None,
                offset=page_offset,
                limit=page_limit,
                sort=_q1(query, "sort", ""),
                order=_q1(query, "order", ""),
                q=_q1(query, "q", "") or None,
                warehouses=wh_in or None,
                d0=d0,
                d1=d1,
                status=status,
                partner=_q1(query, "partner", "") or None,
                warehouse=_q1(query, "warehouse", "") or None,
                salesperson=_q1(query, "salesperson", "") or None,
                product=_q1(query, "product", "") or None,
                remark=_q1(query, "remark", "") or None,
            )
            label = DOC_TYPES.get(dtype, "全部单据") if dtype and not multi else ("其他出入库" if dtype == "other_io" else "多类型单据" if multi else "全部单据")
            if status == "draft":
                label = "业务草稿"
            return {"ok": True, "type": dtype or "all", "status": status or "all", "label": label, "user": user, **page}
        rows = _store(cfg).list_documents(
            dtype or None,
            limit=int(_q1(query, "limit", "200") or 200),
            status=status,
            d0=d0,
            d1=d1,
            partner=_q1(query, "partner", "") or None,
            warehouse=_q1(query, "warehouse", "") or None,
            salesperson=_q1(query, "salesperson", "") or None,
            product=_q1(query, "product", "") or None,
            remark=_q1(query, "remark", "") or None,
        )
        q = _q1(query, "q").strip().lower()
        if q:
            rows = [
                r
                for r in rows
                if q in str(r.get("doc_no") or "").lower()
                or q in str(r.get("partner_name") or "").lower()
                or q in str(r.get("remark") or "").lower()
                or q in str(r.get("warehouse") or "").lower()
                or q in str(r.get("product_hint") or "").lower()
            ]
        if dtype == "other_io":
            label = "其他出入库"
        elif multi:
            label = "多类型单据"
        else:
            label = DOC_TYPES.get(dtype, "全部单据") if dtype else "全部单据"
        if status == "draft":
            label = "业务草稿"
        return {"ok": True, "type": dtype or "all", "status": status or "all", "label": label, "rows": rows, "user": user}

    if path.startswith("/api/erp/docs/"):
        parts = [p for p in path.strip("/").split("/") if p]
        # parts: api / erp / docs / {id} / [action] / ...
        if len(parts) >= 4 and parts[3].isdigit():
            doc_id = int(parts[3])
            action = parts[4] if len(parts) >= 5 else ""
            if action == "attach":
                try:
                    file_id = parts[5] if len(parts) >= 6 else ""
                    return _store(cfg).read_document_attachment(doc_id, file_id)
                except KeyError as e:
                    return {"ok": False, "error": str(e)}
                except FileNotFoundError as e:
                    return {"ok": False, "error": str(e)}
                except Exception as e:  # noqa: BLE001
                    return {"ok": False, "error": str(e)}
            if action == "links":
                try:
                    return _store(cfg).doc_link_query(doc_id)
                except KeyError as e:
                    return {"ok": False, "error": str(e)}
                except Exception as e:  # noqa: BLE001
                    return {"ok": False, "error": str(e)}
            if action in {"oplog", "op-log", "ops"}:
                try:
                    return _store(cfg).doc_operation_log(doc_id)
                except KeyError as e:
                    return {"ok": False, "error": str(e)}
                except Exception as e:  # noqa: BLE001
                    return {"ok": False, "error": str(e)}
            if not action:
                try:
                    doc = _store(cfg).get_document(doc_id)
                    return {"ok": True, "doc": doc, "user": user}
                except KeyError as e:
                    return {"ok": False, "error": str(e)}
        # 兼容旧写法 /api/erp/docs/{id}
        raw_id = path.rsplit("/", 1)[-1]
        if raw_id.isdigit():
            try:
                doc = _store(cfg).get_document(int(raw_id))
                return {"ok": True, "doc": doc, "user": user}
            except KeyError as e:
                return {"ok": False, "error": str(e)}

    if path == "/api/erp/sku-stock":
        store = _store(cfg)
        try:
            return store.sku_stock_snapshot(
                _q1(query, "sku", "") or "",
                warehouse=_q1(query, "warehouse", "") or "",
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/sku-stock-history":
        store = _store(cfg)
        try:
            return store.sku_stock_history(
                _q1(query, "sku", "") or "",
                warehouse=_q1(query, "warehouse", "") or "",
                start_date=_q1(query, "start_date", "") or "",
                end_date=_q1(query, "end_date", "") or "",
                limit=int(_q1(query, "limit", "500") or 500),
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/partner-hint":
        store = _store(cfg)
        try:
            return store.partner_open_hint(
                _q1(query, "name", "") or _q1(query, "partner", "") or "",
                kind=_q1(query, "kind", "customer") or "customer",
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/inventory":
        rows = _store(cfg).inventory_rows()
        q = (_q1(query, "q") or "").strip().lower()
        if q:
            rows = [
                r
                for r in rows
                if q in str(r.get("sku") or "").lower()
                or q in str(r.get("name") or "").lower()
                or q in str(r.get("warehouse") or "").lower()
            ]
        return {"ok": True, "rows": rows, "user": user}

    if path == "/api/erp/partners":
        kind = _q1(query, "kind") or None
        if kind in {"", "all"}:
            kind = None
        rows = _store(cfg).list_partners(kind)
        q = _q1(query, "q").strip().lower()
        if q:
            rows = [r for r in rows if q in str(r.get("name") or "").lower()]
        return {"ok": True, "rows": rows, "kind": kind or "all", "user": user}

    if path == "/api/erp/warehouses":
        rows = _store(cfg).list_warehouses()
        return {"ok": True, "rows": rows, "count": len(rows), "user": user}

    if path == "/api/erp/operators":
        from .agent_worklog import is_ai_operator_name, list_worklog
        from .erp_rbac import has_perm, operators_board, session_rbac
        from .operators_store import OperatorsStore

        board = operators_board()
        ai_ops = [
            r
            for r in OperatorsStore(cfg=cfg).list_operators()
            if is_ai_operator_name(str(r.get("name") or ""))
            or str(r.get("account") or "").startswith("agent-")
        ]
        return {
            "ok": True,
            **board,
            "ai_agents": ai_ops,
            "agent_worklog": list_worklog(cfg, limit=40),
            "can_manage": has_perm(user, "erp.operators"),
            "iron": "操作员账号唯一（英文/数字）；分权仅老板岗可管；AI 账号以 AI· 开头",
            "user": user,
            **session_rbac(user),
        }

    if path == "/api/erp/agent_worklog":
        from .agent_worklog import list_worklog

        limit = 80
        try:
            limit = int(_q1(query, "limit") or "80")
        except Exception:  # noqa: BLE001
            limit = 80
        return {"ok": True, "rows": list_worklog(cfg, limit=limit), "user": user}

    if path.startswith("/api/erp/operators/") and not path.endswith("/permissions"):
        from .erp_rbac import has_perm
        from .operators_store import OperatorsStore

        acc = path[len("/api/erp/operators/") :].strip("/")
        if acc:
            store_op = OperatorsStore(cfg=cfg)
            op = store_op.get_by_account(acc) or store_op.get_by_name(acc)
            if not op:
                return {"ok": False, "error": f"操作员不存在: {acc}"}
            return {"ok": True, "operator": op, "can_manage": has_perm(user, "erp.operators"), "user": user}

    if path.startswith("/api/erp/posts/") and path.endswith("/permissions"):
        from .erp_rbac import has_perm, post_permission_matrix

        # /api/erp/posts/{code}/permissions
        parts = path.strip("/").split("/")
        code = parts[3] if len(parts) >= 5 else ""
        if not has_perm(user, "erp.operators") and not has_perm(user, "erp.workbench"):
            return {"ok": False, "error": "无查看权限"}
        return {"ok": True, **post_permission_matrix(code), "can_manage": has_perm(user, "erp.operators"), "user": user}

    if path == "/api/erp/salespeople":
        from .erp_rbac import has_perm

        if not has_perm(user, "erp.operators"):
            return {"ok": False, "error": "无业务员档案权限", "need": "erp.operators"}
        q = _q1(query, "q")
        rows = _store(cfg).list_salespeople(q)
        return {
            "ok": True,
            "rows": rows,
            "count": len(rows),
            "can_manage": has_perm(user, "erp.operators"),
            "user": user,
        }

    if path.startswith("/api/erp/archives/"):
        from .archive_store import KIND_KEYS, ArchiveStore
        from .erp_rbac import has_perm

        parts = [p for p in path.strip("/").split("/") if p]
        # api erp archives {kind} [action]
        kind = parts[3] if len(parts) >= 4 else ""
        if kind not in KIND_KEYS:
            return {"ok": False, "error": f"未知档案: {kind}"}
        if not (has_perm(user, "erp.archives.view") or has_perm(user, "erp.workbench")):
            return {"ok": False, "error": "无档案查看权限", "need": "erp.archives.view"}
        q = _q1(query, "q")
        category = _q1(query, "category")
        data = ArchiveStore(_store(cfg)).list(kind, q=q, category=category)
        data["can_manage"] = has_perm(user, "erp.archives.write") or has_perm(user, "erp.operators")
        data["user"] = user
        return data

    if path == "/api/erp/gjp/pending_details":
        """待补明细：有 gjp_bill_id、尚无明细行的单据。"""
        kind = _q1(query, "kind", "po") or "po"
        limit = int(_q1(query, "limit", "300") or 300)
        store = _store(cfg)
        with store._conn() as con:  # noqa: SLF001
            rows = con.execute(
                """
                SELECT d.doc_no, d.gjp_bill_id, d.doc_type, d.doc_date
                FROM documents d
                WHERE d.doc_type=?
                  AND IFNULL(d.gjp_bill_id,'')!=''
                  AND NOT EXISTS (
                    SELECT 1 FROM document_lines dl WHERE dl.document_id=d.id
                  )
                ORDER BY d.doc_date DESC
                LIMIT ?
                """,
                (kind, limit),
            ).fetchall()
        return {
            "ok": True,
            "kind": kind,
            "rows": [dict(r) for r in rows],
            "count": len(rows),
            "user": user,
        }

    if path == "/api/erp/gjp/coverage":
        """各单别明细覆盖率（取代进度看板）。"""
        store = _store(cfg)
        kinds = [
            "po", "inbound", "so", "outbound",
            "sales_return", "purchase_return", "receipt", "payment",
            "other_expense", "other_in", "other_out",
            "stock_transfer", "stock_adjust", "stock_check",
        ]
        out = []
        with store._conn() as con:  # noqa: SLF001
            for k in kinds:
                total = con.execute(
                    "SELECT COUNT(*) c FROM documents WHERE doc_type=? AND status!='void'", (k,)
                ).fetchone()["c"]
                empty = con.execute(
                    """SELECT COUNT(*) c FROM documents d WHERE d.doc_type=? AND d.status!='void'
                       AND NOT EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)""",
                    (k,),
                ).fetchone()["c"]
                with_id = con.execute(
                    "SELECT COUNT(*) c FROM documents WHERE doc_type=? AND status!='void' AND IFNULL(gjp_bill_id,'')!=''",
                    (k,),
                ).fetchone()["c"]
                lined = total - empty
                out.append(
                    {
                        "kind": k,
                        "total": total,
                        "with_lines": lined,
                        "empty": empty,
                        "with_billid": with_id,
                        "cover_pct": round(100.0 * lined / total, 1) if total else 100.0,
                    }
                )
        return {"ok": True, "rows": out, "user": user}

    if path == "/api/erp/gjp/sync_status":
        """管家婆单据同步穿透状态：覆盖率 + 最近同步单据列表。"""
        store = _store(cfg)
        kinds = [
            "po", "inbound", "so", "outbound",
            "sales_return", "purchase_return", "receipt", "payment",
            "other_expense", "other_in", "other_out",
            "stock_transfer", "stock_adjust", "stock_check",
        ]
        KIND_LABELS = {
            "po": "进货订单(JHDD)", "inbound": "进货单(JHD)", "so": "销售订单(XSDD)", "outbound": "销售单(XSD)",
            "sales_return": "销售退货单(XSTH)", "purchase_return": "进货退货单(JHTD)",
            "receipt": "收款单(SKD)", "payment": "付款单(FKD)",
            "other_expense": "其他费用单(FYD)", "other_in": "其他入库单(QTRK)", "other_out": "其他出库单(QTCK)",
            "stock_transfer": "移仓单(YCD)", "stock_adjust": "库存调整单(KCTZ)", "stock_check": "盘点单(PDD)",
        }
        coverage = []
        total_bills = 0
        total_with_lines = 0
        with store._conn() as con:  # noqa: SLF001
            for k in kinds:
                total = con.execute(
                    "SELECT COUNT(*) c FROM documents WHERE doc_type=? AND status!='void'", (k,)
                ).fetchone()["c"]
                empty = con.execute(
                    """SELECT COUNT(*) c FROM documents d WHERE d.doc_type=? AND d.status!='void'
                       AND NOT EXISTS(SELECT 1 FROM document_lines l WHERE l.document_id=d.id)""",
                    (k,),
                ).fetchone()["c"]
                lined = total - empty
                total_bills += total
                total_with_lines += lined
                last_sync = con.execute(
                    "SELECT MAX(created_at) t FROM documents WHERE doc_type=? AND gjp_bill_id IS NOT NULL AND gjp_bill_id!=''",
                    (k,),
                ).fetchone()["t"]
                coverage.append({
                    "kind": k,
                    "label": KIND_LABELS.get(k, k),
                    "total": total,
                    "with_lines": lined,
                    "empty": empty,
                    "cover_pct": round(100.0 * lined / total, 1) if total else 100.0,
                    "last_sync": str(last_sync)[:19] if last_sync else None,
                })
            limit = int(_q1(query, "limit", "50") or 50)
            recent = con.execute(
                """SELECT d.id, d.doc_no, d.doc_type, d.doc_date, d.partner_name, d.status,
                   d.created_at, d.gjp_state, d.total_amt, d.total_qty
                   FROM documents d
                   WHERE d.gjp_bill_id IS NOT NULL AND d.gjp_bill_id!=''
                   ORDER BY d.created_at DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
        # 会话健康（白话条幅用）：token + JWT exp + sync_alert + 可选轻量探针
        session_info = {"ok": False, "has_token": False, "expired": False, "updated_at": None}
        sync_alert = None
        try:
            from .gjp_web_client import load_session, probe_session, read_sync_alert, session_path
            import base64
            import json as _json
            from datetime import datetime as _dt

            sess = load_session(cfg)
            token = str(sess.get("token") or "").strip()
            session_info["has_token"] = bool(token)
            sp = session_path(cfg)
            if sp.exists():
                try:
                    raw = _json.loads(sp.read_text(encoding="utf-8"))
                    session_info["updated_at"] = str(raw.get("updated_at") or "")[:19] or None
                except Exception:  # noqa: BLE001
                    pass
            expired = False
            if token and token.count(".") >= 2:
                try:
                    payload_b = token.split(".")[1]
                    pad = "=" * (-len(payload_b) % 4)
                    payload = _json.loads(base64.urlsafe_b64decode(payload_b + pad).decode("utf-8", "ignore"))
                    exp = int(payload.get("exp") or 0)
                    if exp and exp < int(_dt.now().timestamp()):
                        expired = True
                except Exception:  # noqa: BLE001
                    # 解不开就按有 token 但未知，不误判过期（后面用探针/告警兜底）
                    expired = False
            sync_alert = read_sync_alert(cfg)
            if isinstance(sync_alert, dict) and sync_alert.get("session_expired"):
                expired = True
            # 水位偏旧且有 token：轻量探针一次，避免 opaque token 假「未过期」
            latest_sync_probe = None
            for row in coverage:
                ls = row.get("last_sync")
                if ls and (latest_sync_probe is None or str(ls) > str(latest_sync_probe)):
                    latest_sync_probe = ls
            stale_days = None
            if latest_sync_probe:
                try:
                    ts = _dt.fromisoformat(str(latest_sync_probe)[:19])
                    stale_days = (_dt.now() - ts).days
                except Exception:  # noqa: BLE001
                    stale_days = None
            if token and (expired or (stale_days is not None and stale_days >= 2) or (isinstance(sync_alert, dict) and not sync_alert.get("ok", True))):
                probe = probe_session(cfg, timeout=8)
                session_info["probe"] = {
                    "ok": probe.get("ok"),
                    "code": probe.get("code"),
                    "message": probe.get("message"),
                }
                if probe.get("expired"):
                    expired = True
            session_info["expired"] = bool(expired)
            session_info["ok"] = bool(token) and not expired
        except Exception:  # noqa: BLE001
            session_info = {"ok": False, "has_token": False, "expired": True, "updated_at": None}

        latest_sync = None
        for row in coverage:
            ls = row.get("last_sync")
            if ls and (latest_sync is None or str(ls) > str(latest_sync)):
                latest_sync = ls

        return {
            "ok": True,
            "coverage": coverage,
            "summary": {
                "total_bills": total_bills,
                "with_lines": total_with_lines,
                "cover_pct": round(100.0 * total_with_lines / total_bills, 1) if total_bills else 100.0,
                "latest_sync": latest_sync,
            },
            "session": session_info,
            "sync_alert": sync_alert,
            "recent": [dict(r) for r in recent],
            "user": user,
            "writes_source_erp": False,
        }

    # ── AI 优化闭环 · 人审闸门（会话鉴权 · 只写泽众）────────────────
    if path == "/api/erp/essence/status":
        from .essence_loop import get_loop_status, sync_state_snapshot

        # 复用 sync_status 摘要，避免两套覆盖率；会话过期用人话挂到找数据卡
        cover_pct = None
        latest_sync = None
        gaps: list[dict[str, Any]] = []
        session_expired = False
        session_hint = ""
        alert_error = None
        try:
            sync_j = handle_erp_get("/api/erp/gjp/sync_status", query, cfg, user)
            if isinstance(sync_j, dict) and sync_j.get("ok"):
                sum_ = sync_j.get("summary") or {}
                cover_pct = sum_.get("cover_pct")
                latest_sync = sum_.get("latest_sync")
                for row in sync_j.get("coverage") or []:
                    empty = int(row.get("empty") or 0)
                    if empty > 0:
                        gaps.append(
                            {
                                "kind": row.get("kind"),
                                "label": row.get("label") or row.get("kind"),
                                "empty": empty,
                                "total": row.get("total"),
                                "cover_pct": row.get("cover_pct"),
                                "last_sync": row.get("last_sync"),
                            }
                        )
                sess = sync_j.get("session") or {}
                alert = sync_j.get("sync_alert") or {}
                session_expired = bool(
                    sess.get("expired")
                    or (sess.get("ok") is False and sess.get("has_token") is False)
                    or (isinstance(alert, dict) and alert.get("session_expired"))
                )
                if session_expired:
                    session_hint = (
                        "同步登录已过期，复制暂时停了。"
                        "请在电脑 Cursor 右侧浏览器重新登录后再点「立即同步」。"
                    )
                elif isinstance(alert, dict) and alert.get("ok") is False:
                    alert_error = str(
                        alert.get("title") or alert.get("message") or alert.get("error") or "复制同步失败"
                    )[:120]
        except Exception:  # noqa: BLE001
            pass
        out = get_loop_status(
            cfg=cfg,
            sync_summary={
                "cover_pct": cover_pct,
                "latest_sync": latest_sync,
                "gaps": gaps,
                "session_expired": session_expired,
                "session_hint": session_hint,
                "alert_error": alert_error,
            },
            actor=user,
        )
        out["sync_state"] = sync_state_snapshot()
        out["user"] = user
        return out

    if path == "/api/erp/essence/issues":
        from .essence_loop import list_issues_with_disposition

        out = list_issues_with_disposition(cfg=cfg, actor=user)
        out["user"] = user
        return out

    if path == "/api/erp/essence/issue-evidence":
        from .essence_loop import get_issue_evidence

        iid = (_q1(query, "issue_id", "") or "").strip()
        out = get_issue_evidence(issue_id=iid, cfg=cfg, actor=user)
        out["user"] = user
        return out

    if path == "/api/erp/essence/find_data":
        from .essence_loop import find_data

        user_query = (_q1(query, "user_query", "") or "").strip()
        try:
            top_k = int(_q1(query, "top_k", "10") or 10)
        except ValueError:
            top_k = 10
        out = find_data(user_query=user_query, top_k=top_k)
        out["user"] = user
        return out

    if path == "/api/erp/essence/find_dir":
        from .essence_loop import find_dir

        user_query = (_q1(query, "user_query", "") or "").strip()
        try:
            import json
            data_samples = json.loads(_q1(query, "data_samples", "[]") or "[]")
        except Exception:
            data_samples = []
        out = find_dir(user_query=user_query, data_samples=data_samples)
        out["user"] = user
        return out

    if path == "/api/erp/essence/plan":
        from .essence_loop import get_or_build_plan

        try:
            out = get_or_build_plan(cfg=cfg, actor=user)
        except ValueError as e:
            return {"ok": False, "error": str(e), "writes_source_erp": False, "user": user}
        out["user"] = user
        return out

    if path == "/api/erp/essence/oplog":
        from .essence_loop import get_oplog

        try:
            limit = int(_q1(query, "limit", "80") or 80)
        except ValueError:
            limit = 80
        out = get_oplog(limit=limit)
        out["user"] = user
        return out

    if path == "/api/erp/product-categories":
        rows = _goods(cfg).list_categories()
        return {"ok": True, "rows": rows, "user": user}

    if path == "/api/erp/product-category-report":
        data = _goods(cfg).category_report()
        data["user"] = user
        return data

    if path == "/api/erp/products":
        only = _q1(query, "only_enabled", "1") not in {"0", "false", "False", "all"}
        try:
            category_id = int(_q1(query, "category_id", "0") or 0)
        except ValueError:
            category_id = 0
        data = _goods(cfg).list_products(
            q=_q1(query, "q"),
            category=_q1(query, "category"),
            category_id=category_id,
            only_enabled=only,
            limit=int(_q1(query, "limit", "50") or 50),
            offset=int(_q1(query, "offset", "0") or 0),
            warehouse=_q1(query, "warehouse"),
            order=_q1(query, "order"),
        )
        return {
            "ok": True,
            "rows": data["rows"],
            "total": data["total"],
            "stock_sum": data["stock_sum"],
            "stock_value": data["stock_value"],
            "user": user,
        }

    if path.startswith("/api/erp/products/"):
        raw_id = path.rsplit("/", 1)[-1]
        if raw_id.isdigit():
            try:
                return {"ok": True, "product": _goods(cfg).get_product(int(raw_id)), "user": user}
            except KeyError as e:
                return {"ok": False, "error": str(e)}

    if path == "/api/erp/settings/return_rate":
        data = _store(cfg).get_setting(
            "return_rate",
            {"default_rate": 0, "warn_rate": 5, "note": ""},
        )
        return {"ok": True, "settings": data if isinstance(data, dict) else {}, "user": user}

    if path == "/api/erp/settings/os":
        from .os_settings import load_os_settings

        data = load_os_settings(_store(cfg))
        return {"ok": True, "settings": data, "user": user}

    if path == "/api/erp/addon":
        from .addon_store import AddonStore, MENU_TO_KIND

        kind = _q1(query, "kind", "") or ""
        if not kind:
            return {"ok": True, "kinds": AddonStore(_store(cfg)).kinds(), "user": user}
        if kind not in MENU_TO_KIND and kind not in {v for v in MENU_TO_KIND.values()}:
            return {"ok": False, "error": f"未知扩展模块 {kind}"}
        try:
            data = AddonStore(_store(cfg)).list_kind(kind)
            data["user"] = user
            return data
        except KeyError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/sim/pollution":
        from .erp_rbac import has_perm
        from .sim_pollution import list_pollution

        if not has_perm(user, "erp.operators"):
            return {"ok": False, "error": "仅老板可查看模拟污染清单", "need": "erp.operators"}
        return list_pollution(_store(cfg)) | {"user": user}

    if path == "/api/erp/onboarding":
        from .onboarding_guide import build_guide

        return build_guide(_store(cfg), user=user)

    if path == "/api/erp/dual-track/recon":
        from .dual_track_recon import run_recon

        # GET：只出本地快照（不强制管家婆数）
        return run_recon(_store(cfg), day=None, save=True) | {"user": user}

    if path == "/api/erp/recon-exec-audit":
        from .recon_exec_audit import run_audit

        partners = int(_q1(query, "partners", "30") or 30)
        orders = int(_q1(query, "orders", "300") or 300)
        return run_audit(_store(cfg), partners=partners, orders=orders, save=True) | {"user": user}

    if path == "/api/erp/ai-order/examples":
        from .ai_order_assist import EXAMPLES

        return {"ok": True, "examples": EXAMPLES, "user": user}

    if path.startswith("/api/erp/item/"):
        item_id = path.rsplit("/", 1)[-1]
        item = find_item(item_id)
        if not item:
            return {"ok": False, "error": "菜单项不存在"}
        return {"ok": True, "item": item}

    return {"ok": False, "error": "unknown erp route"}


def handle_erp_post(
    path: str,
    body: dict[str, Any],
    cfg: dict[str, Any],
    user: str,
) -> dict[str, Any]:
    from .erp_rbac import require_doc_write, require_perm

    store = _store(cfg)

    if path == "/api/erp/onboarding/mark":
        from .onboarding_guide import mark_task

        try:
            return mark_task(
                store,
                str(body.get("task_key") or body.get("id") or ""),
                done=bool(body.get("done", True)),
                user=user,
            )
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/price-track/hide":
        denied = require_perm(user, "erp.reports.view")
        if denied:
            return denied
        keys = body.get("keys") if isinstance(body.get("keys"), list) else []
        hide = bool(body.get("hide", True))
        data = store.price_track_hide(
            side=str(body.get("side") or "buy"),
            keys=keys,
            hide=hide,
        )
        data["user"] = user
        return data

    if path == "/api/erp/opening/import":
        from .erp_rbac import has_perm
        from .opening_import import import_opening

        if not has_perm(user, "erp.operators"):
            return {"ok": False, "error": "仅老板可导入期初开账", "need": "erp.operators"}
        try:
            return import_opening(
                store,
                opening_date=str(body.get("opening_date") or body.get("date") or ""),
                stock=body.get("stock") if isinstance(body.get("stock"), list) else [],
                ar=body.get("ar") if isinstance(body.get("ar"), list) else [],
                ap=body.get("ap") if isinstance(body.get("ap"), list) else [],
                cash=body.get("cash") if isinstance(body.get("cash"), list) else [],
                batch=str(body.get("batch") or "default"),
                force=bool(body.get("force")),
                dry_run=bool(body.get("dry_run")),
                user=user,
            )
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/dual-track/recon":
        from .dual_track_recon import run_recon

        try:
            return run_recon(
                store,
                day=str(body.get("date") or body.get("day") or "") or None,
                gjp_sales=float(body["gjp_sales"]) if body.get("gjp_sales") is not None else None,
                gjp_qty=float(body["gjp_qty"]) if body.get("gjp_qty") is not None else None,
                gjp_cost=float(body["gjp_cost"]) if body.get("gjp_cost") is not None else None,
            ) | {"user": user}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/ai-order/parse":
        from .ai_order_assist import parse_utterance

        text = str(body.get("text") or body.get("utterance") or "").strip()
        use_llm = bool(body.get("use_llm", True))
        try:
            draft = parse_utterance(text, store, cfg, use_llm=use_llm)
            return {**draft, "user": user}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/ai-order/create":
        from .ai_order_assist import create_draft_from_parse, parse_utterance

        parsed = body.get("draft") if isinstance(body.get("draft"), dict) else None
        text = str(body.get("text") or body.get("utterance") or "").strip()
        use_llm = bool(body.get("use_llm", True))
        try:
            if not parsed:
                if not text:
                    return {"ok": False, "error": "请先说一句话或提交草稿预览"}
                parsed = parse_utterance(text, store, cfg, use_llm=use_llm)
            # 允许前端改过类型/往来/明细
            for k in ("doc_type", "partner", "warehouse", "note", "lines"):
                if k in body and body[k] is not None:
                    parsed[k] = body[k]
            dtype = str(parsed.get("doc_type") or "so")
            denied = require_doc_write(user, dtype)
            if denied:
                return denied
            result = create_draft_from_parse(store, parsed, user=user)
            return {**result, "user": user}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs":
        dtype = str(body.get("type") or "").strip()
        if dtype not in DOC_TYPES:
            return {"ok": False, "error": f"未知单据类型 {dtype}"}
        denied = require_doc_write(user, dtype)
        if denied:
            return denied
        partner = str(body.get("partner") or "未命名往来").strip()
        note = str(body.get("note") or body.get("remark") or "").strip()
        if dtype in {
            "receipt",
            "payment",
            "pre_receipt",
            "pre_payment",
            "writeoff",
            "other_expense",
            "other_income",
            "voucher",
            "transfer",
            "acct_adjust",
        }:
            amt = float(body.get("amount") or 0)
            if dtype == "acct_adjust":
                if abs(amt) < 1e-9:
                    return {"ok": False, "error": "请填写调整金额（正数入账/负数出账）"}
            elif amt <= 0:
                return {"ok": False, "error": "请填写金额"}
            doc = store.create_document(
                dtype,
                partner_name=partner,
                remark=note,
                created_by=user,
                total_amt_override=amt,
                legal_entity_id=str(body.get("legal_entity_id") or ""),
                business_case_id=str(body.get("business_case_id") or ""),
                logistics_name=str(body.get("logistics_name") or ""),
                waybill_no=str(body.get("waybill_no") or body.get("logistics_no") or ""),
                salesperson=str(body.get("salesperson") or body.get("salesman") or ""),
            )
        else:
            lines_in = body.get("lines") or []
            lines = []
            for ln in lines_in:
                if not isinstance(ln, dict):
                    continue
                lines.append(
                    {
                        "sku": str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "SKU"),
                        "product_name": str(ln.get("product_name") or ln.get("name") or "商品"),
                        "qty": float(ln.get("qty") or 0),
                        "book_qty": float(ln.get("book_qty") or 0),
                        "price": float(ln.get("price") or 0),
                        "unit": str(ln.get("unit") or "").strip() or "PCS",
                        "warehouse": str(ln.get("warehouse") or "").strip(),
                        "note": str(ln.get("note") or ln.get("remark") or "").strip(),
                        "is_gift": 1 if ln.get("is_gift") in (1, True, "1", "true", "True", "是", "Y", "y") else 0,
                        "discount": float(ln.get("discount") if ln.get("discount") is not None else 1),
                        "discount_price": ln.get("discount_price"),
                        "amount": ln.get("amount"),
                    }
                )
            if not lines:
                return {"ok": False, "error": "请至少一行明细"}
            doc = store.create_document(
                dtype,
                partner_name=partner,
                warehouse=str(body.get("warehouse") or "默认仓"),
                warehouse_to=str(body.get("warehouse_to") or ""),
                remark=note,
                created_by=user,
                lines=lines,
                legal_entity_id=str(body.get("legal_entity_id") or ""),
                business_case_id=str(body.get("business_case_id") or ""),
                logistics_name=str(body.get("logistics_name") or ""),
                waybill_no=str(body.get("waybill_no") or body.get("logistics_no") or ""),
                salesperson=str(body.get("salesperson") or body.get("salesman") or ""),
                discount_amt=float(body.get("discount_amt") or body.get("discount") or 0),
                due_date=str(body.get("due_date") or body.get("pay_due_date") or ""),
                settle_account=str(
                    body.get("settle_account") or body.get("account") or body.get("pay_account") or ""
                ),
                discount_alloc=str(body.get("discount_alloc") or body.get("preferential_alloc") or ""),
                doc_date=str(body.get("doc_date") or "").strip()[:10] or None,
                paid_amt=float(body.get("paid_amt") or body.get("receipt_amt") or 0),
                pay_date=str(body.get("pay_date") or body.get("receipt_date") or ""),
                fee_total=float(body.get("fee_total") or body.get("fee") or 0),
                delivery_date=str(body.get("delivery_date") or body.get("deliver_date") or ""),
            )
        return {"ok": True, "doc": doc}

    if path == "/api/erp/docs/update":
        from .erp_rbac import require_doc_write

        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            dtype = str(existing.get("doc_type") or "")
            cashish = dtype in {
                "receipt",
                "payment",
                "pre_receipt",
                "pre_payment",
                "writeoff",
                "other_expense",
                "other_income",
                "voucher",
                "transfer",
                "acct_adjust",
            }
            lines_arg = None
            amt_override = None
            if cashish and body.get("amount") is not None:
                amt_override = float(body.get("amount") or 0)
            elif "lines" in body:
                lines_in = body.get("lines") or []
                lines_arg = []
                for ln in lines_in:
                    if not isinstance(ln, dict):
                        continue
                    lines_arg.append(
                        {
                            "sku": str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "SKU"),
                            "product_name": str(ln.get("product_name") or ln.get("name") or "商品"),
                            "qty": float(ln.get("qty") or 0),
                            "book_qty": float(ln.get("book_qty") or 0),
                            "price": float(ln.get("price") or 0),
                            "unit": str(ln.get("unit") or "").strip() or "PCS",
                            "warehouse": str(ln.get("warehouse") or "").strip(),
                            "note": str(ln.get("note") or ""),
                            "is_gift": 1 if ln.get("is_gift") in (1, True, "1", "true", "True", "是", "Y", "y") else 0,
                            "discount": float(ln.get("discount") if ln.get("discount") is not None else 1),
                            "discount_price": ln.get("discount_price"),
                            "amount": ln.get("amount"),
                        }
                    )
            doc = store.update_draft_document(
                doc_id,
                partner_name=str(body["partner"]) if "partner" in body else None,
                doc_date=str(body["doc_date"]) if body.get("doc_date") else None,
                warehouse=str(body["warehouse"]) if "warehouse" in body else None,
                warehouse_to=str(body["warehouse_to"]) if "warehouse_to" in body else None,
                remark=str(body["note"]) if "note" in body else (str(body["remark"]) if "remark" in body else None),
                lines=lines_arg,
                total_amt_override=amt_override,
                user=user,
                logistics_name=str(body["logistics_name"]) if "logistics_name" in body else None,
                waybill_no=(
                    str(body["waybill_no"])
                    if "waybill_no" in body
                    else (str(body["logistics_no"]) if "logistics_no" in body else None)
                ),
            )
            if "discount_amt" in body or "discount" in body:
                try:
                    disc = float(body.get("discount_amt") if body.get("discount_amt") is not None else body.get("discount") or 0)
                    with store._conn() as con:
                        con.execute("UPDATE documents SET discount_amt=? WHERE id=?", (max(0.0, disc), doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "due_date" in body or "pay_due_date" in body:
                try:
                    due = str(body.get("due_date") or body.get("pay_due_date") or "").strip()[:10]
                    with store._conn() as con:
                        con.execute("UPDATE documents SET due_date=? WHERE id=?", (due or None, doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "settle_account" in body or "account" in body or "pay_account" in body:
                try:
                    acct = str(
                        body.get("settle_account") or body.get("account") or body.get("pay_account") or ""
                    ).strip()
                    with store._conn() as con:
                        con.execute("UPDATE documents SET settle_account=? WHERE id=?", (acct or None, doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "discount_alloc" in body or "preferential_alloc" in body:
                try:
                    alloc = str(body.get("discount_alloc") or body.get("preferential_alloc") or "").strip().lower()
                    if alloc in {"to_product", "product", "line", "分摊到商品"}:
                        alloc = "to_product"
                    else:
                        alloc = "none"
                    with store._conn() as con:
                        con.execute("UPDATE documents SET discount_alloc=? WHERE id=?", (alloc, doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "paid_amt" in body or "receipt_amt" in body or "pay_date" in body or "receipt_date" in body:
                try:
                    paid = float(
                        body.get("paid_amt") if body.get("paid_amt") is not None else body.get("receipt_amt") or 0
                    )
                    pay_d = str(body.get("pay_date") or body.get("receipt_date") or "").strip()[:10]
                    with store._conn() as con:
                        con.execute(
                            "UPDATE documents SET paid_amt=?, pay_date=? WHERE id=?",
                            (max(0.0, paid), pay_d or None, doc_id),
                        )
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "fee_total" in body or "fee" in body:
                try:
                    fee = float(body.get("fee_total") if body.get("fee_total") is not None else body.get("fee") or 0)
                    with store._conn() as con:
                        con.execute("UPDATE documents SET fee_total=? WHERE id=?", (max(0.0, fee), doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            if "delivery_date" in body or "deliver_date" in body:
                try:
                    ddv = str(body.get("delivery_date") or body.get("deliver_date") or "").strip()[:10]
                    with store._conn() as con:
                        con.execute("UPDATE documents SET delivery_date=? WHERE id=?", (ddv or None, doc_id))
                    doc = store.get_document(doc_id)
                except Exception:  # noqa: BLE001
                    pass
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/shipping":
        from .erp_rbac import require_doc_write

        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            ship_body = body.get("shipping") if isinstance(body.get("shipping"), dict) else None
            doc = store.update_document_shipping(
                doc_id,
                logistics_name=str(body["logistics_name"]) if "logistics_name" in body else None,
                waybill_no=(
                    str(body["waybill_no"])
                    if "waybill_no" in body
                    else (str(body["logistics_no"]) if "logistics_no" in body else None)
                ),
                shipping=ship_body,
                user=user,
            )
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/attach":
        from .erp_rbac import require_doc_write

        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.add_document_attachment(
                doc_id,
                name=str(body.get("name") or "附件"),
                content_b64=str(body.get("content_b64") or body.get("data") or ""),
                mime=str(body.get("mime") or ""),
                user=user,
                kind=str(body.get("kind") or body.get("flow") or "other"),
            )
            return {
                "ok": True,
                "doc": doc,
                "attachments": doc.get("attachments") or [],
                "four_flow": doc.get("four_flow") or {},
            }
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/attach/delete":
        from .erp_rbac import require_doc_write

        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.remove_document_attachment(
                doc_id, str(body.get("file_id") or body.get("attach_id") or ""), user=user
            )
            return {"ok": True, "doc": doc, "attachments": doc.get("attachments") or []}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/confirm":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.confirm_document(
                doc_id,
                user=user,
                force_negative_stock=bool(body.get("force_negative_stock")),
                force_zero_amount=bool(body.get("force_zero_amount")),
                force_below_cost=bool(body.get("force_below_cost")),
            )
            try:
                from .webhook import emit_event

                emit_event(
                    store,
                    "doc.confirmed",
                    {"doc_no": doc.get("doc_no"), "doc_type": doc.get("doc_type"), "id": doc.get("id")},
                    cfg,
                )
                if doc.get("doc_type") in {
                    "inbound",
                    "outbound",
                    "sales_return",
                    "purchase_return",
                    "other_in",
                    "other_out",
                    "stock_adjust",
                    "stock_transfer",
                    "stock_check",
                }:
                    emit_event(
                        store,
                        "stock.changed",
                        {"doc_no": doc.get("doc_no"), "doc_type": doc.get("doc_type")},
                        cfg,
                    )
            except Exception:  # noqa: BLE001
                pass
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            from .os_settings import parse_need_confirm

            nc = parse_need_confirm(e)
            if nc:
                return {"ok": False, "need_confirm": nc[0], "error": nc[1]}
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/void":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.void_document(doc_id, user=user)
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/convert":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            src = str(existing.get("doc_type") or "")
            # so→outbound 出库；po→inbound 入库 —— 必须有库存变动权限
            target = "outbound" if src == "so" else ("inbound" if src == "po" else "")
            if not target:
                return {"ok": False, "error": "仅销售订单/进货订单可转换"}
            denied = require_doc_write(user, target)
            if denied:
                return denied
            # 部分转单：lines=[{sku|product_name, qty}] 或 convert_qtys={sku: qty}
            convert_qtys = None
            if isinstance(body.get("convert_qtys"), dict):
                convert_qtys = {str(k): float(v or 0) for k, v in body["convert_qtys"].items()}
            elif isinstance(body.get("lines"), list):
                convert_qtys = {}
                for ln in body["lines"]:
                    if not isinstance(ln, dict):
                        continue
                    key = str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "").strip()
                    if not key:
                        continue
                    convert_qtys[key] = float(ln.get("qty") or 0)
            doc = store.convert_order_to_bill(doc_id, user=user, convert_qtys=convert_qtys)
            return {"ok": True, "doc": doc, "source_order_state": doc.get("source_order_state")}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/refresh-order-states":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        try:
            result = store.refresh_all_order_exec_states(limit=int(body.get("limit") or 50000))
            return result
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/purge-and-reabsorb":
        # 危险：清空本地单据后重拉管家婆（保留商品/往来/库存账面需谨慎）
        from .erp_rbac import require_boss_absorb

        denied = require_boss_absorb(user)
        if denied:
            return denied
        if not body.get("confirm"):
            return {"ok": False, "error": "须传 confirm:true 确认清空单据并重拉"}
        try:
            with store._conn() as con:  # noqa: SLF001
                n_docs = con.execute("SELECT COUNT(*) c FROM documents").fetchone()["c"]
                con.execute("DELETE FROM stock_moves")
                con.execute("DELETE FROM document_lines")
                con.execute("DELETE FROM documents")
                # 库存归零，避免旧过账残留（重拉后由正式单重建）
                if body.get("reset_stock"):
                    con.execute("UPDATE inventory SET qty=0")
            from .gjp_one_click import one_click_absorb

            absorb = one_click_absorb(
                cfg,
                do_export=bool(body.get("do_export", True)),
                full_cover=True,
                pagesize=int(body.get("pagesize") or 100),
                detail_limit=int(body.get("detail_limit") or 80),
                pending_limit=int(body.get("pending_limit") or 800),
            )
            refresh = store.refresh_all_order_exec_states()
            return {
                "ok": True,
                "purged_docs": n_docs,
                "absorb": absorb.get("summary") or absorb,
                "refresh": refresh,
            }
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/force-complete":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.force_complete_order(doc_id, user=user)
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/copy":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.copy_document(doc_id, user=user)
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/share":
        try:
            from .doc_share import create_doc_share

            doc_id = int(body.get("id") or 0)
            # 登录即可分享（只读链路）
            store.get_document(doc_id)
            base_url = str(body.get("base_url") or "").strip()
            return create_doc_share(
                store, doc_id, user=user, cfg=cfg, base_url=base_url
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/recall":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            doc = store.recall_order(doc_id, user=user)
            return {"ok": True, "doc": doc}
        except OrderHouseBlockError as e:
            return {
                "ok": False,
                "error": str(e),
                "code": "ORDER_HAS_CHILD_BILLS",
                "action": e.action,
                "order_no": e.order_no,
                "order_type": e.order_type,
                "children": e.children,
            }
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/return-from-order":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            src = str(existing.get("doc_type") or "")
            mapping = {
                "outbound": "sales_return",
                "inbound": "purchase_return",
            }
            if src in {"so", "po"}:
                return {
                    "ok": False,
                    "error": "订单是合同，不能直接退货。请先转进货单/销售单后再退。",
                }
            target = mapping.get(src, "")
            if not target:
                return {
                    "ok": False,
                    "error": "退货只能从销售单或进货单开。开错单请用红冲。",
                }
            denied = require_doc_write(user, target)
            if denied:
                return denied
            convert_qtys = None
            if isinstance(body.get("convert_qtys"), dict):
                convert_qtys = {str(k): float(v or 0) for k, v in body["convert_qtys"].items()}
            elif isinstance(body.get("lines"), list):
                convert_qtys = {}
                for ln in body["lines"]:
                    if not isinstance(ln, dict):
                        continue
                    key = str(ln.get("sku") or ln.get("product_name") or ln.get("name") or "").strip()
                    if key:
                        convert_qtys[key] = float(ln.get("qty") or 0)
            post_now = body.get("post_now")
            if post_now is None:
                post_now = True
            doc = store.create_return_document(
                doc_id,
                user=user,
                convert_qtys=convert_qtys,
                post_now=bool(post_now),
            )
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/red-storno":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            auto_red_cash = bool(body.get("auto_red_cash"))
            result = store.red_storno_document(
                doc_id, user=user, auto_red_cash=auto_red_cash
            )
            return {
                "ok": True,
                "doc": result.get("red"),
                "original": result.get("original"),
                "red": result.get("red"),
            }
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/docs/force-delete":
        try:
            doc_id = int(body.get("id") or 0)
            existing = store.get_document(doc_id)
            denied = require_doc_write(user, str(existing.get("doc_type") or ""))
            if denied:
                return denied
            result = store.force_delete_document(doc_id, user=user)
            return {"ok": True, **result}
        except OrderHouseBlockError as e:
            return {
                "ok": False,
                "error": str(e),
                "code": "ORDER_HAS_CHILD_BILLS",
                "action": e.action,
                "order_no": e.order_no,
                "order_type": e.order_type,
                "children": e.children,
            }
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/gjp/apply_headers":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        rows = body.get("rows") or []
        n = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            ok = store.apply_gjp_header(
                str(r.get("doc_no") or r.get("billno") or ""),
                cost_total=float(r["cost_total"]) if r.get("cost_total") is not None else None,
                fee_total=float(r["fee_total"]) if r.get("fee_total") is not None else None,
                profit_amt=float(r["profit_amt"]) if r.get("profit_amt") is not None else None,
                gjp_bill_id=str(r["gjp_bill_id"]) if r.get("gjp_bill_id") is not None else None,
                gjp_state=str(r["gjp_state"]) if r.get("gjp_state") is not None else None,
                salesperson=str(r["salesperson"]) if r.get("salesperson") is not None else None,
                total_amt=float(r["total_amt"]) if r.get("total_amt") is not None else None,
                total_qty=float(r["total_qty"]) if r.get("total_qty") is not None else None,
            )
            if ok:
                n += 1
        return {"ok": True, "updated": n, "user": user}

    if path == "/api/erp/gjp/apply_detail":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        doc_no = str(body.get("doc_no") or "").strip()
        lines = body.get("lines") or []
        if not doc_no:
            return {"ok": False, "error": "缺少 doc_no"}
        try:
            doc = store.replace_document_lines(doc_no, lines if isinstance(lines, list) else [])
            if body.get("header") and isinstance(body["header"], dict):
                h = body["header"]
                store.apply_gjp_header(
                    doc_no,
                    cost_total=h.get("cost_total"),
                    fee_total=h.get("fee_total"),
                    profit_amt=h.get("profit_amt"),
                    gjp_bill_id=str(h["gjp_bill_id"]) if h.get("gjp_bill_id") is not None else None,
                    gjp_state=str(h["gjp_state"]) if h.get("gjp_state") is not None else None,
                    salesperson=str(h["salesperson"]) if h.get("salesperson") is not None else None,
                )
                doc = store.get_document(int(doc["id"]))
            return {"ok": True, "doc": doc}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/gjp/bill_detail":
        """整包吸收管家婆单据详情 RetObject（进货/销售订单与正式单）。"""
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        from .gjp_bill_sync import apply_bill_detail

        detail = body.get("detail") or body.get("RetObject") or body
        if not isinstance(detail, dict) or not (detail.get("BillNO") or detail.get("billno")):
            return {"ok": False, "error": "缺少单据详情 BillNO"}
        try:
            doc = apply_bill_detail(store, detail)
            return {"ok": True, "doc": doc, "lines": len(doc.get("lines") or []), "user": user}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/gjp/bill_headers":
        """批量吸收列表行（回填 billid / 仓库 / 业务员）。"""
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        from .gjp_bill_sync import apply_list_header

        kind = str(body.get("kind") or "po")
        rows = body.get("rows") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows 须为数组"}
        n = 0
        for r in rows:
            if isinstance(r, dict) and apply_list_header(store, r, kind):
                n += 1
        return {"ok": True, "upserted": n, "kind": kind, "user": user}

    if path == "/api/erp/stock/cost-recalc":
        from .erp_rbac import has_perm, require_perm

        if not (has_perm(user, "erp.inventory.write") or has_perm(user, "erp.products.write")):
            return {"ok": False, "error": "无成本重算权限", "need": "erp.inventory.write"}
        dry = bool(body.get("dry_run")) if "dry_run" in body else False
        backup_info = None
        if not dry and body.get("backup"):
            from .backup_store import BackupError, create_backup

            try:
                backup_info = create_backup(cfg, kind="pre_cost_recalc", label="成本重算前", user=user)
            except BackupError as e:
                return {"ok": False, "error": f"重算前备份失败，成本未被改动：{e}"}
        data = store.cost_recalc(dry_run=dry)
        if backup_info:
            data["backup"] = backup_info
        data["user"] = user
        return data

    if path.startswith("/api/erp/system/"):
        return _system_post(path, body, cfg, user)

    if path == "/api/erp/stock/closing":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.inventory.write") or has_perm(user, "erp.stocktake.write")):
            return {"ok": False, "error": "无结存权限", "need": "erp.inventory.write"}
        data = store.stock_closing_snapshot()
        data["user"] = user
        return data

    if path == "/api/erp/essence/disposition":
        """找方向：采纳 / 忽略（未采纳则第 3 步锁定）。"""
        from .essence_loop import set_disposition

        body = body if isinstance(body, dict) else {}
        try:
            out = set_disposition(
                issue_id=str(body.get("issue_id") or ""),
                action=str(body.get("action") or body.get("disposition") or ""),
                actor=user,
                cfg=cfg,
            )
        except ValueError as e:
            return {"ok": False, "error": str(e), "writes_source_erp": False, "user": user}
        out["user"] = user
        return out

    if path == "/api/erp/essence/approve":
        """消灭问题：人批准后才执行（只写泽众）。"""
        from .essence_loop import approve_plan

        try:
            out = approve_plan(actor=user, cfg=cfg)
        except ValueError as e:
            return {"ok": False, "error": str(e), "writes_source_erp": False, "user": user}
        out["user"] = user
        return out

    if path == "/api/erp/essence/reject":
        """消灭问题：驳回方案，不执行。"""
        from .essence_loop import reject_plan

        try:
            out = reject_plan(actor=user, cfg=cfg)
        except ValueError as e:
            return {"ok": False, "error": str(e), "writes_source_erp": False, "user": user}
        out["user"] = user
        return out

    if path == "/api/erp/essence/resolve":
        """消灭问题：人确认结案（只写泽众侧进度）。"""
        from .essence_loop import resolve_plan

        try:
            out = resolve_plan(actor=user, cfg=cfg)
        except ValueError as e:
            return {"ok": False, "error": str(e), "writes_source_erp": False, "user": user}
        out["user"] = user
        return out

    if path == "/api/erp/essence/sync-mark":
        """卡上同步进度标记（与 absorb 共用；不写原 ERP）。"""
        from .essence_loop import set_sync_running

        body = body if isinstance(body, dict) else {}
        running = bool(body.get("running"))
        out = set_sync_running(
            running,
            progress_pct=body.get("progress_pct"),
            error=str(body.get("error") or "") or None,
            ok_summary=str(body.get("summary") or "") or None,
            actor=user,
        )
        return {"ok": True, "sync": out, "writes_source_erp": False, "user": user}

    if path == "/api/erp/gjp_status":
        """检查管家婆同步状态"""
        from .gjp_web_client import probe_session
        
        result = probe_session(cfg)
        ok = bool(result.get("ok", False))
        return {
            "ok": ok,
            "message": result.get("message", "检查失败" if not ok else "管家婆 API 正常"),
            "code": result.get("code", "error" if not ok else "ok"),
            "token_valid": result.get("has_token", False),
            "expired": result.get("expired", True),
            "user": user,
        }

    if path == "/api/erp/absorb":
        """一键吸收：导出 + 落盘包 + 全量单据状态覆盖 + 空明细补齐 + 订单状态重算。仅老板。"""
        from .erp_rbac import require_boss_absorb

        denied = require_boss_absorb(user)
        if denied:
            return denied
        from .essence_loop import set_sync_running
        from .gjp_one_click import one_click_absorb

        body = body if isinstance(body, dict) else {}
        # 顶栏默认 full_cover；定时增量可传 full_cover:false
        full_cover = body.get("full_cover", True) is not False
        set_sync_running(True, progress_pct=12, actor=user)
        try:
            result = one_click_absorb(
                cfg,
                do_export=body.get("export", True) is not False,
                do_pull=body.get("pull", True) is not False,
                do_live=body.get("live", True) is not False,
                do_pending=body.get("pending", True) is not False,
                do_refresh_states=body.get("refresh_states", True) is not False,
                full_cover=full_cover,
                pagesize=int(body.get("pagesize") or (100 if full_cover else 40)),
                detail_limit=int(body.get("detail_limit") or (80 if full_cover else 15)),
                pending_limit=int(body.get("limit") or (800 if full_cover else 120)),
                workers=int(body.get("workers") or 6),
                date_from=str(body.get("date_from") or "") or None,
                date_to=str(body.get("date_to") or "") or None,
            )
            ok = bool(result.get("ok", True))
            summary = str(result.get("summary") or result.get("error") or ("搞定" if ok else "失败"))
            set_sync_running(
                False,
                progress_pct=100 if ok else 0,
                error=None if ok else summary,
                ok_summary=summary if ok else None,
                actor=user,
            )
            return {
                **result,
                "user": user,
                "snap": result.get("export"),
                "writes_source_erp": False,
            }
        except Exception as exc:  # noqa: BLE001
            set_sync_running(False, progress_pct=0, error=str(exc), actor=user)
            raise

    if path == "/api/erp/gjp/live_sync":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        from .gjp_web_client import sync_from_pull, sync_live, sync_pending_details

        mode = str(body.get("mode") or "auto")
        kinds = body.get("kinds") or ["outbound", "so", "inbound", "po"]
        if isinstance(kinds, str):
            kinds = [k.strip() for k in kinds.split(",") if k.strip()]
        if mode == "pull":
            return {**sync_from_pull(cfg), "user": user}
        if mode == "discover_returns":
            from .gjp_web_client import discover_return_apis

            return {**discover_return_apis(cfg), "user": user}
        if mode == "pending":
            return {
                **sync_pending_details(
                    cfg,
                    kinds=list(kinds) if kinds else None,
                    limit_per_kind=int(body.get("limit") or 200),
                    force=bool(body.get("force")),
                    workers=int(body.get("workers") or 6),
                ),
                "user": user,
            }
        if mode == "live":
            return {
                **sync_live(
                    cfg,
                    kinds=list(kinds),
                    pagesize=int(body.get("pagesize") or 50),
                    detail_limit=int(body.get("detail_limit") or 8),
                    date_from=str(body.get("date_from") or "2026-01-01"),
                    date_to=str(body.get("date_to") or "2035-01-01"),
                ),
                "user": user,
            }
        # auto: 与顶栏一键同通道（默认可跳过 Excel 导出，适合 API 调用）
        from .gjp_one_click import one_click_absorb

        result = one_click_absorb(
            cfg,
            do_export=bool(body.get("export")),
            do_pull=True,
            do_live=True,
            do_pending=True,
            live_kinds=list(kinds) if kinds else None,
            pagesize=int(body.get("pagesize") or 40),
            detail_limit=int(body.get("detail_limit") or 12),
            pending_limit=int(body.get("limit") or 100),
            workers=int(body.get("workers") or 6),
        )
        return {**result, "user": user}

    if path == "/api/erp/gjp/session":
        """本机写入管家婆网页会话（勿提交；*.local.json）。"""
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        from .gjp_web_client import save_session

        token = str(body.get("token") or "").strip()
        esn = str(body.get("esn") or "").strip()
        if not token or not esn:
            return {"ok": False, "error": "需要 token 与 esn"}
        path_s = save_session(token, esn, cfg, source=str(body.get("source") or "api"))
        return {"ok": True, "path": str(path_s), "token_len": len(token), "user": user}

    if path == "/api/erp/archive":
        kind = str(body.get("kind") or "settle").strip()
        action = str(body.get("action") or "add").strip()
        name = str(body.get("name") or "").strip()
        if action == "remove":
            data = store.remove_archive_item(kind, name)
        else:
            data = store.add_archive_item(kind, name)
        data["user"] = user
        return data

    if path == "/api/erp/products":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.products.write") or has_perm(user, "erp.archives.write")):
            return {"ok": False, "error": "无商品建档权限", "need": "erp.products.write"}
        try:
            product = _goods(cfg).save_product(body if isinstance(body, dict) else {})
            return {"ok": True, "product": product, "user": user}
        except (ValueError, KeyError) as e:
            from .os_settings import parse_need_confirm

            nc = parse_need_confirm(e)
            if nc:
                return {"ok": False, "need_confirm": nc[0], "error": nc[1]}
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/adjust-docs" or path.startswith("/api/erp/adjust-docs/"):
        # 调价单 / 成本调整单：保存草稿 / 确认 / 撤销 / 删除草稿（确认前不动商品价格和库存成本）
        from .adjust_store import AdjustStore
        from .erp_rbac import has_perm

        kind = str(body.get("kind") or "price")
        adj = AdjustStore(_store(cfg))
        action = path.rstrip("/").rsplit("/", 1)[-1]
        if action in ("confirm", "revert", "delete"):
            # 权限按单据真实类型判，不信任请求体里的 kind（否则可绕过成本调整的仓库权限）
            try:
                kind = str(adj.get(int(body.get("id") or 0)).get("kind") or kind)
            except (ValueError, KeyError, TypeError) as e:
                return {"ok": False, "error": str(e)}
        need = "erp.inventory.write" if kind == "cost" else "erp.products.write"
        if not (has_perm(user, need) or has_perm(user, "erp.operators")):
            return {"ok": False, "error": "无权限", "need": need}
        try:
            if action == "confirm":
                return {"ok": True, "doc": adj.confirm(int(body.get("id") or 0), user=user), "user": user}
            if action == "revert":
                return {"ok": True, "doc": adj.revert(int(body.get("id") or 0), user=user), "user": user}
            if action == "delete":
                data = adj.delete(int(body.get("id") or 0))
                data["user"] = user
                return data
            return {"ok": True, "doc": adj.save(kind, body, user=user), "user": user}
        except (ValueError, KeyError, TypeError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/product-categories" or path.startswith("/api/erp/product-categories/"):
        # 商品分类（泽众本地维护，不写管家婆）：新增 / 改名 / 换父级 / 删除 / 同级上下移
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.products.write") or has_perm(user, "erp.archives.write") or has_perm(user, "erp.operators")):
            return {"ok": False, "error": "无商品分类维护权限", "need": "erp.products.write"}
        goods = _goods(cfg)
        action = path.rstrip("/").rsplit("/", 1)[-1]
        try:
            if action == "delete":
                data = goods.delete_category(int(body.get("id") or 0))
                data["user"] = user
                return data
            if action == "move":
                rows = goods.move_category(int(body.get("id") or 0), str(body.get("direction") or "up"))
                return {"ok": True, "rows": rows, "user": user}
            parent = body.get("parent_id")
            row = goods.save_category(
                cid=int(body.get("id") or 0),
                name=str(body.get("name") or ""),
                parent_id=int(parent) if parent not in (None, "") else None,
            )
            return {"ok": True, "row": row, "rows": goods.list_categories(), "user": user}
        except (ValueError, KeyError, TypeError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/products/delete":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.products.write") or has_perm(user, "erp.archives.write")):
            return {"ok": False, "error": "无商品建档权限", "need": "erp.products.write"}
        try:
            data = _goods(cfg).delete_product(int(body.get("id") or 0))
            data["user"] = user
            return data
        except (ValueError, KeyError, TypeError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/gjp/goods_categories":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        rows = body.get("rows") or body.get("RetObject") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows 须为数组"}
        n = _goods(cfg).upsert_categories(rows)
        return {"ok": True, "upserted": n, "user": user}

    if path == "/api/erp/gjp/goods_list":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        rows = body.get("rows") or body.get("RetObject") or []
        if not isinstance(rows, list):
            return {"ok": False, "error": "rows 须为数组"}
        gs = _goods(cfg)
        n = 0
        errors = 0
        for r in rows:
            if not isinstance(r, dict):
                continue
            try:
                if gs.upsert_from_list_row(r):
                    n += 1
            except Exception:  # noqa: BLE001
                errors += 1
        return {"ok": True, "upserted": n, "errors": errors, "user": user}

    if path == "/api/erp/gjp/goods_detail":
        denied = require_perm(user, "erp.gjp.sync")
        if denied:
            return denied
        detail = body.get("detail") or body.get("RetObject") or body
        if not isinstance(detail, dict) or not detail.get("GoodsID"):
            return {"ok": False, "error": "缺少 GoodsDetail"}
        try:
            product = _goods(cfg).apply_detail(detail)
            return {"ok": True, "product": product, "user": user}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/settings/return_rate":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.finance.write") or has_perm(user, "erp.operators")):
            return {"ok": False, "error": "无设置权限", "need": "erp.finance.write"}
        cur = store.get_setting("return_rate", {}) or {}
        if not isinstance(cur, dict):
            cur = {}
        cur["default_rate"] = float(
            body.get("default_rate") if body.get("default_rate") is not None else cur.get("default_rate") or 0
        )
        cur["warn_rate"] = float(
            body.get("warn_rate") if body.get("warn_rate") is not None else cur.get("warn_rate") or 5
        )
        cur["note"] = str(body.get("note") if body.get("note") is not None else cur.get("note") or "")
        saved = store.set_setting("return_rate", cur)
        return {"ok": True, "settings": saved, "user": user}

    if path == "/api/erp/settings/os":
        from .erp_rbac import has_perm
        from .os_settings import save_os_settings

        if not (has_perm(user, "erp.operators") or has_perm(user, "erp.archives.write")):
            return {"ok": False, "error": "无基础设置保存权限", "need": "erp.operators"}
        patch = body.get("settings") if isinstance(body.get("settings"), dict) else body
        saved = save_os_settings(store, patch if isinstance(patch, dict) else {}, actor=user)
        return {"ok": True, "settings": saved, "user": user}

    if path == "/api/erp/addon":
        from .addon_store import AddonStore, MENU_TO_KIND

        kind = str(body.get("kind") or "").strip()
        if not kind or (kind not in MENU_TO_KIND and kind not in set(MENU_TO_KIND.values())):
            return {"ok": False, "error": "请指定 kind"}
        store_a = AddonStore(store)
        action = str(body.get("action") or "upsert").strip()
        try:
            if action == "delete":
                data = store_a.delete(kind, str(body.get("id") or ""))
            else:
                data = store_a.upsert(kind, body if isinstance(body, dict) else {}, user=user)
            data["user"] = user
            return data
        except (KeyError, ValueError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/sim/run":
        from .erp_rbac import has_perm
        from .sim_pollution import run_sandbox

        if not has_perm(user, "erp.operators"):
            return {"ok": False, "error": "仅老板可跑模拟污染链路", "need": "erp.operators"}
        # 默认跑全环节沙箱并清污染；body.keep=true 则保留供抽查
        clean = not bool(body.get("keep"))
        if "clean" in body:
            clean = bool(body.get("clean"))
        return run_sandbox(cfg, user=user or "张正博", clean=clean)

    if path == "/api/erp/sim/purge":
        from .erp_rbac import has_perm
        from .sim_pollution import purge_pollution

        if not has_perm(user, "erp.operators"):
            return {"ok": False, "error": "仅老板可清除模拟污染", "need": "erp.operators"}
        hard = body.get("hard")
        if hard is None:
            hard = True
        return purge_pollution(store, user=user or "张正博", hard=bool(hard))

    if path == "/api/erp/partners":
        from .erp_rbac import has_perm, require_perm

        name = str(body.get("name") or "").strip()
        if not name:
            return {"ok": False, "error": "请填写往来单位名称"}
        kind = str(body.get("kind") or "customer").strip()
        if kind not in {"customer", "supplier", "both"}:
            return {"ok": False, "error": "kind 须为 customer / supplier / both"}
        need = "erp.customers.write" if kind == "customer" else (
            "erp.suppliers.write" if kind == "supplier" else None
        )
        if kind == "both":
            if not (has_perm(user, "erp.customers.write") or has_perm(user, "erp.suppliers.write")):
                return {"ok": False, "error": "无客户/供应商建档权限", "need": "erp.customers.write"}
        else:
            denied = require_perm(user, need or "erp.customers.write")
            if denied:
                return denied
        try:
            raw_id = body.get("id")
            if raw_id not in (None, "", 0, "0"):
                partner = store.update_partner(
                    int(raw_id),
                    name=name,
                    kind=kind,
                    contact=str(body.get("contact") or "").strip(),
                    phone=str(body.get("phone") or "").strip(),
                    note=str(body.get("note") or "").strip(),
                )
                return {"ok": True, "id": int(partner["id"]), "partner": partner, "updated": True, "user": user}
            pid = store.upsert_partner(
                name,
                kind=kind,
                contact=str(body.get("contact") or "").strip(),
                phone=str(body.get("phone") or "").strip(),
                note=str(body.get("note") or "").strip(),
            )
            rows = store.list_partners(kind if kind != "both" else None)
            partner = next((r for r in rows if int(r.get("id") or 0) == pid), None)
            return {"ok": True, "id": pid, "partner": partner, "updated": False, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/warehouses":
        from .erp_rbac import has_perm

        if not (has_perm(user, "erp.warehouses.write") or has_perm(user, "erp.inventory.write")):
            return {"ok": False, "error": "无仓库建档权限", "need": "erp.warehouses.write"}
        try:
            rows = store.add_warehouse(str(body.get("name") or body.get("warehouse") or ""))
            return {"ok": True, "rows": rows, "user": user}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/operators":
        from .erp_rbac import require_perm
        from .operators_store import OperatorsStore

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            row = OperatorsStore(store).upsert(body if isinstance(body, dict) else {}, actor=user)
            from .auth_passwords import ensure_password_store

            ensure_password_store(cfg)
            return {"ok": True, "operator": row, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/agent_worklog":
        from .agent_worklog import append_worklog

        try:
            row = append_worklog(
                agent=str(body.get("agent") or user or ""),
                title=str(body.get("title") or ""),
                detail=str(body.get("detail") or ""),
                area=str(body.get("area") or ""),
                status=str(body.get("status") or "done"),
                cfg=cfg,
            )
            return {"ok": True, "row": row, "user": user}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path.startswith("/api/erp/posts/") and path.endswith("/permissions"):
        from .erp_rbac import post_permission_matrix, require_perm, save_post_held_perms

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        parts = path.strip("/").split("/")
        code = parts[3] if len(parts) >= 5 else ""
        held = body.get("held")
        if not isinstance(held, list):
            # 也可传 chips: [{perm, on}]
            chips = body.get("chips")
            held = []
            if isinstance(chips, list):
                for c in chips:
                    if isinstance(c, dict) and c.get("on") and c.get("perm"):
                        held.append(str(c["perm"]))
        try:
            saved = save_post_held_perms(code, held, actor=user)
            return {"ok": True, **saved, **post_permission_matrix(code), "user": user}
        except ValueError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/operators/enable":
        from .erp_rbac import require_perm
        from .operators_store import OperatorsStore

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            row = OperatorsStore(store).set_enabled(
                str(body.get("account") or ""),
                bool(body.get("enabled", True)),
                actor=user,
            )
            return {"ok": True, "operator": row, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/operators/delete":
        from .erp_rbac import require_perm
        from .operators_store import OperatorsStore

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            row = OperatorsStore(store).delete(str(body.get("account") or ""), actor=user)
            return {"ok": True, "operator": row, "deleted": True, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/operators/reset-password":
        from .auth_passwords import reset_password_to_default
        from .erp_rbac import require_perm
        from .operators_store import OperatorsStore

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        acc = str(body.get("account") or "").strip()
        op = OperatorsStore(store).get_by_account(acc)
        if not op:
            return {"ok": False, "error": f"操作员不存在: {acc}"}
        try:
            plain = reset_password_to_default(str(op.get("name") or ""), cfg)
            return {
                "ok": True,
                "account": acc,
                "name": op.get("name"),
                "password": plain,
                "hint": "已重置为默认口令；请通知本人登录后尽快修改",
                "user": user,
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/salespeople":
        from .erp_rbac import has_perm, require_perm

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            row = store.upsert_salesperson(body if isinstance(body, dict) else {})
            return {"ok": True, "row": row, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/salespeople/delete":
        from .erp_rbac import require_perm

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            store.delete_salesperson(str(body.get("id") or ""))
            return {"ok": True, "user": user}
        except KeyError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/salespeople/move":
        from .erp_rbac import require_perm

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        try:
            rows = store.move_salesperson(
                str(body.get("id") or ""),
                direction=str(body.get("direction") or "up"),
            )
            return {"ok": True, "rows": rows, "user": user}
        except KeyError as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/salespeople/sync_gjp":
        from .erp_rbac import require_perm

        denied = require_perm(user, "erp.operators")
        if denied:
            return denied
        data = store.replace_salespeople_from_gjp()
        data["user"] = user
        return data

    if path == "/api/erp/partner-categories" or path.startswith("/api/erp/partner-categories/"):
        from .erp_rbac import has_perm, require_perm
        from .partner_class_store import PartnerClassStore

        # 客户写 / 供应商写 / 操作员 任一即可管分类
        if not (
            has_perm(user, "erp.customers.write")
            or has_perm(user, "erp.suppliers.write")
            or has_perm(user, "erp.operators")
        ):
            denied = require_perm(user, "erp.customers.write")
            if denied:
                return denied
        pcs = PartnerClassStore(store)
        kind = str(body.get("kind") or "customer")
        action = path.rstrip("/").rsplit("/", 1)[-1]
        try:
            if path.rstrip("/").endswith("partner-categories"):
                row = pcs.upsert(kind, body if isinstance(body, dict) else {})
                return {"ok": True, "row": row, "user": user}
            if action == "child":
                row = pcs.add_child(kind, str(body.get("parent_id") or ""), str(body.get("name") or ""))
                return {"ok": True, "row": row, "user": user}
            if action == "delete":
                pcs.delete(kind, str(body.get("id") or ""))
                return {"ok": True, "user": user}
            if action == "move":
                rows = pcs.move(kind, str(body.get("id") or ""), direction=str(body.get("direction") or "up"))
                return {"ok": True, "rows": rows, "user": user}
            if action == "reorder":
                ids = body.get("ids") if isinstance(body.get("ids"), list) else []
                rows = pcs.reorder(kind, [str(x) for x in ids])
                return {"ok": True, "rows": rows, "user": user}
            if action == "clear":
                data = pcs.clear(kind)
                data["user"] = user
                return data
            if action == "sync_gjp":
                data = pcs.replace_from_gjp(kind)
                data["user"] = user
                return data
            return {"ok": False, "error": f"未知动作: {action}"}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path.startswith("/api/erp/archives/"):
        from .archive_store import KIND_KEYS, ArchiveStore
        from .erp_rbac import has_perm

        parts = [p for p in path.strip("/").split("/") if p]
        kind = parts[3] if len(parts) >= 4 else ""
        action = parts[4] if len(parts) >= 5 else ""
        if kind not in KIND_KEYS:
            return {"ok": False, "error": f"未知档案: {kind}"}
        if not (has_perm(user, "erp.archives.write") or has_perm(user, "erp.operators")):
            return {"ok": False, "error": "无档案写权限", "need": "erp.archives.write"}
        arch = ArchiveStore(store)
        try:
            if action == "delete":
                arch.delete(kind, str(body.get("id") or ""))
                return {"ok": True, "user": user}
            if action == "move":
                rows = arch.move(kind, str(body.get("id") or ""), direction=str(body.get("direction") or "up"))
                return {"ok": True, "rows": rows, "user": user}
            if action == "child":
                row = arch.add_child(kind, str(body.get("parent_id") or ""), body)
                return {"ok": True, "row": row, "user": user}
            # upsert
            row = arch.upsert(kind, body if isinstance(body, dict) else {})
            return {"ok": True, "row": row, "user": user}
        except (ValueError, KeyError) as e:
            return {"ok": False, "error": str(e)}

    if path == "/api/erp/webhooks/test":
        from .webhook import emit_event

        event = str(body.get("event") or "ping")
        return emit_event(store, event, {"ping": True, "by": user}, cfg)

    return {"ok": False, "error": "unknown erp route"}
