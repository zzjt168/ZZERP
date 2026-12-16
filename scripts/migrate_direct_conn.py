#!/usr/bin/env python3
"""商家直连数据库迁移脚本

运行方式：
    python scripts/migrate_direct_conn.py
"""

from __future__ import annotations

import sys
import os
import asyncio
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zzgate.repo.udm_store import MemoryUdmStore
from zzgate.services.direct_conn import MerchantStore, ProductStore, OrderStore


async def run_migration():
    """运行数据库迁移"""
    print("=" * 60)
    print("ZZ Direct 商家直连数据库迁移")
    print("=" * 60)
    
    store = MemoryUdmStore()
    
    # 测试创建表
    print("\n[1/3] 测试创建 merchants 表...")
    try:
        merchant_store = MerchantStore(store)
        print("✓ merchants 表结构初始化完成")
    except Exception as e:
        print(f"✗ merchants 表初始化失败: {e}")
        return False
    
    # 测试创建商品表
    print("\n[2/3] 测试创建 merchant_products 表...")
    try:
        product_store = ProductStore(store)
        print("✓ merchant_products 表结构初始化完成")
    except Exception as e:
        print(f"✗ merchant_products 表初始化失败: {e}")
        return False
    
    # 测试创建订单表
    print("\n[3/3] 测试创建 merchant_orders 表...")
    try:
        order_store = OrderStore(store)
        print("✓ merchant_orders 表结构初始化完成")
    except Exception as e:
        print(f"✗ merchant_orders 表初始化失败: {e}")
        return False
    
    # 测试数据写入
    print("\n[4/4] 测试数据写入...")
    try:
        tenant_id = "test-tenant-migration"
        
        # 创建测试商家
        merchant_data = {
            "merchant_name": "测试商家",
            "category": "餐饮",
            "contact_person": "张三",
            "phone": "13800138000",
            "level": "basic",
        }
        merchant = await merchant_store.create(tenant_id, merchant_data)
        print(f"✓ 创建商家成功: {merchant.merchant_name}")
        
        # 创建测试商品
        product_data = {
            "merchant_id": merchant.id,
            "product_code": "P001",
            "product_name": "测试商品",
            "original_price": 1000,
            "stock_qty": 100,
        }
        product = await product_store.create(tenant_id, product_data)
        print(f"✓ 创建商品成功: {product.product_name}")
        
        # 创建测试订单
        order_data = {
            "merchant_id": merchant.id,
            "customer_name": "李四",
            "customer_phone": "13800138000",
            "items": [
                {
                    "product_id": product.id,
                    "product_name": "测试商品",
                    "quantity": 2,
                    "price": 1000,
                }
            ],
            "total_amount": 2000,
        }
        order = await order_store.create(tenant_id, order_data)
        print(f"✓ 创建订单成功: {order.order_no}")
        
        print("\n" + "=" * 60)
        print("数据库迁移成功！")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"✗ 数据写入失败: {e}")
        return False


def main():
    """主函数"""
    try:
        success = asyncio.run(run_migration())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n操作已取消")
        sys.exit(1)


if __name__ == "__main__":
    main()
