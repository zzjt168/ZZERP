#!/bin/bash
# -*- coding: utf-8 -*-
# ============================================================
# RAGFlow 企业知识中心启动脚本
# ============================================================
# 用于启动 RAGFlow 服务器并初始化企业知识库
# ============================================================

set -e

echo "============================================================"
echo "RAGFlow 企业知识中心启动"
echo "============================================================"

# 检查 Docker 是否安装
if ! command -v docker &> /dev/null; then
    echo "⚠️  Docker 未安装"
    echo "请安装 Docker Desktop: https://www.docker.com/products/docker-desktop/"
    echo ""
    echo "或者手动启动 RAGFlow 服务器:"
    echo "docker run -d -p 80:80 infiniflow/ragflow"
    echo ""
    echo "然后运行设置脚本:"
    echo "python3 scripts/setup_ragflow.py"
    exit 1
fi

# 检查 RAGFlow 容器是否运行
CONTAINER_NAME="ragflow"
if docker ps | grep -q "$CONTAINER_NAME"; then
    echo "✓ RAGFlow 容器正在运行"
    CONTAINER_IP=$(docker inspect -f '{{range.NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$CONTAINER_NAME")
    echo "  容器 IP: $CONTAINER_IP"
else
    echo "正在启动 RAGFlow 服务器..."
    echo "这可能需要几分钟时间下载镜像..."
    
    # 启动 RAGFlow
    docker run -d \
        --name "$CONTAINER_NAME" \
        -p 80:80 \
        -p 9000:9000 \
        -v ragflow_data:/var/lib/mysql \
        --restart=unless-stopped \
        infiniflow/ragflow
    
    echo "等待 RAGFlow 服务器启动（约 60 秒）..."
    sleep 60
    
    # 检查是否启动成功
    if docker ps | grep -q "$CONTAINER_NAME"; then
        echo "✓ RAGFlow 服务器启动成功"
    else
        echo "✗ RAGFlow 服务器启动失败"
        docker logs "$CONTAINER_NAME" 2>&1 | tail -50
        exit 1
    fi
fi

# 获取服务器地址
SERVER_URL="http://localhost:80"
echo ""
echo "RAGFlow 服务器地址: $SERVER_URL"
echo ""
echo "下一步:"
echo "1. 访问 RAGFlow UI: http://localhost"
echo "2. 获取 API Key（在 UI 中创建）"
echo "3. 更新配置文件: config/zzerp_ragflow_config.json"
echo "4. 运行设置脚本: python3 scripts/setup_ragflow.py"
echo ""
echo "或者直接运行设置脚本（需要先获取 API Key）:"
echo "export RAGFLOW_API_KEY=your_api_key"
echo "python3 scripts/setup_ragflow.py"
