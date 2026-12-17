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
