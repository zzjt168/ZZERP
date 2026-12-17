"""UDM 业务服务层

提供业务 API 的数据访问层封装
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.api.responses import success, error


class UdmService:
    """UDM 业务服务类
    
    封装对 UdmStore 的业务逻辑操作
    """
    
    def __init__(self):
        """初始化 UdmService"""
        self.store = MemoryUdmStore()
    
    def query_customers(
        self,
        tenant_id: str,
        name: Optional[str] = None,
        code: Optional[str] = None,
        level: Optional[str] = None,
        category: Optional[str] = None,
        phone: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询客户列表
        
        Args:
            tenant_id: 租户ID
            name: 客户名称（模糊匹配）
            code: 客户编码
            level: 客户等级
            category: 客户分类
            phone: 联系电话
            page: 页码
            page_size: 每页条数
            
        Returns:
            客户列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if name:
                # 模糊匹配
                filters["name"] = {"$like": f"%{name}%"}
            if code:
                filters["code"] = code
            if level:
                filters["level"] = level
            if category:
                filters["category"] = category
            if phone:
                filters["phone"] = phone
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="md_partner",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="md_partner", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("partner_id", ""),
                    "name": row.get("name", ""),
                    "code": row.get("partner_code", ""),
                    "level": row.get("level", ""),
                    "category": row.get("category", ""),
                    "contact": row.get("contact", ""),
                    "phone": row.get("phone", ""),
                    "email": row.get("email", ""),
                    "address": row.get("address", ""),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", ""),
                    "balance": row.get("balance", 0.0)
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询客户失败: {str(e)}")
    
    def query_sleeping_customers(
        self,
        tenant_id: str,
        days: int = 90,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询沉睡客户
        
        Args:
            tenant_id: 租户ID
            days: 超过多少天未联系视为沉睡
            page: 页码
            page_size: 每页条数
            
        Returns:
            沉睡客户列表
        """
        try:
            # 计算沉睡日期
            cutoff_date = datetime.now() - timedelta(days=days)
            cutoff_str = cutoff_date.strftime("%Y-%m-%d")
            
            # 查询条件：最后联系日期小于等于 cutoff_date
            filters = {
                "tenant_id": tenant_id,
                "last_contact_date": {"$lte": cutoff_str}
            }
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="md_partner",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="md_partner", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("partner_id", ""),
                    "name": row.get("name", ""),
                    "code": row.get("partner_code", ""),
                    "level": row.get("level", ""),
                    "category": row.get("category", ""),
                    "contact": row.get("contact", ""),
                    "phone": row.get("phone", ""),
                    "email": row.get("email", ""),
                    "address": row.get("address", ""),
                    "last_contact_date": row.get("last_contact_date", ""),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询沉睡客户失败: {str(e)}")
    
    def query_products(
        self,
        tenant_id: str,
        name: Optional[str] = None,
        code: Optional[str] = None,
        category: Optional[str] = None,
        spec: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询商品列表
        
        Args:
            tenant_id: 租户ID
            name: 商品名称（模糊匹配）
            code: 商品编码
            category: 商品分类
            spec: 规格
            min_price: 最低价格
            max_price: 最高价格
            page: 页码
            page_size: 每页条数
            
        Returns:
            商品列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if name:
                filters["name"] = {"$like": f"%{name}"}
            if code:
                filters["code"] = code
            if category:
                filters["category"] = category
            if spec:
                filters["spec"] = spec
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="md_product",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="md_product", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("product_id", ""),
                    "name": row.get("name", ""),
                    "code": row.get("sku_code", ""),
                    "category": row.get("category", ""),
                    "unit": row.get("uom", ""),
                    "spec": row.get("spec", ""),
                    "cost": row.get("unit_cost_fen", 0) / 100.0,  # 分转元
                    "price": row.get("list_price_fen", 0) / 100.0,  # 分转元
                    "stock": row.get("stock_qty", 0),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询商品失败: {str(e)}")
    
    def query_products_by_category(
        self,
        tenant_id: str,
        category: str,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        按分类查询商品
        
        Args:
            tenant_id: 租户ID
            category: 商品分类
            page: 页码
            page_size: 每页条数
            
        Returns:
            商品列表
        """
        try:
            # 调用 query_products
            return self.query_products(
                tenant_id=tenant_id,
                category=category,
                page=page,
                page_size=page_size
            )
        except Exception as e:
            raise Exception(f"查询分类商品失败: {str(e)}")
    
    def query_orders(
        self,
        tenant_id: str,
        customer_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询订单列表
        
        Args:
            tenant_id: 租户ID
            customer_id: 客户ID
            customer_name: 客户名称
            status: 订单状态
            start_date: 开始日期
            end_date: 结束日期
            page: 页码
            page_size: 每页条数
            
        Returns:
            订单列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if customer_id:
                filters["customer_id"] = customer_id
            if customer_name:
                filters["customer_name"] = {"$like": f"%{customer_name}%"}
            if status:
                filters["status"] = status
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="doc_header",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="doc_header", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("doc_no", ""),
                    "no": row.get("doc_no", ""),
                    "customer_id": row.get("partner_id", ""),
                    "customer_name": row.get("partner_name", ""),
                    "status": row.get("status", ""),
                    "total_amount": row.get("total_amount_fen", 0) / 100.0,  # 分转元
                    "discount": row.get("discount_fen", 0) / 100.0,  # 分转元
                    "paid_amount": row.get("paid_amount_fen", 0) / 100.0,  # 分转元
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", ""),
                    "items": row.get("items", [])
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询订单失败: {str(e)}")
    
    def query_stocks(
        self,
        tenant_id: str,
        product_id: Optional[str] = None,
        product_name: Optional[str] = None,
        product_code: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        warehouse_name: Optional[str] = None,
        min_quantity: Optional[int] = None,
        max_quantity: Optional[int] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询库存列表
        
        Args:
            tenant_id: 租户ID
            product_id: 商品ID
            product_name: 商品名称
            product_code: 商品编码
            warehouse_id: 仓库ID
            warehouse_name: 仓库名称
            min_quantity: 最小库存
            max_quantity: 最大库存
            page: 页码
            page_size: 每页条数
            
        Returns:
            库存列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if product_id:
                filters["product_id"] = product_id
            if product_name:
                filters["product_name"] = {"$like": f"%{product_name}%"}
            if product_code:
                filters["product_code"] = product_code
            if warehouse_id:
                filters["warehouse_id"] = warehouse_id
            if warehouse_name:
                filters["warehouse_name"] = {"$like": f"%{warehouse_name}%"}
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="md_product",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="md_product", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("product_id", ""),
                    "product_id": row.get("product_id", ""),
                    "product_name": row.get("name", ""),
                    "product_code": row.get("sku_code", ""),
                    "warehouse_id": row.get("warehouse_id", ""),
                    "warehouse_name": row.get("warehouse_name", ""),
                    "quantity": row.get("stock_qty", 0),
                    "unit": row.get("uom", ""),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询库存失败: {str(e)}")
    
    def query_prices(
        self,
        tenant_id: str,
        product_id: Optional[str] = None,
        product_name: Optional[str] = None,
        customer_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询价格列表
        
        Args:
            tenant_id: 租户ID
            product_id: 商品ID
            product_name: 商品名称
            customer_id: 客户ID
            customer_name: 客户名称
            min_price: 最低价格
            max_price: 最高价格
            page: 页码
            page_size: 每页条数
            
        Returns:
            价格列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if product_id:
                filters["product_id"] = product_id
            if product_name:
                filters["product_name"] = {"$like": f"%{product_name}%"}
            if customer_id:
                filters["customer_id"] = customer_id
            if customer_name:
                filters["customer_name"] = {"$like": f"%{customer_name}%"}
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="customer_prices",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="customer_prices", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("id", ""),
                    "product_id": row.get("product_id", ""),
                    "product_name": row.get("product_name", ""),
                    "product_code": row.get("product_code", ""),
                    "customer_id": row.get("customer_id", ""),
                    "customer_name": row.get("customer_name", ""),
                    "price": row.get("price", 0),
                    "unit": row.get("unit", ""),
                    "valid_from": row.get("valid_from", ""),
                    "valid_to": row.get("valid_to", ""),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询价格失败: {str(e)}")
    
    def query_profits(
        self,
        tenant_id: str,
        customer_id: Optional[str] = None,
        customer_name: Optional[str] = None,
        product_id: Optional[str] = None,
        product_name: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询利润列表
        
        Args:
            tenant_id: 租户ID
            customer_id: 客户ID
            customer_name: 客户名称
            product_id: 商品ID
            product_name: 商品名称
            start_date: 开始日期
            end_date: 结束日期
            page: 页码
            page_size: 每页条数
            
        Returns:
            利润列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if customer_id:
                filters["customer_id"] = customer_id
            if customer_name:
                filters["customer_name"] = {"$like": f"%{customer_name}%"}
            if product_id:
                filters["product_id"] = product_id
            if product_name:
                filters["product_name"] = {"$like": f"%{product_name}%"}
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="monthly_gross_profit",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="monthly_gross_profit", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("id", ""),
                    "order_id": row.get("order_id", ""),
                    "order_no": row.get("order_no", ""),
                    "customer_id": row.get("customer_id", ""),
                    "customer_name": row.get("customer_name", ""),
                    "product_id": row.get("product_id", ""),
                    "product_name": row.get("product_name", ""),
                    "product_code": row.get("product_code", ""),
                    "quantity": row.get("quantity", 0),
                    "cost_price": row.get("cost_price", 0),
                    "sell_price": row.get("sell_price", 0),
                    "total_cost": row.get("total_cost", 0),
                    "total_revenue": row.get("total_revenue", 0),
                    "profit": row.get("profit", 0),
                    "profit_margin": row.get("profit_margin", 0),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询利润失败: {str(e)}")
    
    def query_reports(
        self,
        tenant_id: str,
        category: Optional[str] = None,
        title: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询经营报表
        
        Args:
            tenant_id: 租户ID
            category: 报表类型
            title: 报表标题
            start_date: 开始日期
            end_date: 结束日期
            page: 页码
            page_size: 每页条数
            
        Returns:
            报表列表
        """
        try:
            # 构建查询条件
            filters = {"tenant_id": tenant_id}
            
            if category:
                filters["category"] = category
            if title:
                filters["title"] = {"$like": f"%{title}%"}
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 查询数据
            data = self.store.fetch(
                entity="biz_daily",
                tenant_id=tenant_id,
                filters=filters,
                limit=page_size,
                offset=offset
            )
            
            # 计算总数
            total = self.store.count(entity="biz_daily", tenant_id=tenant_id)
            
            # 格式化数据
            items = []
            for row in data:
                item = {
                    "id": row.get("id", ""),
                    "date": row.get("biz_date", ""),
                    "tenant_id": row.get("tenant_id", ""),
                    "tenant_name": row.get("tenant_name", ""),
                    "category": row.get("category", ""),
                    "title": row.get("title", ""),
                    "summary": row.get("summary", ""),
                    "data": row.get("data", {}),
                    "created_at": row.get("created_at", ""),
                    "updated_at": row.get("updated_at", "")
                }
                items.append(item)
            
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        except Exception as e:
            raise Exception(f"查询报表失败: {str(e)}")
    
    def query_suppliers(
        self,
        tenant_id: str,
        name: Optional[str] = None,
        code: Optional[str] = None,
        category: Optional[str] = None,
        phone: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        查询供应商列表
        
        Args:
            tenant_id: 租户ID
            name: 供应商名称（模糊匹配）
            code: 供应商编码
            category: 供应商分类
            phone: 联系电话
            page: 页码
            page_size: 每页条数
            
        Returns:
            供应商列表
        """
        try:
            # 调用 query_customers（供应商和客户使用相同的伙伴模型）
            return self.query_customers(
                tenant_id=tenant_id,
                name=name,
                code=code,
                category=category,
                phone=phone,
                page=page,
                page_size=page_size
            )
        except Exception as e:
            raise Exception(f"查询供应商失败: {str(e)}")
