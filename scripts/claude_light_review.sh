#!/bin/bash
# Claude Code 轻量级代码审查脚本

set -e

echo "========================================"
echo "Claude Code 轻量级代码审查"
echo "========================================"

# 检查 Claude Code 是否安装
if ! command -v claude &> /dev/null; then
    echo "错误：Claude Code 未安装"
    exit 1
fi

echo "Claude Code 版本: $(claude --version)"
echo ""

# 审查策略：分文件审查，而不是整个目录
echo "审查策略：逐个文件审查，避免上下文溢出"
echo "----------------------------------------"

# 列出 zzgate 目录中的主要 Python 文件
echo "发现的主要文件："
ls -la /Users/kk/AI_Workspace/zezong-zhiguan/zzgate/src/*.py 2>/dev/null || echo "无 Python 文件"

# 审查关键文件 1: README.md
echo ""
echo "任务 1: 审查 zzgate/README.md"
echo "----------------------------------------"
claude --print --allowed-tools "Read" \
    --append-system-prompt "你是一个专业的 Python 后端开发专家。请审查 README 文档，关注：1. 文档完整性 2. API 文档清晰度 3. 部署说明。请输出简明审查意见。" \
    "审查 /Users/kk/AI_Workspace/zezong-zhiguan/zzgate/README.md 文档"

echo ""
echo "任务 1 完成"
echo ""

# 审查关键文件 2: requirements.txt
echo "任务 2: 审查 zzgate/requirements.txt"
echo "----------------------------------------"
claude --print --allowed-tools "Read" \
    --append-system-prompt "你是一个专业的 Python 依赖管理专家。请审查依赖清单，关注：1. 依赖版本锁定 2. 安全性 3. 必要性。请输出简明审查意见。" \
    "审查 /Users/kk/AI_Workspace/zezong-zhiguan/zzgate/requirements.txt 依赖清单"

echo ""
echo "任务 2 完成"
echo ""

# 审查关键文件 3: config 目录
echo "任务 3: 审查 zzgate/config 目录配置文件"
echo "----------------------------------------"
claude --print --allowed-tools "Read" \
    --append-system-prompt "你是一个专业的配置管理专家。请审查配置文件，关注：1. 安全性（密钥管理）2. 环境隔离 3. 默认值设置。请输出简明审查意见。" \
    "审查 /Users/kk/AI_Workspace/zezong-zhiguan/zzgate/config 目录中的配置文件"

echo ""
echo "任务 3 完成"
echo ""

echo "所有轻量级审查任务完成！"
