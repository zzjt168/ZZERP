#!/usr/bin/env python3
"""
Polars 性能测试脚本
对比 Polars 与 Pandas 在客户筛选和数据分析中的性能表现
"""

import os
import sys
import time
import numpy as np
import pandas as pd

# 检查 Polars 是否安装
try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False
    print("警告：Polars 未安装，请运行 'pip install polars'")

# 数据生成函数
def generate_test_data(n_rows=1000000):
    """生成测试数据"""
    print(f"\n生成 {n_rows} 行测试数据...")
    np.random.seed(42)
    
    data = {
        'customer_id': np.random.randint(1, 1000, n_rows),
        'customer_name': [f'客户_{i}' for i in np.random.randint(1, 1000, n_rows)],
        'amount': np.random.uniform(100, 10000, n_rows),
        'date': pd.date_range('2024-01-01', periods=n_rows, freq='h').to_series().sample(n_rows, replace=True).values,
        'status': np.random.choice(['成交', '未成交', '意向', '无效'], n_rows, p=[0.3, 0.4, 0.2, 0.1]),
        'category': np.random.choice(['A类', 'B类', 'C类', 'D类'], n_rows),
    }
    
    df_pandas = pd.DataFrame(data)
    
    if POLARS_AVAILABLE:
        df_polars = pl.DataFrame(df_pandas)
        return df_pandas, df_polars
    else:
        return df_pandas, None


def test_customer_filtering_pandas(df, threshold_days=55):
    """Pandas 方式：筛选 55 天未成交客户"""
    print(f"\n[Pandas] 筛选 {threshold_days} 天未成交客户...")
    
    start = time.time()
    
    # 模拟 55 天未成交客户筛选
    today = pd.Timestamp.now()
    df['days_since_last'] = np.random.randint(1, 120, len(df))
    
    # 筛选条件
    condition = (
        (df['days_since_last'] > threshold_days) & 
        (df['status'] != '成交')
    )
    
    result = df[condition].groupby('customer_id').agg({
        'amount': ['sum', 'count', 'mean'],
        'days_since_last': 'max'
    }).reset_index()
    
    elapsed = time.time() - start
    print(f"[Pandas] 完成，耗时: {elapsed:.4f} 秒")
    
    return result, elapsed


def test_customer_filtering_polars(df, threshold_days=55):
    """Polars 方式：筛选 55 天未成交客户"""
    if not POLARS_AVAILABLE:
        print("[Polars] Polars 未安装，跳过测试")
        return None, None
    
    print(f"\n[Polars] 筛选 {threshold_days} 天未成交客户...")
    
    start = time.time()
    
    # 模拟 55 天未成交客户筛选（Polars 0.136.1 API）
    from datetime import datetime, timedelta
    today = datetime.now()
    days_since = np.random.randint(1, 120, len(df))
    df = df.with_columns([
        pl.Series(days_since).alias('days_since_last')
    ])
    
    # 筛选条件
    result = (
        df
        .filter(
            (pl.col('days_since_last') > threshold_days) & 
            (pl.col('status') != '成交')
        )
        .groupby('customer_id')
        .agg([
            pl.col('amount').sum().alias('total_amount'),
            pl.col('amount').count().alias('order_count'),
            pl.col('amount').mean().alias('avg_amount'),
            pl.col('days_since_last').max().alias('max_days_since')
        ])
        .sort('total_amount', descending=True)
    )
    
    # 收集结果
    try:
        result = result.collect()
    except:
        pass  # Polars 0.13+ 可能不需要 collect()
    
    elapsed = time.time() - start
    print(f"[Polars] 完成，耗时: {elapsed:.4f} 秒")
    
    return result, elapsed


