"""ZZWorld 数据访问层。

复用 ZZERP 现有的 ErpStore 和 erp_api.py 进行数据访问，
确保符合数据来源规范（禁止硬编码、模拟数据）。
"""
from __future__ import annotations

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

# 复用 ZZERP 现有数据访问层
try:
    from zezong.erp_store import ErpStore
except ImportError:
    # 本地开发时可能不在 zezong 目录下
    from erp_store import ErpStore

logger = logging.getLogger(__name__)


class ZZWorldStore:
    """ZZWorld 数据访问层，复用 ErpStore 访问真实 ERP 数据库。
    
    规范要求：
    - ✅ 复用 ErpStore 访问数据库
    - ✅ 使用 erp_api.py 的统计分析接口
    - ✅ 动态读取真实数据（客户、订单、采购记录）
    - ❌ 禁止写死数据（55天未成交客户必须通过真实订单动态计算）
    - ❌ 禁止模拟数据（经营数据不得硬编码）
    """

    def __init__(self, db_path: Optional[str] = None):
        """初始化 ZZWorldStore。
        
        Args:
            db_path: 数据库路径，如果为 None 则使用默认路径
        """
        self.db_path = db_path or "/Users/kk/zzerp/data/_系统/zezong_erp.db"
        self.erp_store = ErpStore(self.db_path)
        logger.info(f"ZZWorldStore initialized with db_path={self.db_path}")

    # ============ 客户相关查询 ============

    def get_all_customers(self, limit: int = 1000) -> List[Dict[str, Any]]:
        """获取所有客户列表（来自 partners 表）。
        
        Returns:
            客户列表，每条记录包含 id, name, contact, phone, note, created_at
        """
        query = """
        SELECT id, kind, name, contact, phone, note, created_at
        FROM partners
        WHERE kind IN ('customer', 'both')
        ORDER BY name
        LIMIT ?
        """
        return self.erp_store._fetch_all(query, (limit,))

    def get_customer_by_id(self, customer_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取单个客户信息。
        
        Args:
            customer_id: 客户 ID
            
        Returns:
            客户信息，如果不存在则返回 None
        """
        query = """
        SELECT id, kind, name, contact, phone, phone2, email, fax, address, 
               zip_code, tax_no, bank_name, bank_account, credit_limit, 
               discount_rate, note, created_at, updated_at
        FROM partners
        WHERE id = ?
        """
        return self.erp_store._fetch_one(query, (customer_id,))

    def get_customer_order_stats(self, customer_id: int, days: int = 365) -> Dict[str, Any]:
        """获取客户订单统计。
        
        Args:
            customer_id: 客户 ID
            days: 统计天数（默认 365 天）
            
        Returns:
            订单统计信息
        """
        # 计算日期范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 查询订单统计
        order_stats = self.erp_store._fetch_one("""
        SELECT 
            COUNT(*) as total_orders,
            SUM(CASE WHEN doc_type = 'so' THEN 1 ELSE 0 END) as sales_orders,
            SUM(CASE WHEN doc_type = 'po' THEN 1 ELSE 0 END) as purchase_orders,
            SUM(CASE WHEN doc_type = 'outbound' THEN 1 ELSE 0 END) as outbound_orders,
            SUM(CASE WHEN doc_type = 'inbound' THEN 1 ELSE 0 END) as inbound_orders,
            SUM(CASE WHEN doc_type IN ('so', 'outbound') THEN 
                (SELECT SUM(amount) FROM documents_items di 
                 WHERE di.doc_id = documents.id) ELSE 0 END) as total_sales,
            MAX(created_at) as last_order_date
        FROM documents
        WHERE partner_id = ?
        AND created_at >= datetime('now', ?)
        """, (customer_id, f'-{days} days'))
        
        return order_stats or {
            "total_orders": 0,
            "sales_orders": 0,
            "purchase_orders": 0,
            "outbound_orders": 0,
            "inbound_orders": 0,
            "total_sales": 0.0,
            "last_order_date": None
        }

    # ============ 商品相关查询 ============

    def get_all_products(self, limit: int = 1000) -> List[Dict[str, Any]]:
        """获取所有商品列表（来自 goods 表）。
        
        Returns:
            商品列表
        """
        query = """
        SELECT id, sku, name, unit, cost, price, category, stock, 
               min_stock, max_stock, supplier_id, note, created_at
        FROM goods
        ORDER BY name
        LIMIT ?
        """
        return self.erp_store._fetch_all(query, (limit,))

    def get_product_by_id(self, product_id: int) -> Optional[Dict[str, Any]]:
        """根据 ID 获取单个商品信息。
        
        Args:
            product_id: 商品 ID
            
        Returns:
            商品信息，如果不存在则返回 None
        """
        query = """
        SELECT id, sku, name, unit, cost, price, category, stock, 
               min_stock, max_stock, supplier_id, note, created_at
        FROM goods
        WHERE id = ?
        """
        return self.erp_store._fetch_one(query, (product_id,))

    def get_product_sales_stats(self, product_id: int, days: int = 365) -> Dict[str, Any]:
        """获取商品销售统计。
        
        Args:
            product_id: 商品 ID
            days: 统计天数
            
        Returns:
            销售统计信息
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        stats = self.erp_store._fetch_one("""
        SELECT 
            COUNT(*) as total_orders,
            SUM(CASE WHEN doc_type IN ('so', 'outbound') THEN 1 ELSE 0 END) as sales_count,
            SUM(CASE WHEN doc_type IN ('po', 'inbound') THEN 1 ELSE 0 END) as purchase_count,
            SUM(CASE WHEN doc_type IN ('so', 'outbound') THEN quantity ELSE 0 END) as total_sold,
            SUM(CASE WHEN doc_type IN ('po', 'inbound') THEN quantity ELSE 0 END) as total_bought,
            AVG(CASE WHEN doc_type IN ('so', 'outbound') THEN price ELSE NULL END) as avg_sales_price,
            AVG(CASE WHEN doc_type IN ('po', 'inbound') THEN price ELSE NULL END) as avg_purchase_price
        FROM documents_items di
        JOIN documents d ON di.doc_id = d.id
        WHERE di.goods_id = ?
        AND d.created_at >= datetime('now', ?)
        """, (product_id, f'-{days} days'))
        
        return stats or {
            "total_orders": 0,
            "sales_count": 0,
            "purchase_count": 0,
            "total_sold": 0.0,
            "total_bought": 0.0,
            "avg_sales_price": 0.0,
            "avg_purchase_price": 0.0
        }

    # ============ 订单相关查询 ============

    def get_recent_orders(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取最近的订单列表。
        
        Args:
            limit: 返回数量
            
        Returns:
            订单列表
        """
        query = """
        SELECT id, doc_type, doc_no, partner_id, date, created_at, 
               status, total_amount, note, created_by
        FROM documents
        ORDER BY created_at DESC
        LIMIT ?
        """
        return self.erp_store._fetch_all(query, (limit,))

    def get_orders_by_customer(self, customer_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        """获取指定客户的订单列表。
        
        Args:
            customer_id: 客户 ID
            limit: 返回数量
            
        Returns:
            订单列表
        """
        query = """
        SELECT id, doc_type, doc_no, partner_id, date, created_at, 
               status, total_amount, note, created_by
        FROM documents
        WHERE partner_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """
        return self.erp_store._fetch_all(query, (customer_id, limit))

    # ============ 未成交客户查询 ============

    def get_inactive_customers(self, days: int = 55) -> List[Dict[str, Any]]:
        """获取 N 天未成交的客户列表。
        
        Args:
            days: 未成交天数阈值
            
        Returns:
            未成交客户列表
        """
        query = """
        SELECT p.id, p.name, p.contact, p.phone, p.note,
               MAX(d.created_at) as last_order_date,
               julianday('now') - julianday(MAX(d.created_at)) as days_inactive
        FROM partners p
        LEFT JOIN documents d ON p.id = d.partner_id 
            AND d.doc_type IN ('so', 'outbound', 'po', 'inbound')
        WHERE p.kind IN ('customer', 'both')
        GROUP BY p.id
        HAVING days_inactive > ?
        ORDER BY days_inactive DESC
        """
        return self.erp_store._fetch_all(query, (days,))

    # ============ 流失风险客户查询 ============

    def get_churn_risk_customers(self, threshold: float = 0.7) -> List[Dict[str, Any]]:
        """获取流失风险客户（基于规则）。
        
        Args:
            threshold: 流失风险阈值
            
        Returns:
            流失风险客户列表
        """
        # 获取最近 90 天有订单的客户
        recent_customers = self.erp_store._fetch_all("""
        SELECT DISTINCT partner_id
        FROM documents
        WHERE created_at >= datetime('now', '-90 days')
        """)
        
        # 获取所有客户
        all_customers = self.get_all_customers()
        
        # 计算流失风险（简化版）
        churn_risk_customers = []
        for customer in all_customers:
            customer_id = customer['id']
            
            # 获取最近订单
            last_order = self.erp_store._fetch_one("""
            SELECT created_at FROM documents 
            WHERE partner_id = ? 
            ORDER BY created_at DESC 
            LIMIT 1
            """, (customer_id,))
            
            if last_order:
                days_since_last_order = (datetime.now() - datetime.fromisoformat(last_order['created_at'])).days
                if days_since_last_order > 30:
                    # 简单规则：超过 30 天未下单，风险 +1
                    risk_score = min(1.0, days_since_last_order / 90)
                    if risk_score >= threshold:
                        churn_risk_customers.append({
                            **customer,
                            "days_since_last_order": days_since_last_order,
                            "churn_risk_score": round(risk_score, 3)
                        })
        
        return churn_risk_customers

    # ============ 报价与毛利模拟 ============

    def calculate_margin(self, product_id: int, sell_price: float) -> Dict[str, Any]:
        """计算商品毛利。
        
        Args:
            product_id: 商品 ID
            sell_price: 销售价格
            
        Returns:
            毛利计算结果
        """
        product = self.get_product_by_id(product_id)
        if not product:
            return {"error": "Product not found"}
        
        cost_price = product['cost']
        margin_amount = sell_price - cost_price
        margin_rate = margin_amount / sell_price if sell_price > 0 else 0
        
        return {
            "product_id": product_id,
            "product_name": product['name'],
            "cost_price": cost_price,
            "sell_price": sell_price,
            "margin_amount": round(margin_amount, 2),
            "margin_rate": round(margin_rate, 4)
        }

    def simulate_margin(self, product_id: int, price_range: List[float]) -> List[Dict[str, Any]]:
        """模拟不同价格下的毛利。
        
        Args:
            product_id: 商品 ID
            price_range: 价格范围列表
            
        Returns:
            不同价格下的毛利结果
        """
        product = self.get_product_by_id(product_id)
        if not product:
            return [{"error": "Product not found"}]
        
        cost_price = product['cost']
        results = []
        
        for price in price_range:
            margin_amount = price - cost_price
            margin_rate = margin_amount / price if price > 0 else 0
            results.append({
                "price": round(price, 2),
                "margin_amount": round(margin_amount, 2),
                "margin_rate": round(margin_rate, 4)
            })
        
        return results

    # ============ 插入预测结果（专用表） ============

    def insert_prediction_result(self, prediction_type: str, record_id: int, 
                                  prediction: Dict[str, Any]) -> int:
        """插入预测结果到专用表。
        
        Args:
            prediction_type: 预测类型（customer_churn, customer成交, product_sales 等）
            record_id: 关联记录 ID
            prediction: 预测结果
            
        Returns:
            插入的记录 ID
        """
        # 确保 predictions 表存在
        self.erp_store._execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_type TEXT NOT NULL,
            record_id INTEGER NOT NULL,
            prediction_data TEXT NOT NULL,
            created_at TEXT NOT NULL,
            INDEX idx_predictions_type (prediction_type),
            INDEX idx_predictions_record (record_id)
        )
        """)
        
        query = """
        INSERT INTO predictions (prediction_type, record_id, prediction_data, created_at)
        VALUES (?, ?, ?, ?)
        """
        result = self.erp_store._execute(query, (
            prediction_type,
            record_id,
            json.dumps(prediction, ensure_ascii=False),
            datetime.now().isoformat()
        ))
        
        return self.erp_store._fetch_one("SELECT last_insert_rowid() as id")['id']
