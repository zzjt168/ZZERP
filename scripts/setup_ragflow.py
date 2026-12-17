#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAGFlow 企业知识中心设置脚本
用于创建和管理 ZZERP 的 RAGFlow 知识库
"""

import os
import sys
import json
from pathlib import Path

# 添加 SDK 路径
sys.path.insert(0, "/Users/kk/.local/share/uv/python/cpython-3.12.16-macos-aarch64-none/lib/python3.12/site-packages")

from ragflow_sdk import RAGFlow, DataSet


def get_api_config():
    """获取 RAGFlow API 配置"""
    # 优先从环境变量读取
    api_key = os.environ.get("RAGFLOW_API_KEY", "")
    base_url = os.environ.get("RAGFLOW_BASE_URL", "http://localhost:80")
    
    if not api_key:
        print("警告: RAGFLOW_API_KEY 未设置")
        print("请设置 RAGFLOW_API_KEY 环境变量")
        print("或修改脚本中的默认配置")
    
    return api_key, base_url


def create_knowledge_base(api_key, base_url, name="zzerp-knowledge", description="ZZERP 企业知识中心"):
    """创建知识库"""
    print(f"正在连接 RAGFlow 服务器: {base_url}")
    
    try:
        client = RAGFlow(api_key, base_url)
        print("✓ 连接成功")
        
        # 检查是否已存在同名知识库
        datasets = client.list_datasets(name=name)
        if datasets:
            print(f"✓ 知识库 '{name}' 已存在")
            return datasets[0]
        
        # 创建新知识库
        dataset = client.create_dataset(
            name=name,
            description=description,
            language="Chinese",
            permission="me",
            chunk_method="naive"
        )
        print(f"✓ 创建知识库: {name}")
        print(f"  ID: {dataset.id}")
        print(f"  描述: {description}")
        return dataset
        
    except Exception as e:
        print(f"✗ 错误: {e}")
        return None


def upload_documents(dataset, doc_dir):
    """上传文档到知识库"""
    print(f"\n正在上传文档到知识库...")
    
    if not os.path.exists(doc_dir):
        print(f"✗ 文档目录不存在: {doc_dir}")
        return False
    
    doc_path = Path(doc_dir)
    md_files = list(doc_path.glob("*.md"))
    
    if not md_files:
        print(f"✗ 未找到 Markdown 文件")
        return False
    
    print(f"找到 {len(md_files)} 个 Markdown 文件")
    
    uploaded = 0
    failed = 0
    
    for md_file in md_files[:10]:  # 限制上传前10个文件
        try:
            print(f"  上传: {md_file.name}...")
            with open(md_file, 'rb') as f:
                # 使用 document API 上传
                result = dataset.upload_document(f)
                if result:
                    uploaded += 1
                    print(f"    ✓ 成功")
                else:
                    failed += 1
                    print(f"    ✗ 失败")
        except Exception as e:
            print(f"    ✗ 错误: {e}")
            failed += 1
    
    print(f"\n上传完成:")
    print(f"  成功: {uploaded}")
    print(f"  失败: {failed}")
    return True


def main():
    """主函数"""
    print("=" * 60)
    print("RAGFlow 企业知识中心设置")
    print("=" * 60)
    
    # 获取配置
    api_key, base_url = get_api_config()
    
    if not api_key:
        print("\n配置说明:")
        print("1. RAGFlow 服务器地址: http://localhost:80")
        print("2. 请先启动 RAGFlow 服务器:")
        print("   docker run -d -p 80:80 infiniflow/ragflow")
        print("\n或设置环境变量:")
        print("export RAGFLOW_API_KEY=your_api_key")
        print("export RAGFLOW_BASE_URL=http://your-host:port")
        return
    
    # 创建知识库
    dataset = create_knowledge_base(api_key, base_url)
    
    if dataset:
        print(f"\n✓ 知识库创建成功!")
        print(f"  名称: {dataset.name}")
        print(f"  ID: {dataset.id}")
        
        # 上传文档
        doc_dir = "/Users/kk/AI_Workspace/zezong-zhiguan/docs"
        if os.path.exists(doc_dir):
            upload_documents(dataset, doc_dir)
        
        print(f"\n✓ 设置完成!")
        print(f"\n您可以使用以下代码访问知识库:")
        print(f"""
from ragflow_sdk import RAGFlow

client = RAGFlow("{api_key}", "{base_url}")
dataset = client.get_dataset("{dataset.name}")
# 使用 dataset 进行检索等操作
""")
    else:
        print("\n✗ 设置失败，请检查配置")


if __name__ == "__main__":
    main()