def test_aggregation_pandas(df, group_col='category'):
    """Pandas 方式：聚合分析"""
    print(f"\n[Pandas] 按 {group_col} 聚合分析...")
    
    start = time.time()
    
    result = df.groupby(group_col).agg({
        'amount': ['sum', 'mean', 'std', 'min', 'max'],
        'customer_id': 'nunique'
    }).reset_index()
    
    elapsed = time.time() - start
    print(f"[Pandas] 完成，耗时: {elapsed:.4f} 秒")
    
    return result, elapsed


def test_aggregation_polars(df, group_col='category'):
    """Polars 方式：聚合分析"""
    if not POLARS_AVAILABLE:
        print("[Polars] Polars 未安装，跳过测试")
        return None, None
    
    print(f"\n[Polars] 按 {group_col} 聚合分析...")
    
    start = time.time()
    
    result = (
        df
        .groupby(group_col)
        .agg([
            pl.col('amount').sum().alias('total_amount'),
            pl.col('amount').mean().alias('avg_amount'),
            pl.col('amount').std().alias('std_amount'),
            pl.col('amount').min().alias('min_amount'),
            pl.col('amount').max().alias('max_amount'),
            pl.col('customer_id').n_unique().alias('unique_customers')
        ])
        .sort('total_amount', descending=True)
    )
    
    result = result.collect() if hasattr(result, 'collect') else result
    
    elapsed = time.time() - start
    print(f"[Polars] 完成，耗时: {elapsed:.4f} 秒")
    
    return result, elapsed


def run_full_test():
    """运行完整测试"""
    print("=" * 80)
    print("Polars 性能测试 - ZZERP 客户筛选与数据分析")
    print("=" * 80)
    
    # 生成测试数据
    df_pandas, df_polars = generate_test_data(n_rows=500000)
    
    # 测试 1：客户筛选
    print("\n" + "=" * 80)
    print("测试 1：55 天未成交客户筛选")
    print("=" * 80)
    
    _, pandas_time1 = test_customer_filtering_pandas(df_pandas)
    _, polars_time1 = test_customer_filtering_polars(df_polars)
    
    # 测试 2：聚合分析
    print("\n" + "=" * 80)
    print("测试 2：按分类聚合分析")
    print("=" * 80)
    
    _, pandas_time2 = test_aggregation_pandas(df_pandas)
    _, polars_time2 = test_aggregation_polars(df_polars)
    
    # 汇总结果
    print("\n" + "=" * 80)
    print("测试汇总")
    print("=" * 80)
    
    if POLARS_AVAILABLE:
        print(f"\n{'测试项目':<40} {'Pandas (秒)':<20} {'Polars (秒)':<20} {'提升':<10}")
        print("-" * 80)
        
        speedup1 = pandas_time1 / polars_time1 if polars_time1 else 0
        speedup2 = pandas_time2 / polars_time2 if polars_time2 else 0
        
        print(f"{'客户筛选 (55天)':<40} {pandas_time1:<20.4f} {polars_time1:<20.4f} {speedup1:.2f}x")
        print(f"{'聚合分析':<40} {pandas_time2:<20.4f} {polars_time2:<20.4f} {speedup2:.2f}x")
        
        total_pandas = pandas_time1 + pandas_time2
        total_polars = polars_time1 + polars_time2
        overall_speedup = total_pandas / total_polars if total_polars else 0
        
        print("-" * 80)
        print(f"{'总计':<40} {total_pandas:<20.4f} {total_polars:<20.4f} {overall_speedup:.2f}x")
        
        # 性能目标
        print("\n性能目标：")
        print("- 耗时下降 30%")
        print("- 峰值内存下降 20%")
        
        if overall_speedup >= 1.3:
            print(f"\n✓ 性能目标达成！总耗时提升 {overall_speedup:.2f}x")
        else:
            print(f"\n✗ 性能目标未达成。总耗时提升 {overall_speedup:.2f}x (需 >= 1.3x)")
    else:
        print("\nPolars 未安装，无法完成性能测试")
        print("请运行: pip install polars")
    
    return POLARS_AVAILABLE


if __name__ == "__main__":
    success = run_full_test()
    sys.exit(0 if success else 1)
