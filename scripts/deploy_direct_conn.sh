#!/bin/bash
# ZZ Direct 部署脚本
# 用途：快速部署商家直连系统到生产环境

set -e

echo "=========================================="
echo "ZZ Direct 商家直连系统部署"
echo "=========================================="

# 1. 数据库迁移
echo "[1/4] 数据库迁移..."
psql -U postgres -d zzerp -f zzgate/db/sql/zz_direct_init.sql

# 2. 代码更新
echo "[2/4] 代码更新..."
cd zzgate
git pull origin main

# 3. 安装依赖
echo "[3/4] 安装依赖..."
pip install -r requirements.txt

# 4. 重启服务
echo "[4/4] 重启服务..."
sudo systemctl restart zzgate

echo "=========================================="
echo "部署完成！"
echo "=========================================="
echo ""
echo "API 文档:"
echo "  - 本地: http://localhost:8765/docs"
echo "  - 生产: https://direct.zzjt.net/docs"
echo ""
echo "健康检查:"
echo "  curl https://direct.zzjt.net/api/direct/v1/health"
echo ""
