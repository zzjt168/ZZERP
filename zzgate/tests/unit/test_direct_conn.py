"""商家直连系统单元测试
"""

import pytest
import asyncio
from datetime import datetime, timezone
from typing import Optional

from zzgate.services.direct_conn import (
    Merchant,
    Product,
    Order,
    MerchantStore,
    ProductStore,
    OrderStore,
    DirectConnService,
)


class TestMerchantStore:
    """商家数据访问层测试"""
    
    def setup_method(self):
        """测试前初始化"""
        self.store = MerchantStore()
    
    def test_create_merchant(self):
        """测试创建商家"""
        merchant = Merchant(
            tenant_id="test-tenant-001",
            merchant_name="测试商家",
            category="餐饮",
            phone="13800138000",
        )
        
        assert merchant.tenant_id == "test-tenant-001"
        assert merchant.merchant_name == "测试商家"
        assert merchant.category == "餐饮"
    
    def test_merchant_defaults(self):
        """测试商家默认值"""
        merchant = Merchant(
            tenant_id="test-tenant-002",
            merchant_name="默认商家",
        )
        
        assert merchant.level == "basic"
        assert merchant.status == "active"
        assert merchant.ai_enabled is False
        assert merchant.auto_accept_orders is True


class TestProductStore:
    """商品数据访问层测试"""
    
    def setup_method(self):
        """测试前初始化"""
        self.store = ProductStore()
    
    def test_create_product(self):
        """测试创建商品"""
        product = Product(
            tenant_id="test-tenant-001",
            merchant_id=1,
            product_code="P001",
            product_name="测试商品",
            original_price=1000,  # 10元
        )
        
        assert product.product_code == "P001"
        assert product.product_name == "测试商品"
        assert product.original_price == 1000
        assert product.status == "active"
    
    def test_product_stock(self):
        """测试商品库存"""
        product = Product(
            tenant_id="test-tenant-001",
            merchant_id=1,
            product_code="P002",
            product_name="库存商品",
            original_price=2000,
            stock_qty=100,
            safety_stock=10,
        )
        
        assert product.stock_qty == 100
        assert product.safety_stock == 10
        assert product.has_delivery is True


class TestOrderStore:
    """订单数据访问层测试"""
    
    def setup_method(self):
        """测试前初始化"""
        self.store = OrderStore()
    
    def test_create_order(self):
        """测试创建订单"""
        order = Order(
            tenant_id="test-tenant-001",
            merchant_id=1,
            customer_name="张三",
            customer_phone="13800138000",
            items=[
                {
                    "product_id": 1,
                    "product_name": "测试商品",
                    "quantity": 2,
                    "price": 1000,
                }
            ],
            total_amount=2000,
        )
        
        assert order.customer_name == "张三"
        assert order.total_amount == 2000
        assert order.status == "pending"
    
    def test_order_items_count(self):
        """测试订单商品数量"""
        items = [
            {"product_id": 1, "quantity": 1, "price": 1000},
            {"product_id": 2, "quantity": 2, "price": 2000},
        ]
        
        order = Order(
            tenant_id="test-tenant-001",
            merchant_id=1,
            customer_name="李四",
            items=items,
            total_amount=5000,
        )
        
        assert len(order.items) == 2
        assert order.items_count == 2
        assert order.items_total == 5000


class TestDirectConnService:
    """核心业务服务测试"""
    
    def setup_method(self):
        """测试前初始化"""
        self.service = DirectConnService()
    
    def test_create_merchant(self):
        """测试创建商家服务"""
        data = {
            "merchant_name": "测试餐饮店",
            "category": "餐饮",
            "contact_person": "王五",
            "phone": "13800138000",
        }
        
        # 异步测试需要特殊处理
        async def run_test():
            merchant = await self.service.create_merchant("test-tenant-001", data)
            assert merchant.merchant_name == "测试餐饮店"
            assert merchant.category == "餐饮"
            assert merchant.level == "basic"
        
        asyncio.run(run_test())
    
    def test_create_product(self):
        """测试创建商品服务"""
        data = {
            "merchant_id": 1,
            "product_code": "P001",
            "product_name": "招牌菜",
            "original_price": 5000,
            "ai_generate_desc": True,
        }
        
        async def run_test():
            product = await self.service.create_product("test-tenant-001", data)
            assert product.product_name == "招牌菜"
            assert product.original_price == 5000
        
        asyncio.run(run_test())
    
    def test_create_order(self):
        """测试创建订单服务"""
        data = {
            "merchant_id": 1,
            "customer_name": "客户A",
            "customer_phone": "13800138000",
            "items": [
                {
                    "product_id": 1,
                    "product_name": "招牌菜",
                    "quantity": 2,
                    "price": 5000,
                }
            ],
            "total_amount": 10000,
            "auto_accept": True,
        }
        
        async def run_test():
            order = await self.service.create_order("test-tenant-001", data)
            assert order.customer_name == "客户A"
            assert order.total_amount == 10000
        
        asyncio.run(run_test())
    
    def test_ai_generate_product_desc(self):
        """测试AI生成商品描述"""
        async def run_test():
            desc = await self.service._ai_generate_product_desc(
                "红烧肉", "中餐", "五花肉、酱油、糖"
            )
            assert "红烧肉" in desc
            assert "五花肉" in desc
            assert "中餐" in desc
        
        asyncio.run(run_test())


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
