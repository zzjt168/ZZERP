#!/bin/bash
# Claude Code 任务部署脚本

set -e

echo "========================================"
echo "Claude Code 任务部署"
echo "========================================"

# 检查 Claude Code 是否安装
if ! command -v claude &> /dev/null; then
    echo "错误：Claude Code 未安装"
    exit 1
fi

echo "Claude Code 版本: $(claude --version)"
echo ""

# 任务 1: Polars 性能测试
echo "任务 1: 运行 Polars 性能测试"
echo "----------------------------------------"

cd /Users/kk/AI_Workspace/zezong-zhiguan
source .venv/bin/activate

echo "运行 Polars 性能测试脚本..."
python scripts/polars_simple_test.py

echo ""
echo "任务 1 完成"
echo ""

# 任务 2: 代码审查 - 检查 zzgate 代码
echo "任务 2: 代码审查 - zzgate 目录"
echo "----------------------------------------"

echo "审查 zzgate 目录中的代码..."
claude --print --allowed-tools "Read,Edit,Bash" \
    --append-system-prompt "你是一个专业的代码审查专家。请审查 zzgate 目录中的 Python 代码，关注：
1. 代码质量和风格
2. 安全性问题
3. 性能优化建议
4. 错误处理
5. 类型注解完整性

请输出详细的审查报告。" \
    "审查 /Users/kk/AI_Workspace/zezong-zhiguan/zzgate 目录中的 Python 代码"

echo ""
echo "任务 2 完成"
echo ""

# 任务 3: 代码审查 - zezong 目录
echo "任务 3: 代码审查 - zezong 目录"
echo "----------------------------------------"

claude --print --allowed-tools "Read,Edit,Bash" \
    --append-system-prompt "你是一个专业的 Python 代码审查专家。请审查 zezong 目录中的 Python 代码，关注：
1. ERP 业务逻辑正确性
2. 数据库操作安全性
3. API 设计规范
4. 错误处理和日志
5. 性能优化建议

请输出详细的审查报告。" \
    "审查 /Users/kk/AI_Workspace/zezong-zhiguan/zezong 目录中的 Python 代码"

echo ""
echo "所有任务完成！"
