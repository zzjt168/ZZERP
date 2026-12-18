#!/usr/bin/env python3
"""
ZZGate 本地 ERP 数据库连接器
用于临时修复 ZZGate 连接真实 ERP 数据的问题
"""

import sys
import os
from pathlib import Path
from typing import Optional

# 添加项目根目录到 Python 路径
_project_root = Path(__file__).resolve().parents[1]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

# 尝试导入 zezong
try:
    from zezong.erp_store import ErpStore
except ImportError:
    # 尝试另一种导入方式
    import zezong
    from zezong.erp_store import ErpStore


class ZZGateErpConnector:
    """ZZGate ERP 数据库连接器"""
    
    def __init__(self, db_path: Optional[str] = None):
        """初始化 ERP 连接器
        
        Args:
            db_path: ERP 数据库路径，默认从环境变量或默认路径读取
        """
        # 确保 db_path 指向数据库文件，不是父目录
        self.db_path = db_path or self._get_default_db_path()
        db_file = Path(self.db_path)
        
        # zzgate_erp_connector 的任务：直接使用完整数据库路径
        # ErpStore 会从 config["data_hub"] + "_系统/zezong_erp.db" 构建路径
        # 所以这里 config["data_hub"] 应该是 /Users/kk/zzerp/data（不带 _系统）
        # 让 ErpStore 自己去拼接 _系统/zezong_erp.db
        
        # 如果路径是数据库文件本身，data_hub 应该是祖父目录（/Users/kk/zzerp/data）
        # 如果路径是父目录（如 /Users/kk/zzerp/data/_系统），则 data_hub 是父目录
        if db_file.name == "zezong_erp.db" or db_file.suffix == ".db":
            # 路径是数据库文件，data_hub 应该是祖父目录
            self.cfg = {"data_hub": db_file.parent.parent}
        else:
            # 路径是目录，data_hub 是父目录
            self.cfg = {"data_hub": db_file.parent}
        
        self.store = ErpStore(self.cfg)
        print(f"[ZZGateErpConnector] 使用 ERP 数据库: {self.db_path}")
        print(f"[ZZGateErpConnector] config.data_hub: {self.cfg.get('data_hub')}")
    
    @staticmethod
    def _get_default_db_path() -> str:
        """获取默认数据库路径
        
        优先使用 config.json 中的 data_hub 配置
        """
        import os
        import json
        from pathlib import Path
        
        # 优先从 config.json 读取 data_hub 配置
        config_path = Path(__file__).resolve().parents[1] / "config.json"
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                data_hub = config.get("data_hub")
                if data_hub:
                    data_hub_path = Path(data_hub)
                    if data_hub_path.exists():
                        # 遵循原ERP逻辑，在 data_hub 后面加 _系统/zezong_erp.db
                        db_path = data_hub_path / "_系统" / "zezong_erp.db"
                        if db_path.exists():
                            print(f"[ZZGateErpConnector] 从 config.json 读取 data_hub: {data_hub}")
                            print(f"[ZZGateErpConnector] 拼接数据库路径: {db_path}")
                            return str(db_path)
            except Exception as e:
                print(f"[ZZGateErpConnector] 读取 config.json 失败: {e}")
        
        # 尝试多个可能的路径（兼容旧配置）
        possible_paths = [
            os.environ.get("ZZ_ERP_DB_PATH"),
            os.environ.get("ERP_DB_PATH"),
            "/Users/admin/ai-hq/泽众人效管理系统/_系统/zezong_erp.db",
            "/Users/kk/zzerp/data/_系统/zezong_erp.db",  # 本机实际路径
            "/Users/kk/AI_Workspace/zezong-zhiguan/zezong_erp.db",
            str(Path(__file__).resolve().parents[2] / "zezong_erp.db"),
        ]
        
        for path in possible_paths:
            if path and Path(path).exists():
                print(f"[ZZGateErpConnector] 找到数据库: {path}")
                return path
        
        # 如果都没有，返回项目目录下的数据库
        project_db = Path(__file__).resolve().parents[3] / "zezong_erp.db"
        print(f"[ZZGateErpConnector] 使用项目数据库: {project_db}")
        return str(project_db)
    
    def get_customers(self, *, page: int = 1, page_size: int = 20):
        """获取客户列表"""
        partners = self.store.list_partners(kind="customer")
        total = len(partners)
        start = (page - 1) * page_size
        end = start + page_size
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": [self._format_partner(p) for p in partners[start:end]]
            }
        }
    
    def get_all_customers(self):
        """获取所有客户"""
        partners = self.store.list_partners(kind="customer")
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": len(partners),
                "items": [self._format_partner(p) for p in partners]
            }
        }
    
    def get_products(self, *, page: int = 1, page_size: int = 20):
        """获取商品列表"""
        products = self.store.list_products()
        total = len(products)
        start = (page - 1) * page_size
        end = start + page_size
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": [self._format_product(p) for p in products[start:end]]
            }
        }
    
    def get_all_products(self):
        """获取所有商品"""
        products = self.store.list_products()
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": len(products),
                "items": [self._format_product(p) for p in products]
            }
        }
    
    def get_stock(self, *, sku: Optional[str] = None):
        """获取库存"""
        rows = self.store.inventory_rows()
        if sku:
            rows = [r for r in rows if r.get("sku") == sku]
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": len(rows),
                "items": rows
            }
        }
    
    def get_warehouses(self):
        """获取仓库列表"""
        warehouses = self.store.list_warehouses()
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "items": warehouses
            }
        }
    
    def get_order_summary(self, days: int = 30):
        """获取订单汇总"""
        from datetime import datetime, timedelta
        
        # 这里需要实现订单汇总逻辑
        # 简化版：返回最近 N 天的订单数量和金额
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "recent_days": days,
                "total_orders": 0,
                "total_amount": 0.0,
                "note": "订单汇总功能待实现"
            }
        }
    
    def get_order_linkage(self, order_no: str, order_type: str = "outbound"):
        """获取订单关联信息 - ZZAUDIT-001
        
        功能：
        1. 输入销售订单编号，查询全部关联销售单
        2. 输入销售单编号，反向查询关联销售订单
        3. 查询订单数量、累计净发货数量、未交付数量及订单执行率
        4. 分别统计2025年4月1日前后的销售单数量和有效订单关联率
        5. 查询2025年4月1日之后未关联有效订单的销售单
        """
        with self.store._conn() as con:
            order_no = order_no.strip()
            order_type = order_type.strip().lower()
            
            if order_type == "so":
                # 销售订单 → 查询关联的销售单（outbound）
                return self._query_so_linkage(con, order_no)
            else:
                # 销售单 → 查询关联的销售订单
                return self._query_outbound_linkage(con, order_no)
    
    def _query_so_linkage(self, con, order_no: str) -> dict:
        """查询销售订单关联的销售单"""
        # 获取销售订单信息
        order = con.execute(
            """SELECT id, doc_no, doc_type, doc_date, partner_id, partner_name, 
                      status, total_qty, total_amt, ref_doc_no, created_at, confirmed_at
               FROM documents WHERE doc_no=? AND doc_type='so'""",
            (order_no,)
        ).fetchone()
        
        if not order:
            return {
                "code": 1,
                "message": f"销售订单不存在: {order_no}",
                "data": {}
            }
        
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
        
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "order_no": order_no,
                "order_type": "so",
                "linked_orders": linked_orders,
                "statistics": statistics,
                "period_stats": period_stats,
                "unlinked_orders": unlinked_orders
            }
        }
    
    def _query_outbound_linkage(self, con, order_no: str) -> dict:
        """查询销售单关联的销售订单"""
        # 获取销售单信息
        outbound = con.execute(
            """SELECT id, doc_no, doc_type, doc_date, partner_id, partner_name, 
                      status, total_qty, total_amt, ref_doc_no, created_at, confirmed_at
               FROM documents WHERE doc_no=? AND doc_type='outbound'""",
            (order_no,)
        ).fetchone()
        
        if not outbound:
            return {
                "code": 1,
                "message": f"销售单不存在: {order_no}",
                "data": {}
            }
        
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
        
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "order_no": order_no,
                "order_type": "outbound",
                "linked_orders": linked_orders,
                "statistics": statistics,
                "period_stats": period_stats,
                "unlinked_orders": unlinked_orders
            }
        }
    
    def _format_partner(self, partner: dict) -> dict:
        """格式化客户数据"""
        return {
            "id": str(partner.get("id", "")),
            "name": str(partner.get("name", "")),
            "code": str(partner.get("name", "")),  # 暂用 name 作为 code
            "level": "",
            "category": str(partner.get("category", "未分类")),
            "contact": str(partner.get("contact", "")),
            "phone": str(partner.get("phone", "")),
            "email": "",
            "address": "",
            "created_at": str(partner.get("created_at", "")),
            "updated_at": str(partner.get("created_at", "")),
            "balance": 0.0
        }
    
    def _format_product(self, product: dict) -> dict:
        """格式化商品数据"""
        return {
            "id": str(product.get("id", "")),
            "sku": str(product.get("sku", "")),
            "name": str(product.get("name", "")),
            "unit": str(product.get("unit", "PCS")),
            "cost": float(product.get("cost", 0)),
            "price": float(product.get("price", 0)),
            "stock_qty": float(product.get("stock_qty", 0)),
            "available_qty": float(product.get("available_qty", 0)),
        }


