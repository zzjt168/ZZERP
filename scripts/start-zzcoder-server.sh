#!/bin/bash
# ZZCoder Server 启动脚本
# =================================
# 用法: bash scripts/start-zzcoder-server.sh

set -e

echo "========================================="
echo "ZZCoder 编程中心服务器启动脚本"
echo "========================================="

# 读取配置
cd "$(dirname "$0")/.."

# 检查 Node.js 版本
if ! command -v node &> /dev/null; then
  echo "❌ 错误: 未找到 Node.js，请先安装 Node.js 18+"
  exit 1
fi

NODE_VERSION=$(node -v | sed 's/v//')
echo "✅ Node.js 版本: $NODE_VERSION"

# 检查依赖
if [ ! -d "web/node_modules" ]; then
  echo "⚠️  警告: web/node_modules 不存在，正在安装依赖..."
  cd web
  npm install
  cd ..
fi

# 设置环境变量
export ZZCODER_PORT=${ZZCODER_PORT:-8765}
export NODE_ENV=${NODE_ENV:-development}

echo "========================================="
echo "服务器配置:"
echo "  端口: $ZZCODER_PORT"
echo "  环境: $NODE_ENV"
echo "========================================="

# 启动服务器
echo "🚀 启动 ZZCoder 服务器..."
echo ""

cd web
node src/server/index.js
