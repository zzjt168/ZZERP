#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZWorld 经营数据库服务

用途：提供 ZZWorld 经营预测所需的数据读取和分析服务

作者: OpenClaw Agent
创建日期: 2026-12-19
版本: v1.0
"""

import sqlite3
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
import pandas as pd
import numpy as np


class ZZWorldStore:
    """ZZWorld 数据存储服务"""
    
    # 默认数据库路径（Mac 本地）
    DEFAULT_DB_PATH = "/Users/kk/zzerp/data/_系统/zezong_erp.db"
    
    def __init__(self, db_path: Optional[str] = None):
        """
        初始化数据库服务
        
        Args:
            db_path: 数据库路径，默认使用 DEFAULT_DB_PATH
        """
        self.db_path = db_path or self.DEFAULT_DB_PATH
        self.conn = None
        self.cursor = None
        
    def connect(self) -> bool:
        """
        连接到数据库
        
        Returns:
            bool: 连接是否成功
        """
        try:
            if not os.path.exists(self.db_path):
                print(f"❌ 数据库不存在: {self.db_path}")
                return False
                
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
            self.cursor = self.conn.cursor()
            return True
        except Exception as e:
            print(f"❌ 数据库连接失败: {e}")
            return False
    
    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            self.conn = None
            self.cursor = None
    
    def __enter__(self):
        """上下文管理器进入"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器退出"""
        self.close()
    
    # ==================== 基础信息查询 ====================
    
    def get_basic_info(self) -> Dict[str, Any]:
        """
        获取基础信息
        
        Returns:
            dict: 基础信息
        """
        if not self.connect():
            return {"error": "数据库连接失败"}
        
        try:
            # 客户数量
            self.cursor.execute("SELECT COUNT(*) as count FROM partners WHERE category = 'customer'")
            customer_count = self.cursor.fetchone()['count']
            
            # 商品数量
            self.cursor.execute("SELECT COUNT(*) as count FROM products")
            product_count = self.cursor.fetchone()['count']
            
            # 销售订单数量
            self.cursor.execute("SELECT COUNT(*) as count FROM documents WHERE doc_type = 'so'")
            so_count = self.cursor.fetchone()['count']
            
            # 最近30天销售订单
            thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
            self.cursor.execute("""
                SELECT COUNT(*) as count 
                FROM documents 
                WHERE doc_type = 'so' AND date >= ?
            """, (thirty_days_ago,))
            recent_so_count = self.cursor.fetchone()['count']
            
            # 全部销售订单明细数量
            self.cursor.execute("SELECT COUNT(*) as count FROM document_lines")
            so_line_count = self.cursor.fetchone()['count']
            
            return {
                "customer_count": customer_count,
                "product_count": product_count,
                "so_count": so_count,
                "so_line_count": so_line_count,
                "recent_so_count": recent_so_count,
                "database_path": self.db_path,
                "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            return {"error": str(e)}
        finally:
            self.close()
    
    def get_customers_overdue(self, days: int = 55) -> List[Dict[str, Any]]:
        """
        获取超过指定天数未成交的客户
        
        Args:
            days: 未成交天数
            
        Returns:
            list: 客户列表
        """
        if not self.connect():
            return [{"error": "数据库连接失败"}]
        
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            # 获取所有客户
            self.cursor.execute("""
                SELECT p.id, p.name, p.category, p.last_modified, p.balance
                FROM partners p
                WHERE p.category = 'customer'
                ORDER BY p.last_modified ASC
            """)
            
            customers = []
            for row in self.cursor.fetchall():
                customer = dict(row)
                
                # 检查是否有销售订单
                self.cursor.execute("""
                    SELECT MAX(date) as last_order_date
                    FROM documents 
                    WHERE partner_id = ? AND doc_type = 'so'
                """, (customer['id'],))
                
                result = self.cursor.fetchone()
                last_order_date = result['last_order_date'] if result else None
                
                customer['last_order_date'] = last_order_date
                
                # 计算未成交天数
                if last_order_date:
                    days_overdue = (datetime.now() - datetime.strptime(last_order_date, '%Y-%m-%d')).days
                    customer['days_overdue'] = days_overdue
                    customer['is_overdue'] = days_overdue >= days
                else:
                    customer['days_overdue'] = None
                    customer['is_overdue'] = True
                
                customers.append(customer)
            
            # 过滤超期客户
            overdue_customers = [c for c in customers if c['is_overdue']]
            
            return overdue_customers
        except Exception as e:
            return [{"error": str(e)}]
        finally:
            self.close()
    
    def get_customer_rfm(self) -> List[Dict[str, Any]]:
        """
        获取客户 RFM 分析（Recency, Frequency, Monetary）
        
        Returns:
            list: RFM 分析结果
        """
        if not self.connect():
            return [{"error": "数据库连接失败"}]
        
        try:
            # 获取客户基本信息
            self.cursor.execute("""
                SELECT p.id, p.name, p.category, p.balance
                FROM partners p
                WHERE p.category = 'customer'
            """)
            
            customers = {row['id']: dict(row) for row in self.cursor.fetchall()}
            
            # 获取每个客户的订单统计
            self.cursor.execute("""
                SELECT 
                    dl.partner_id,
                    COUNT(dl.document_id) as order_count,
                    SUM(dl.amount) as total_amount,
                    MAX(d.date) as last_order_date
                FROM document_lines dl
                JOIN documents d ON dl.document_id = d.id
                WHERE d.doc_type = 'so'
                GROUP BY dl.partner_id
            """)
            
            for row in self.cursor.fetchall():
                customer_id = row['partner_id']
                if customer_id in customers:
                    customers[customer_id]['order_count'] = row['order_count']
                    customers[customer_id]['total_amount'] = row['total_amount']
                    customers[customer_id]['last_order_date'] = row['last_order_date']
            
            # 计算 RFM 分数
            result = []
            for customer_id, info in customers.items():
                recency = 0  # 最近购买天数（简化为订单数量）
                frequency = info.get('order_count', 0)
                monetary = info.get('total_amount', 0)
                
                # 简单的 RFM 分数
                r_score = min(5, max(1, (frequency // 5) + 1))
                f_score = min(5, max(1, (frequency // 10) + 1))
                m_score = min(5, max(1, (monetary // 10000) + 1))
                
                rfm_score = r_score + f_score + m_score
                
                result.append({
                    'customer_id': customer_id,
                    'customer_name': info.get('name', '未知'),
                    'recency': recency,
                    'frequency': frequency,
                    'monetary': round(monetary, 2),
                    'r_score': r_score,
                    'f_score': f_score,
                    'm_score': m_score,
                    'rfm_score': rfm_score
                })
            
            # 按 RFM 分数排序
            result.sort(key=lambda x: x['rfm_score'], reverse=True)
            
            return result
        except Exception as e:
            return [{"error": str(e)}]
        finally:
            self.close()
    
    def get_sales_analysis(self, days: int = 30) -> Dict[str, Any]:
        """
        获取销售分析
        
        Args:
            days: 分析天数
            
        Returns:
            dict: 销售分析结果
        """
        if not self.connect():
            return {"error": "数据库连接失败"}
        
        try:
            cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            
            # 获取销售订单
            self.cursor.execute("""
                SELECT d.id, d.doc_no, d.date, d.partner_id, d.amount, d.cost_total
                FROM documents d
                WHERE d.doc_type = 'so' AND d.date >= ?
            """, (cutoff_date,))
            
            orders = self.cursor.fetchall()
            
            # 统计分析
            total_amount = sum(float(o['amount']) for o in orders)
            total_cost = sum(float(o['cost_total']) for o in orders)
            total_profit = total_amount - total_cost
            gross_margin_rate = (total_profit / total_amount * 100) if total_amount > 0 else 0
            
            # 按商品统计
            self.cursor.execute("""
                SELECT 
                    dl.product_id,
                    p.name as product_name,
                    SUM(dl.qty) as total_qty,
                    SUM(dl.amount) as total_amount,
                    SUM(dl.cost_total) as total_cost
                FROM document_lines dl
                JOIN documents d ON dl.document_id = d.id
                JOIN products p ON dl.product_id = p.id
                WHERE d.doc_type = 'so' AND d.date >= ?
                GROUP BY dl.product_id
                ORDER BY total_amount DESC
                LIMIT 10
            """, (cutoff_date,))
            
            top_products = [dict(row) for row in self.cursor.fetchall()]
            
            return {
                "period": f"最近{days}天",
                "start_date": cutoff_date,
                "end_date": datetime.now().strftime('%Y-%m-%d'),
                "total_orders": len(orders),
                "total_amount": round(total_amount, 2),
                "total_cost": round(total_cost, 2),
                "total_profit": round(total_profit, 2),
                "gross_margin_rate": round(gross_margin_rate, 2),
                "top_products": top_products
            }
        except Exception as e:
            return {"error": str(e)}
        finally:
            self.close()
    
    def get_customer_value_ranking(self) -> List[Dict[str, Any]]:
        """
        获取客户价值排名
        
        Returns:
            list: 客户价值排名
        """
        if not self.connect():
            return [{"error": "数据库连接失败"}]
        
        try:
            # 获取客户基本信息
            self.cursor.execute("""
                SELECT p.id, p.name, p.category, p.balance
                FROM partners p
                WHERE p.category = 'customer'
            """)
            
            customers = {row['id']: dict(row) for row in self.cursor.fetchall()}
            
            # 获取每个客户的订单统计
            self.cursor.execute("""
                SELECT 
                    dl.partner_id,
                    COUNT(dl.document_id) as order_count,
                    SUM(dl.amount) as total_amount,
                    SUM(dl.cost_total) as total_cost,
                    MAX(d.date) as last_order_date
                FROM document_lines dl
                JOIN documents d ON dl.document_id = d.id
                WHERE d.doc_type = 'so'
                GROUP BY dl.partner_id
            """)
            
            for row in self.cursor.fetchall():
                customer_id = row['partner_id']
                if customer_id in customers:
                    customers[customer_id]['order_count'] = row['order_count']
                    customers[customer_id]['total_amount'] = row['total_amount']
                    customers[customer_id]['total_cost'] = row['total_cost']
                    customers[customer_id]['last_order_date'] = row['last_order_date']
            
            # 计算客户价值
            result = []
            for customer_id, info in customers.items():
                total_amount = info.get('total_amount', 0)
                total_cost = info.get('total_cost', 0)
                order_count = info.get('order_count', 0)
                
                # 简单的价值评分
                gross_profit = total_amount - total_cost
                value_score = gross_profit * 0.6 + order_count * 1000
                
                result.append({
                    'rank': 0,  # 待排序
                    'customer_id': customer_id,
                    'customer_name': info.get('name', '未知'),
                    'total_amount': round(total_amount, 2),
                    'gross_profit': round(gross_profit, 2),
                    'order_count': order_count,
                    'value_score': round(value_score, 2)
                })
            
            # 按价值分数排序
            result.sort(key=lambda x: x['value_score'], reverse=True)
            
            # 添加排名
            for i, item in enumerate(result):
                item['rank'] = i + 1
            
            return result
        except Exception as e:
            return [{"error": str(e)}]
        finally:
            self.close()
    
    def get_product_sales_analysis(self) -> List[Dict[str, Any]]:
        """
        获取商品销售分析
        
        Returns:
            list: 商品销售分析
        """
        if not self.connect():
            return [{"error": "数据库连接失败"}]
        
        try:
            # 获取商品销售统计
            self.cursor.execute("""
                SELECT 
                    dl.product_id,
                    p.name as product_name,
                    p.sku,
                    SUM(dl.qty) as total_qty,
                    SUM(dl.amount) as total_amount,
                    SUM(dl.cost_total) as total_cost,
                    COUNT(DISTINCT dl.document_id) as order_count
                FROM document_lines dl
                JOIN documents d ON dl.document_id = d.id
                JOIN products p ON dl.product_id = p.id
                WHERE d.doc_type = 'so'
                GROUP BY dl.product_id
                ORDER BY total_amount DESC
            """)
            
            result = [dict(row) for row in self.cursor.fetchall()]
            
            # 计算毛利率
            for item in result:
                total_amount = item.get('total_amount', 0)
                total_cost = item.get('total_cost', 0)
                gross_profit = total_amount - total_cost
                item['gross_profit'] = round(gross_profit, 2)
                item['gross_margin_rate'] = round((gross_profit / total_amount * 100) if total_amount > 0 else 0, 2)
            
            return result
        except Exception as e:
            return [{"error": str(e)}]
        finally:
            self.close()


# ==================== 命令行测试 ====================

if __name__ == "__main__":
    store = ZZWorldStore()
    
    print("=" * 80)
    print("ZZWorld 数据库服务测试")
    print("=" * 80)
    
    # 测试 1: 基础信息
    print("\n1. 基础信息:")
    basic_info = store.get_basic_info()
    print(f"   客户数量: {basic_info.get('customer_count', 'N/A')}")
    print(f"   商品数量: {basic_info.get('product_count', 'N/A')}")
    print(f"   销售订单: {basic_info.get('so_count', 'N/A')}")
    print(f"   销售明细: {basic_info.get('so_line_count', 'N/A')}")
    
    # 测试 2: 超期客户
    print(f"\n2. 超过55天未成交的客户:")
    overdue = store.get_customers_overdue(days=55)
    print(f"   共 {len(overdue)} 位客户")
    if overdue and 'error' not in overdue[0]:
        for i, customer in enumerate(overdue[:5]):
            print(f"   {i+1}. {customer.get('name', '未知')} (超期 {customer.get('days_overdue', 'N/A')} 天)")
    
    # 测试 3: 销售分析
    print(f"\n3. 最近30天销售分析:")
    sales = store.get_sales_analysis(days=30)
    if 'error' not in sales:
        print(f"   销售额: {sales.get('total_amount', 0)} 元")
        print(f"   毛利: {sales.get('total_profit', 0)} 元")
        print(f"   毛利率: {sales.get('gross_margin_rate', 0)}%")
        print(f"   订单数: {sales.get('total_orders', 0)}")
    
    # 测试 4: 客户价值排名
    print(f"\n4. 客户价值排名 (前5名):")
    ranking = store.get_customer_value_ranking()
    if ranking and 'error' not in ranking[0]:
        for i, item in enumerate(ranking[:5]):
            print(f"   {i+1}. {item.get('customer_name', '未知')} "
                  f"(价值分 {item.get('value_score', 0):.0f}, "
                  f"毛利 {item.get('gross_profit', 0):.0f})")
    
    # 测试 5: 商品销售分析
    print(f"\n5. 商品销售分析 (TOP5):")
    product_analysis = store.get_product_sales_analysis()
    if product_analysis and 'error' not in product_analysis[0]:
        for i, item in enumerate(product_analysis[:5]):
            print(f"   {i+1}. {item.get('product_name', '未知')} "
                  f"(销售额 {item.get('total_amount', 0):.0f}, "
                  f"毛利率 {item.get('gross_margin_rate', 0):.1f}%)")
    
    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)