def main():
    """测试函数"""
    print("=" * 60)
    print("ZZGate ERP 数据库连接器测试")
    print("=" * 60)
    
    # 创建连接器
    connector = ZZGateErpConnector()
    
    # 测试客户
    print("\n【测试客户查询】")
    result = connector.get_all_customers()
    print(f"客户总数: {result['data']['total']}")
    if result['data']['items']:
        print("前 5 个客户:")
        for i, customer in enumerate(result['data']['items'][:5], 1):
            print(f"  {i}. {customer['name']} - {customer['category']}")
    
    # 测试商品
    print("\n【测试商品查询】")
    result = connector.get_all_products()
    print(f"商品总数: {result['data']['total']}")
    if result['data']['items']:
        print("前 5 个商品:")
        for i, product in enumerate(result['data']['items'][:5], 1):
            print(f"  {i}. {product['sku']} - {product['name']} (¥{product['price']:.2f})")
    
    # 测试库存
    print("\n【测试库存查询】")
    result = connector.get_stock()
    print(f"库存行数: {result['data']['total']}")
    if result['data']['items']:
        print("前 5 个库存行:")
        for i, stock in enumerate(result['data']['items'][:5], 1):
            print(f"  {i}. {stock['sku']} @ {stock['warehouse']}: {stock['qty']} 可用")
    
    # 测试仓库
    print("\n【测试仓库查询】")
    result = connector.get_warehouses()
    print(f"仓库数量: {len(result['data']['items'])}")
    for warehouse in result['data']['items']:
        print(f"  - {warehouse['name']}: {warehouse['sku_count']} SKU")
    
    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
