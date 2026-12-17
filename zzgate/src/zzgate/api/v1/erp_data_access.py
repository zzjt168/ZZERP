"""ZZAPI ERP 数据访问层 - 真实经营数据接入

将 MemoryUdmStore 替换为真实的 ERP 数据库访问。
"""

from typing import List, Optional, Dict, Any
from .zzgate_erp_connector import ZZGateErpConnector


class ErpDataAccess:
    """ERP 数据访问层，使用真实数据库"""
    
    def __init__(self):
        self.connector = ZZGateErpConnector()
    
    # ==================== UDM Store 兼容方法 ====================
    
    def count(self, entity: str, tenant_id: str) -> int:
        """兼容 MemoryUdmStore 的 count 方法"""
        if entity == "md_partner":
            return self.connector.get_all_customers()['data']['total']
        elif entity == "md_product":
            return self.connector.get_all_products()['data']['total']
        return 0
    
    def fetch(self, entity: str, tenant_id: str, filters: dict, *, limit: int, offset: int):
        """兼容 MemoryUdmStore 的 fetch 方法"""
        if entity == "merchant_products":
            # 获取所有商品
            all_products = self.connector.get_all_products()['data']['items']
            
            # 应用过滤条件
            items = []
            for product in all_products:
                if self._match_filters(product, filters):
                    items.append(product)
            
            # 分页
            items = items[offset:offset + limit]
            return items
        elif entity == "merchants":
            # 获取所有客户
            all_customers = self.connector.get_all_customers()['data']['items']
            
            # 应用过滤条件
            items = []
            for customer in all_customers:
                if self._match_filters(customer, filters):
                    items.append(customer)
            
            # 分页
            items = items[offset:offset + limit]
            return items
        return []
    
    def _match_filters(self, row: dict, filters: dict) -> bool:
        """检查行是否匹配过滤条件"""
        for key, value in filters.items():
            if key == "tenant_id":
                continue
            # 模糊匹配
            if isinstance(value, str) and value.startswith("%"):
                pattern = value.strip("%")
                if pattern not in str(row.get(key, "")):
                    return False
            else:
                if row.get(key) != value:
                    return False
        return True
    
    # ==================== 业务方法 ====================
    
    def get_customers(self, *, page: int = 1, page_size: int = 20, name: Optional[str] = None) -> dict:
        """获取客户列表"""
        if name:
            # 模糊查询需要遍历所有客户
            all_customers = self.connector.get_all_customers()
            items = [
                c for c in all_customers['data']['items']
                if name.lower() in c['name'].lower()
            ]
            total = len(items)
            start = (page - 1) * page_size
            end = start + page_size
            items = items[start:end]
        else:
            result = self.connector.get_customers(page=page, page_size=page_size)
            total = result['data']['total']
            items = result['data']['items']
        
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        }
    
    def get_products(self, *, page: int = 1, page_size: int = 20, name: Optional[str] = None, 
                     code: Optional[str] = None, category: Optional[str] = None,
                     spec: Optional[str] = None, min_price: Optional[float] = None,
                     max_price: Optional[float] = None) -> dict:
        """获取商品列表"""
        all_products = self.connector.get_all_products()['data']['items']
        
        # 应用过滤条件
        items = []
        for product in all_products:
            if name and name.lower() not in product.get('name', '').lower():
                continue
            if code and code != product.get('sku', ''):
                continue
            if category and category != product.get('category', ''):
                continue
            if spec and spec != product.get('spec', ''):
                continue
            price = product.get('price', 0)
            if min_price and price < min_price:
                continue
            if max_price and price > max_price:
                continue
            items.append(product)
        
        total = len(items)
        start = (page - 1) * page_size
        end = start + page_size
        items = items[start:end]
        
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "items": items
            }
        }
    
    def get_all_products(self) -> dict:
        """获取所有商品"""
        return self.connector.get_all_products()
    
    def get_stock(self, *, sku: Optional[str] = None) -> dict:
        """获取库存"""
        return self.connector.get_stock(sku=sku)
    
    def get_warehouses(self) -> dict:
        """获取仓库列表"""
        return self.connector.get_warehouses()
    
    def get_orders(self, *, page: int = 1, page_size: int = 20) -> dict:
        """获取订单列表"""
        # TODO: 实现订单查询
        return {
            "code": 0,
            "message": "ok",
            "data": {
                "total": 0,
                "page": page,
                "page_size": page_size,
                "items": []
            }
        }
