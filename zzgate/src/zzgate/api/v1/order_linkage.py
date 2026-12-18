"""订单关联查询 API - ZZAUDIT-001"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, List, Dict, Any
from pydantic import BaseModel

from zzgate.api.responses import ok_response, err_response
from zzgate.api.v1.zzgate_erp_connector import ZZGateErpConnector

router = APIRouter(prefix="/api/v1/orders/linkage", tags=["order-linkage"])


class OrderLinkageResponse(BaseModel):
    """订单关联查询响应"""
    order_no: str
    order_type: str
    linked_orders: List[Dict[str, Any]]
    statistics: Dict[str, Any]
    period_stats: Dict[str, Any]
    unlinked_orders: List[Dict[str, Any]]


class OrderLinkageRequest(BaseModel):
    """订单关联查询请求"""
    order_no: str = Query(..., description="订单编号")
    order_type: str = Query("outbound", description="订单类型：so=销售订单, outbound=销售单")


@router.get("", response_model=OrderLinkageResponse)
async def query_order_linkage(
    order_no: str = Query(..., description="输入销售订单编号或销售单编号"),
    order_type: str = Query("outbound", description="订单类型：so=销售订单, outbound=销售单")
):
    """查询订单关联关系
    
    功能：
    1. 输入销售订单编号，查询全部关联销售单
    2. 输入销售单编号，反向查询关联销售订单
    3. 查询订单数量、累计净发货数量、未交付数量及订单执行率
    4. 分别统计2025年4月1日前后的销售单数量和有效订单关联率
    5. 查询2025年4月1日之后未关联有效订单的销售单
    """
    try:
        connector = ZZGateErpConnector()
        store = connector.store
        
        order_no = order_no.strip()
        order_type = order_type.strip().lower()
        
        # 确定查询方向
        if order_type == "so":
            # 销售订单 → 查询关联的销售单（outbound）
            return await query_so_linkage(store, order_no)
        else:
            # 销售单 → 查询关联的销售订单
            return await query_outbound_linkage(store, order_no)
            
    except HTTPException:
        raise
    except Exception as e:
        return err_response(
            request_id="unknown",
            code=2201,
            message=f"查询订单关联失败: {str(e)}",
        )


async def query_so_linkage(store: Any, order_no: str) -> dict:
    """查询销售订单关联的销售单"""
    with store._conn() as con:
        # 获取销售订单信息
        order = con.execute(
            """SELECT id, doc_no, doc_type, doc_date, partner_id, partner_name, 
                      status, total_qty, total_amt, ref_doc_no, created_at, confirmed_at
               FROM documents WHERE doc_no=? AND doc_type='so'""",
            (order_no,)
        ).fetchone()
        
        if not order:
            return err_response(
                request_id="unknown",
                code=2202,
                message=f"销售订单不存在: {order_no}",
            )
        
        order_dict = dict(order)
        
        # 查询关联的销售单（outbound）
        # 通过 ref_doc_no 字段关联
        linked_outbound = con.execute(
            """SELECT d.id, d.doc_no, d.doc_type, d.doc_date, d.status,
                      d.total_qty, d.total_amt, d.confirmed_at, d.ref_doc_no
               FROM documents d
               WHERE d.ref_doc_no = ?
               ORDER BY d.doc_date, d.doc_no""",
            (order_no,)
        ).fetchall()
        
        linked_orders = []
        total_shipped_qty = 0.0
        total_undelivered_qty = 0.0
        total_confirmed_qty = 0.0
        
        for row in linked_outbound:
            outbound = dict(row)
            linked_orders.append(outbound)
            
            # 计算发货数量
            if outbound["status"] == "confirmed":
                lines = con.execute(
                    """SELECT SUM(qty) as total_qty FROM document_lines 
                       WHERE document_id=?""",
                    (outbound["id"],)
                ).fetchone()
                total_shipped_qty += float(lines["total_qty"] or 0)
                total_confirmed_qty += float(order_dict["total_qty"] or 0)
        
        # 计算未交付数量
        total_undelivered_qty = float(order_dict["total_qty"] or 0) - total_shipped_qty
        if total_undelivered_qty < 0:
            total_undelivered_qty = 0.0
        
        # 计算订单执行率
        order_execution_rate = 0.0
        if total_confirmed_qty > 0:
            order_execution_rate = round(total_shipped_qty / total_confirmed_qty * 100, 2)
        
        # 统计分析
        cutoff_date = "2025-04-01"
        
        # 统计2025年4月1日之后的订单
        period_stats = {
            "before_cutoff": {
                "outbound_count": 0,
                "effective_link_rate": 0.0
            },
            "after_cutoff": {
                "outbound_count": 0,
                "effective_link_rate": 0.0
            }
        }
        
        # 2025年4月1日之前的销售单
        before_outbounds = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date < ?""",
            (cutoff_date,)
        ).fetchone()
        period_stats["before_cutoff"]["outbound_count"] = int(before_outbounds["cnt"] or 0)
        
        # 2025年4月1日之后的销售单
        after_outbounds = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date >= ?""",
            (cutoff_date,)
        ).fetchone()
        period_stats["after_cutoff"]["outbound_count"] = int(after_outbounds["cnt"] or 0)
        
        # 计算有效订单关联率
        # 有效订单 = 有ref_doc_no且状态为confirmed的outbound
        before_linked = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date < ? 
               AND ref_doc_no IS NOT NULL AND ref_doc_no != ''""",
            (cutoff_date,)
        ).fetchone()
        
        after_linked = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date >= ? 
               AND ref_doc_no IS NOT NULL AND ref_doc_no != ''""",
            (cutoff_date,)
        ).fetchone()
        
        if period_stats["before_cutoff"]["outbound_count"] > 0:
            period_stats["before_cutoff"]["effective_link_rate"] = round(
                float(before_linked["cnt"] or 0) / period_stats["before_cutoff"]["outbound_count"] * 100, 2
            )
        
        if period_stats["after_cutoff"]["outbound_count"] > 0:
            period_stats["after_cutoff"]["effective_link_rate"] = round(
                float(after_linked["cnt"] or 0) / period_stats["after_cutoff"]["outbound_count"] * 100, 2
            )
        
        # 查询2025年4月1日之后未关联有效订单的销售单
        unlinked_outbounds = con.execute(
            """SELECT d.doc_no, d.doc_date, d.partner_name, d.total_qty, d.total_amt, 
                      d.status, d.confirmed_at
               FROM documents d
               LEFT JOIN documents ref_d ON d.ref_doc_no = ref_d.doc_no
               WHERE d.doc_type='outbound' AND d.doc_date >= ? 
               AND (d.ref_doc_no IS NULL OR d.ref_doc_no = '' OR ref_d.id IS NULL)
               ORDER BY d.doc_date DESC, d.doc_no DESC""",
            (cutoff_date,)
        ).fetchall()
        
        unlinked_orders = []
        for row in unlinked_outbounds:
            unlinked_orders.append(dict(row))
        
        statistics = {
            "total_orders": len(linked_orders),
            "total_shipped_qty": round(total_shipped_qty, 4),
            "total_undelivered_qty": round(total_undelivered_qty, 4),
            "order_execution_rate": order_execution_rate,
            "cutoff_date": cutoff_date
        }
        
        return ok_response(
            request_id="unknown",
            data={
                "order_no": order_no,
                "order_type": "so",
                "linked_orders": linked_orders,
                "statistics": statistics,
                "period_stats": period_stats,
                "unlinked_orders": unlinked_orders
            }
        )


async def query_outbound_linkage(store: Any, order_no: str) -> dict:
    """查询销售单关联的销售订单"""
    with store._conn() as con:
        # 获取销售单信息
        outbound = con.execute(
            """SELECT id, doc_no, doc_type, doc_date, partner_id, partner_name, 
                      status, total_qty, total_amt, ref_doc_no, created_at, confirmed_at
               FROM documents WHERE doc_no=? AND doc_type='outbound'""",
            (order_no,)
        ).fetchone()
        
        if not outbound:
            return err_response(
                request_id="unknown",
                code=2203,
                message=f"销售单不存在: {order_no}",
            )
        
        outbound_dict = dict(outbound)
        
        # 查询关联的销售订单（so）
        # 通过 ref_doc_no 字段关联
        linked_orders = []
        order_no_field = outbound_dict.get("ref_doc_no")
        
        if order_no_field:
            so = con.execute(
                """SELECT id, doc_no, doc_type, doc_date, partner_id, partner_name, 
                          status, total_qty, total_amt, ref_doc_no, created_at, confirmed_at
                   FROM documents WHERE doc_no=? AND doc_type='so'""",
                (order_no_field,)
            ).fetchone()
            
            if so:
                linked_orders.append(dict(so))
        
        # 统计分析
        cutoff_date = "2025-04-01"
        
        # 查询该客户的所有销售订单
        partner_id = outbound_dict.get("partner_id")
        partner_name = outbound_dict.get("partner_name")
        
        # 统计该客户的订单执行情况
        customer_orders = con.execute(
            """SELECT COUNT(*) as cnt, SUM(total_qty) as total_qty,
                      SUM(CASE WHEN status='confirmed' THEN total_qty ELSE 0 END) as confirmed_qty
               FROM documents 
               WHERE doc_type='so' AND partner_name=?""",
            (partner_name,)
        ).fetchone()
        
        statistics = {
            "total_orders": int(customer_orders["cnt"] or 0),
            "total_qty": float(customer_orders["total_qty"] or 0),
            "confirmed_qty": float(customer_orders["confirmed_qty"] or 0),
            "current_outbound_qty": float(outbound_dict["total_qty"] or 0),
            "current_outbound_status": outbound_dict["status"],
            "current_linked_order": order_no_field if order_no_field else None
        }
        
        # 统计2025年4月1日前后的销售单数量和有效订单关联率
        period_stats = {
            "before_cutoff": {
                "outbound_count": 0,
                "effective_link_rate": 0.0
            },
            "after_cutoff": {
                "outbound_count": 0,
                "effective_link_rate": 0.0
            }
        }
        
        # 2025年4月1日之前的销售单
        before_outbounds = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date < ?""",
            (cutoff_date,)
        ).fetchone()
        period_stats["before_cutoff"]["outbound_count"] = int(before_outbounds["cnt"] or 0)
        
        # 2025年4月1日之后的销售单
        after_outbounds = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date >= ?""",
            (cutoff_date,)
        ).fetchone()
        period_stats["after_cutoff"]["outbound_count"] = int(after_outbounds["cnt"] or 0)
        
        # 计算有效订单关联率
        before_linked = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date < ? 
               AND ref_doc_no IS NOT NULL AND ref_doc_no != ''""",
            (cutoff_date,)
        ).fetchone()
        
        after_linked = con.execute(
            """SELECT COUNT(*) as cnt FROM documents 
               WHERE doc_type='outbound' AND doc_date >= ? 
               AND ref_doc_no IS NOT NULL AND ref_doc_no != ''""",
            (cutoff_date,)
        ).fetchone()
        
        if period_stats["before_cutoff"]["outbound_count"] > 0:
            period_stats["before_cutoff"]["effective_link_rate"] = round(
                float(before_linked["cnt"] or 0) / period_stats["before_cutoff"]["outbound_count"] * 100, 2
            )
        
        if period_stats["after_cutoff"]["outbound_count"] > 0:
            period_stats["after_cutoff"]["effective_link_rate"] = round(
                float(after_linked["cnt"] or 0) / period_stats["after_cutoff"]["outbound_count"] * 100, 2
            )
        
        # 查询2025年4月1日之后未关联有效订单的销售单
        unlinked_outbounds = con.execute(
            """SELECT d.doc_no, d.doc_date, d.partner_name, d.total_qty, d.total_amt, 
                      d.status, d.confirmed_at
               FROM documents d
               LEFT JOIN documents ref_d ON d.ref_doc_no = ref_d.doc_no
               WHERE d.doc_type='outbound' AND d.doc_date >= ? 
               AND (d.ref_doc_no IS NULL OR d.ref_doc_no = '' OR ref_d.id IS NULL)
               ORDER BY d.doc_date DESC, d.doc_no DESC""",
            (cutoff_date,)
        ).fetchall()
        
        unlinked_orders = []
        for row in unlinked_outbounds:
            unlinked_orders.append(dict(row))
        
        return ok_response(
            request_id="unknown",
            data={
                "order_no": order_no,
                "order_type": "outbound",
                "linked_orders": linked_orders,
                "statistics": statistics,
                "period_stats": period_stats,
                "unlinked_orders": unlinked_orders
            }
        )
