#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZZWorld 第一批功能 - 数据健康检查

用途：执行 ZZWorld 基线代码的数据健康检查

作者: OpenClaw Agent
创建日期: 2026-12-19
版本: v1.0
"""

import sys
import os
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.zzworld_store import ZZWorldStore


def test_1_database_health_check():
    """
    测试 1: ERP 真实数据健康检查
    检查数据库完整性
    """
    print("\n" + "=" * 80)
    print("测试 1: ERP 真实数据健康检查")
    print("=" * 80)
    
    store = ZZWorldStore()
    basic_info = store.get_basic_info()
    store.close()
    
    if "error" in basic_info:
        print(f"❌ 数据库连接失败: {basic_info['error']}")
        return False, 0
    
    # 检查客户数量
    customer_count = basic_info.get('customer_count', 0)
    if customer_count >= 500:
        print(f"✅ 客户数量正常: {customer_count} (阈值: 500)")
        customer_score = 10
    else:
        print(f"⚠️ 客户数量不足: {customer_count} (阈值: 500)")
        customer_score = 5
    
    # 检查商品数量
    product_count = basic_info.get('product_count', 0)
    if product_count >= 1000:
        print(f"✅ 商品数量正常: {product_count} (阈值: 1000)")
        product_score = 10
    else:
        print(f"⚠️ 商品数量不足: {product_count} (阈值: 1000)")
        product_score = 5
    
    # 检查销售订单数量
    so_count = basic_info.get('so_count', 0)
    if so_count >= 5000:
        print(f"✅ 销售订单数量正常: {so_count} (阈值: 5000)")
        so_score = 10
    else:
        print(f"⚠️ 销售订单数量不足: {so_count} (阈值: 5000)")
        so_score = 5
    
    # 计算总体健康分
    total_score = customer_score + product_score + so_score
    
    print(f"\n📊 数据健康分: {total_score}/30")
    
    return True, total_score


def test_2_sales_analysis_recent_30_90_365():
    """
    测试 2: 最近30天/90天/365天销售分析
    时间序列统计
    """
    print("\n" + "=" * 80)
    print("测试 2: 最近30天/90天/365天销售分析")
    print("=" * 80)
    
    store = ZZWorldStore()
    
    for days in [30, 90, 365]:
        sales = store.get_sales_analysis(days=days)
        
        if "error" in sales:
            print(f"❌ {days}天销售分析失败: {sales['error']}")
            continue
        
        print(f"\n📅 最近{days}天销售分析:")
        print(f"   销售额: {sales.get('total_amount', 0):,.0f} 元")
        print(f"   毛利: {sales.get('total_profit', 0):,.0f} 元")
        print(f"   毛利率: {sales.get('gross_margin_rate', 0):.2f}%")
        print(f"   订单数: {sales.get('total_orders', 0)}")
        
        # 检查数据完整性
        if sales.get('total_amount', 0) > 0:
            print(f"   ✅ 数据完整")
        else:
            print(f"   ⚠️ 无销售数据")
    
    store.close()
    return True


def test_3_customer_purchase_frequency():
    """
    测试 3: 客户采购频率变化
    RFM 分析
    """
    print("\n" + "=" * 80)
    print("测试 3: 客户采购频率变化 (RFM 分析)")
    print("=" * 80)
    
    store = ZZWorldStore()
    rfm = store.get_customer_rfm()
    store.close()
    
    if "error" in rfm[0]:
        print(f"❌ RFM 分析失败: {rfm[0]['error']}")
        return False
    
    print(f"\n📊 RFM 分析结果 (前10名):")
    for i, item in enumerate(rfm[:10]):
        print(f"   {i+1}. {item.get('customer_name', '未知')}")
        print(f"      订单数: {item.get('frequency', 0)}")
        print(f"      消费额: {item.get('monetary', 0):,.0f} 元")
        print(f"      RFM 分数: {item.get('rfm_score', 0)}")
    
    return True


def test_4_customer_churn_risk():
    """
    测试 4: 客户流失风险分析
    离散度分析
    """
    print("\n" + "=" * 80)
    print("测试 4: 客户流失风险分析")
    print("=" * 80)
    
    store = ZZWorldStore()
    overdue = store.get_customers_overdue(days=55)
    store.close()
    
    if "error" in overdue[0]:
        print(f"❌ 超期客户查询失败: {overdue[0]['error']}")
        return False
    
    print(f"\n⚠️ 超过55天未成交的客户: {len(overdue)} 位")
    
    # 风险分类
    high_risk = [c for c in overdue if c.get('days_overdue', 0) > 90]
    medium_risk = [c for c in overdue if 55 <= c.get('days_overdue', 0) <= 90]
    low_risk = [c for c in overdue if c.get('days_overdue', 0) < 55]
    
    print(f"   高风险 (>90天): {len(high_risk)} 位")
    print(f"   中风险 (55-90天): {len(medium_risk)} 位")
    print(f"   低风险 (<55天): {len(low_risk)} 位")
    
    # 高风险客户详情
    if high_risk:
        print(f"\n🔴 高风险客户 (前5位):")
        for customer in high_risk[:5]:
            print(f"   - {customer.get('name', '未知')} (超期 {customer.get('days_overdue', 'N/A')} 天)")
    
    return True


def test_5_filter_customers_overdue_55():
    """
    测试 5: 超过55天未成交客户筛选
    规则筛选
    """
    print("\n" + "=" * 80)
    print("测试 5: 超过55天未成交客户筛选")
    print("=" * 80)
    
    store = ZZWorldStore()
    overdue = store.get_customers_overdue(days=55)
    store.close()
    
    if "error" in overdue[0]:
        print(f"❌ 超期客户查询失败: {overdue[0]['error']}")
        return False
    
    print(f"\n📊 筛选结果: {len(overdue)} 位客户超期超过55天")
    
    # 按超期天数排序
    sorted_customers = sorted(overdue, key=lambda x: x.get('days_overdue', 0), reverse=True)
    
    print(f"\n⚠️ 最需要唤醒的客户 (前10位):")
    for i, customer in enumerate(sorted_customers[:10]):
        days = customer.get('days_overdue', 'N/A')
        name = customer.get('name', '未知')
        balance = customer.get('balance', 0)
        print(f"   {i+1}. {name} (超期 {days} 天, 余额 {balance})")
    
    return True


def test_6_customer_value_ranking():
    """
    测试 6: 客户价值排名
    LTV 计算
    """
    print("\n" + "=" * 80)
    print("测试 6: 客户价值排名")
    print("=" * 80)
    
    store = ZZWorldStore()
    ranking = store.get_customer_value_ranking()
    store.close()
    
    if "error" in ranking[0]:
        print(f"❌ 客户价值排名失败: {ranking[0]['error']}")
        return False
    
    print(f"\n🏆 客户价值排名 (TOP10):")
    for i, item in enumerate(ranking[:10]):
        name = item.get('customer_name', '未知')
        value_score = item.get('value_score', 0)
        gross_profit = item.get('gross_profit', 0)
        order_count = item.get('order_count', 0)
        
        print(f"   {i+1}. {name}")
        print(f"      价值分: {value_score:.0f}")
        print(f"      毛利: {gross_profit:,.0f} 元")
        print(f"      订单数: {order_count}")
    
    return True


def test_7_product_sales_analysis():
    """
    测试 7: 商品销售变化分析
    商品维度统计
    """
    print("\n" + "=" * 80)
    print("测试 7: 商品销售变化分析")
    print("=" * 80)
    
    store = ZZWorldStore()
    analysis = store.get_product_sales_analysis()
    store.close()
    
    if "error" in analysis[0]:
        print(f"❌ 商品销售分析失败: {analysis[0]['error']}")
        return False
    
    print(f"\n📊 商品销售分析 (TOP10):")
    for i, item in enumerate(analysis[:10]):
        name = item.get('product_name', '未知')
        sku = item.get('sku', 'N/A')
        total_amount = item.get('total_amount', 0)
        gross_profit = item.get('gross_profit', 0)
        margin_rate = item.get('gross_margin_rate', 0)
        total_qty = item.get('total_qty', 0)
        
        print(f"   {i+1}. {name} ({sku})")
        print(f"      销售额: {total_amount:,.0f} 元")
        print(f"      毛利: {gross_profit:,.0f} 元")
        print(f"      毛利率: {margin_rate:.1f}%")
        print(f"      销量: {total_qty}")
    
    return True


def test_8_quote_gross_profit_commission_simulation():
    """
    测试 8: 报价、毛利、佣金模拟
    成本核算
    """
    print("\n" + "=" * 80)
    print("测试 8: 报价、毛利、佣金模拟")
    print("=" * 80)
    
    store = ZZWorldStore()
    analysis = store.get_product_sales_analysis()
    store.close()
    
    if "error" in analysis[0]:
        print(f"❌ 商品销售分析失败: {analysis[0]['error']}")
        return False
    
    # 模拟报价
    sample_product = analysis[0] if analysis else None
    
    if sample_product:
        cost_price = 80  # 假设成本价
        quote_price = sample_product.get('total_amount', 1000) / 10  # 假设平均单价
        gross_profit = quote_price - cost_price
        commission_rate = 0.1  # 10% 佣金
        commission = quote_price * commission_rate
        
        print(f"\n💡 模拟报价案例:")
        print(f"   商品: {sample_product.get('product_name', '未知')}")
        print(f"   成本价: {cost_price} 元")
        print(f"   报价: {quote_price:.2f} 元")
        print(f"   毛利: {gross_profit:.2f} 元")
        print(f"   毛利率: {(gross_profit / quote_price * 100):.1f}%")
        print(f"   佣金 (10%): {commission:.2f} 元")
        print(f"   净利润: {gross_profit - commission:.2f} 元")
    
    return True


def test_9_customer_wake_up_tasks():
    """
    测试 9: 客户唤醒任务生成
    待办创建
    """
    print("\n" + "=" * 80)
    print("测试 9: 客户唤醒任务生成")
    print("=" * 80)
    
    store = ZZWorldStore()
    overdue = store.get_customers_overdue(days=55)
    store.close()
    
    if "error" in overdue[0]:
        print(f"❌ 超期客户查询失败: {overdue[0]['error']}")
        return False
    
    print(f"\n📝 客户唤醒任务列表 (前10位):")
    
    for i, customer in enumerate(overdue[:10]):
        name = customer.get('name', '未知')
        days = customer.get('days_overdue', 'N/A')
        customer_id = customer.get('id', 'N/A')
        
        # 生成唤醒策略
        if days > 90:
            strategy = "高优先级 - 立即联系"
            priority = "高"
        elif days > 70:
            strategy = "中优先级 - 本周内联系"
            priority = "中"
        else:
            strategy = "低优先级 - 下周联系"
            priority = "低"
        
        print(f"\n   任务 {i+1}: {name}")
        print(f"      客户ID: {customer_id}")
        print(f"      超期天数: {days} 天")
        print(f"      优先级: {priority}")
        print(f"      唤醒策略: {strategy}")
    
    return True


def test_10_real_data_integration():
    """
    测试 10: 真实经营数据接入
    数据管道
    """
    print("\n" + "=" * 80)
    print("测试 10: 真实经营数据接入")
    print("=" * 80)
    
    store = ZZWorldStore()
    
    # 检查数据库路径
    db_path = store.DEFAULT_DB_PATH
    print(f"\n📊 数据库路径: {db_path}")
    
    if not os.path.exists(db_path):
        print(f"❌ 数据库文件不存在")
        return False
    
    print(f"✅ 数据库文件存在")
    
    # 检查数据完整性
    basic_info = store.get_basic_info()
    store.close()
    
    if "error" in basic_info:
        print(f"❌ 数据库连接失败: {basic_info['error']}")
        return False
    
    print(f"\n✅ 数据库连接成功")
    print(f"   客户数量: {basic_info.get('customer_count', 0)}")
    print(f"   商品数量: {basic_info.get('product_count', 0)}")
    print(f"   销售订单: {basic_info.get('so_count', 0)}")
    print(f"   销售明细: {basic_info.get('so_line_count', 0)}")
    
    return True


def main():
    """
    主函数：执行所有健康检查
    """
    print("=" * 80)
    print("ZZWorld 基线代码 - 数据健康检查")
    print("执行日期: 2026-12-19")
    print("=" * 80)
    
    # 记录测试结果
    results = []
    
    # 执行 10 项测试
    tests = [
        ("测试 1: ERP 真实数据健康检查", test_1_database_health_check),
        ("测试 2: 最近30天/90天/365天销售分析", test_2_sales_analysis_recent_30_90_365),
        ("测试 3: 客户采购频率变化 (RFM)", test_3_customer_purchase_frequency),
        ("测试 4: 客户流失风险分析", test_4_customer_churn_risk),
        ("测试 5: 超过55天未成交客户筛选", test_5_filter_customers_overdue_55),
        ("测试 6: 客户价值排名", test_6_customer_value_ranking),
        ("测试 7: 商品销售变化分析", test_7_product_sales_analysis),
        ("测试 8: 报价、毛利、佣金模拟", test_8_quote_gross_profit_commission_simulation),
        ("测试 9: 客户唤醒任务生成", test_9_customer_wake_up_tasks),
        ("测试 10: 真实经营数据接入", test_10_real_data_integration),
    ]
    
    for test_name, test_func in tests:
        try:
            success, score = test_func()
            if success:
                results.append((test_name, "✅ 通过", score if score is not None else 0))
            else:
                results.append((test_name, "❌ 失败", 0))
        except Exception as e:
            print(f"\n❌ {test_name} 执行异常: {e}")
            results.append((test_name, f"❌ 异常: {e}", 0))
    
    # 汇总结果
    print("\n" + "=" * 80)
    print("📊 健康检查汇总")
    print("=" * 80)
    
    passed_count = sum(1 for _, status, _ in results if "✅" in status)
    total_count = len(results)
    
    print(f"\n✅ 通过: {passed_count}/{total_count}")
    print(f"❌ 失败: {total_count - passed_count}/{total_count}")
    
    print("\n详细结果:")
    for test_name, status, score in results:
        if score > 0:
            print(f"   {status} {test_name} (得分: {score})")
        else:
            print(f"   {status} {test_name}")
    
    # 评估总体健康度
    if passed_count == total_count:
        print("\n🎉 所有健康检查通过！")
    elif passed_count >= total_count * 0.8:
        print(f"\n⚠️ 健康度: {passed_count}/{total_count} (需关注失败项)")
    else:
        print(f"\n🔴 健康度: {passed_count}/{total_count} (需修复失败项)")
    
    print("\n" + "=" * 80)
    
    return passed_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
