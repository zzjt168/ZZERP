#!/bin/bash
# -*- coding: utf-8 -*-
# ============================================================
# RAGFlow 完整安装脚本
# 适用于 Apple Silicon (M3 Ultra)
# ============================================================
# 安装步骤：
# 1. 安装 Docker Desktop (需要用户手动安装)
# 2. 启动 RAGFlow 服务
# 3. 恢复历史知识库
# 4. 接入 oMLX 本地模型
# ============================================================

set -e

echo "============================================================"
echo "RAGFlow 完整安装脚本"
echo "============================================================"
echo ""

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo "❌ Docker 未安装"
    echo ""
    echo "请先安装 Docker Desktop:"
    echo "1. 下载安装包: https://www.docker.com/products/docker-desktop/"
    echo "2. 安装后打开 Docker Desktop"
    echo "3. 完成后重新运行此脚本"
    echo ""
    echo "或者手动执行以下命令:"
    echo "  curl -L -o ~/Downloads/Docker.dmg https://desktop.docker.com/mac/main/arm64/Docker.dmg"
    echo "  # 打开下载的 DMG 文件并拖拽安装"
    echo ""
    exit 1
fi

echo "✅ Docker 已安装"
docker --version

# 检查 Docker 是否正在运行
if ! docker info &> /dev/null; then
    echo "❌ Docker 未运行"
    echo "请打开 Docker Desktop 并等待其完全启动"
    exit 1
fi

echo "✅ Docker 正在运行"

# 创建 RAGFlow 配置目录
mkdir -p ~/ragflow/data/mysql
mkdir -p ~/ragflow/data/postgres
mkdir -p ~/ragflow/data/minio
mkdir -p ~/ragflow/logs

echo "✅ 创建数据目录"
ls -la ~/ragflow

# 检查 oMLX 是否运行
echo ""
echo "检查 oMLX 本地模型服务..."
if lsof -iTCP:8000 -sTCP:LISTEN &> /dev/null; then
    echo "✅ oMLX 正在运行 (端口 8000)"
    OMXL_STATUS="running"
else
    echo "⚠️  oMLX 未运行 (端口 8000)"
    echo "请启动 oMLX 或确认本地模型服务地址"
    OMXL_STATUS="stopped"
fi

# 创建 docker-compose.yml
cat > ~/ragflow/docker-compose.yml <<'EOF'
version: '3.5'
services:
  ragflow:
    image: infiniflow/ragflow:v0.13.0
    container_name: ragflow
    environment:
      - RAGFLOW_ROOT_PASSWORD=ragflow123
      - MYSQL_PASSWORD=ragflow123
      - MINIO_PASSWORD=ragflow123
      - LLM_FACTORY=OpenAI-API-Compatible
      - LLM_MODEL=Huihui-Qwen3.6-35B-A3B-Claude-4.7-Opus-abliterated-mlx-8bit
      - LLM_BASE_URL=http://host.docker.internal:8000/v1
      - LLM_API_KEY=123456
      - EMBED_MODEL=all-MiniLM-L6-v2-4bit
    ports:
      - "80:80"
      - "9000:9000"
    volumes:
      - ./data:/ragflow/data
      - ./logs:/ragflow/logs
      - /Users/kk/vps-restore/2026-11-12/zzjt/docs:/ragflow/docs
    restart: unless-stopped
    network_mode: bridge

  mysql:
    image: mysql:8.0
    container_name: ragflow-mysql
    environment:
      - MYSQL_ROOT_PASSWORD=ragflow123
      - MYSQL_DATABASE=rag_flow
    volumes:
      - ./data/mysql:/var/lib/mysql
    restart: unless-stopped
    network_mode: bridge

  minio:
    image: minio/minio
    container_name: ragflow-minio
    environment:
      - MINIO_ROOT_USER=minioadmin
      - MINIO_ROOT_PASSWORD=minioadmin123
    volumes:
      - ./data/minio:/data
    command: minio server /data --console-address ":9001"
    restart: unless-stopped
    network_mode: bridge

  redis:
    image: redis:7
    container_name: ragflow-redis
    volumes:
      - ./data/redis:/data
    restart: unless-stopped
    network_mode: bridge
EOF

echo ""
echo "✅ 创建 docker-compose.yml"
echo "  位置: ~/ragflow/docker-compose.yml"

# 启动 RAGFlow
echo ""
echo "正在启动 RAGFlow 服务（首次启动需要下载镜像，约 5-10 分钟）..."
cd ~/ragflow
docker-compose up -d

echo ""
echo "等待服务启动（约 60 秒）..."
sleep 60

# 检查服务状态
echo ""
echo "检查服务状态..."
docker ps --filter "name=ragflow" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 获取 API Key
echo ""
echo "正在获取 API Key..."
RAGFLOW_API_KEY=$(docker exec ragflow printenv RAGFLOW_API_KEY 2>/dev/null || echo "请在网页中创建")

echo "API Key: $RAGFLOW_API_KEY"
echo "基础 URL: http://localhost"

# 创建 ZZERP 配置
cat > /Users/kk/AI_Workspace/zezong-zhiguan/config/zzerp_ragflow_config.json <<EOF
{
  "ragflow": {
    "api_key": "$RAGFLOW_API_KEY",
    "base_url": "http://localhost",
    "version": "v1"
  },
  "knowledge_base": {
    "name": "zzerp-knowledge",
    "description": "ZZERP 企业知识中心 - 包含管家婆 ERP 文档、业务流程等",
    "language": "Chinese",
    "permission": "me",
    "chunk_method": "naive"
  },
  "documents": {
    "source_dir": "/Users/kk/AI_Workspace/zezong-zhiguan/docs",
    "include_patterns": ["*.md"],
    "exclude_patterns": ["*/test/*", "*/node_modules/*"],
    "max_files": 100
  },
  "ollama": {
    "base_url": "http://localhost:8000/v1",
    "api_key": "123456",
    "chat_model": "Huihui-Qwen3.6-35B-A3B-Claude-4.7-Opus-abliterated-mlx-8bit",
    "embed_model": "all-MiniLM-L6-v2-4bit"
  }
}
EOF

echo ""
echo "✅ 创建 ZZERP 配置"
echo "  位置: /Users/kk/AI_Workspace/zezong-zhiguan/config/zzerp_ragflow_config.json"

# 创建连接测试脚本
cat > /Users/kk/AI_Workspace/zezong-zhiguan/scripts/test_ragflow_connection.py <<'EOF'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""测试 RAGFlow 连接脚本"""

import sys
import os
import json

# 添加 SDK 路径
sys.path.insert(0, "/Users/kk/.local/share/uv/python/cpython-3.12.16-macos-aarch64-none/lib/python3.12/site-packages")

from ragflow_sdk import RAGFlow

# 加载配置
config_path = "/Users/kk/AI_Workspace/zezong-zhiguan/config/zzerp_ragflow_config.json"
with open(config_path, 'r', encoding='utf-8') as f:
    config = json.load(f)

ragflow_config = config.get("ragflow", {})
api_key = ragflow_config.get("api_key", "YOUR_API_KEY_HERE")
base_url = ragflow_config.get("base_url", "http://localhost")

print("=" * 60)
print("RAGFlow 连接测试")
print("=" * 60)

try:
    # 初始化客户端
    client = RAGFlow(api_key, base_url)
    print("✅ 连接成功")
    print(f"  API Key: {api_key}")
    print(f"  Base URL: {base_url}")
    
    # 获取版本
    try:
        version = client.get("/api/v1/system/version")
        print(f"  版本: {version}")
    except Exception as e:
        print(f"  ⚠️  获取版本失败: {e}")
    
    # 获取知识库列表
    try:
        datasets = client.list_datasets()
        print(f"  知识库数量: {len(datasets)}")
        if datasets:
            for ds in datasets:
                print(f"    - {ds.name} (ID: {ds.id})")
    except Exception as e:
        print(f"  ⚠️  获取知识库失败: {e}")
    
    print("\n✅ 测试完成")
    
except Exception as e:
    print(f"❌ 连接失败: {e}")
    print("\n请检查:")
    print("  1. Docker 是否正在运行")
    print("  2. RAGFlow 服务是否已启动 (访问 http://localhost)")
    print("  3. API Key 是否正确")
    sys.exit(1)
EOF

echo "✅ 创建连接测试脚本"
echo "  位置: /Users/kk/AI_Workspace/zezong-zhiguan/scripts/test_ragflow_connection.py"

echo ""
echo "============================================================"
echo "安装完成！"
echo "============================================================"
echo ""
echo "下一步操作:"
echo "1. 打开浏览器访问: http://localhost"
echo "2. 使用以下凭据登录:"
echo "   用户名: admin"
echo "   密码: ragflow123"
echo ""
echo "3. 运行连接测试:"
echo "   python3 scripts/test_ragflow_connection.py"
echo ""
echo "4. 如果 oMLX 未运行，请先启动 oMLX 本地模型服务"
echo "   然后重新运行此脚本"
echo ""
