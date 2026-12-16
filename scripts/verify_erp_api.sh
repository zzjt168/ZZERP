#!/bin/bash
# ============================================================
# ERP API 数据源验证脚本
# ============================================================
# 功能：验证 AI 智管是否正确使用真实 ERP API
# 用法：bash scripts/verify_erp_api.sh
# ============================================================

set -e

echo "=============================================="
echo "ERP API 数据源验证脚本"
echo "=============================================="
echo ""

# 检查 API 路由文件
echo "[1/5] 检查 AI 智管 API 路由..."
API_FILE="web/src/server/routes/aiSmart.js"

if [ -f "$API_FILE" ]; then
    echo "✓ API 文件存在: $API_FILE"
    
    # 检查是否使用真实 ERP API
    if grep -q "callErpApi" "$API_FILE"; then
        echo "✓ 使用真实 ERP API (callErpApi)"
    else
        echo "✗ 警告: 未发现 callErpApi 调用"
    fi
    
    # 检查是否禁止模拟数据
    if grep -q "禁止硬编码模拟数据" "$API_FILE"; then
        echo "✓ 明确禁止硬编码模拟数据"
    else
        echo "✗ 警告: 未发现禁止硬编码的注释"
    fi
else
    echo "✗ API 文件不存在"
    exit 1
fi

echo ""

# 检查 API 客户端
echo "[2/5] 检查 AI 智管 API 客户端..."
API_CLIENT="web/src/api/aiSmart.js"

if [ -f "$API_CLIENT" ]; then
    echo "✓ API 客户端存在: $API_CLIENT"
    
    # 检查单客户激活接口
    if grep -q "api/ai/activate" "$API_CLIENT"; then
        echo "✓ 单客户激活使用正确接口"
    else
        echo "✗ 错误: 单客户激活接口不正确"
    fi
else
    echo "✗ API 客户端不存在"
    exit 1
fi

echo ""

# 检查 Vue 组件
echo "[3/5] 检查 Vue 组件数据加载..."
VUE_FILE="web/src/views/AiCustomerHome.vue"

if [ -f "$VUE_FILE" ]; then
    echo "✓ Vue 组件存在: $VUE_FILE"
    
    # 检查是否使用 API 而非硬编码数据
    if grep -q "fetchMetrics" "$VUE_FILE"; then
        echo "✓ 使用 fetchMetrics 获取经营数据"
    else
        echo "✗ 警告: 未发现 fetchMetrics 调用"
    fi
    
    if grep -q "fetchDormantCustomers" "$VUE_FILE"; then
        echo "✓ 使用 fetchDormantCustomers 获取沉睡客户"
    else
        echo "✗ 警告: 未发现 fetchDormantCustomers 调用"
    fi
else
    echo "✗ Vue 组件不存在"
    exit 1
fi

echo ""

# 检查路由配置
echo "[4/5] 检查路由配置..."
ROUTER_FILE="web/src/router/index.js"

if [ -f "$ROUTER_FILE" ]; then
    echo "✓ 路由配置存在: $ROUTER_FILE"
    
    # 检查 AI智管 路由位置
    if grep -q "aiSmartRoute.*mobileRoutes" "$ROUTER_FILE"; then
        echo "✓ AI智管 路由在 mobileRoutes 之前"
    else
        echo "✗ 警告: AI智管 路由位置可能不正确"
    fi
else
    echo "✗ 路由配置不存在"
    exit 1
fi

echo ""

# 检查菜单配置
echo "[5/5] 检查菜单配置..."
MENU_FILE="web/src/config/menu.js"

if [ -f "$MENU_FILE" ]; then
    echo "✓ 菜单配置存在: $MENU_FILE"
    
    # 检查 AI智管 菜单项
    if grep -q "ai_smart" "$MENU_FILE"; then
        echo "✓ AI智管 菜单项存在"
    else
        echo "✗ 错误: AI智管 菜单项不存在"
    fi
    
    # 检查 12 个核心模块
    CORE_MODULES=(
        "ai_leader"
        "ai_customer"
        "ai_task"
        "ai_agents"
        "ai_freefall"
        "ai_ragflow"
        "ai_memory"
        "ai_skills"
        "ai_analytics"
        "ai_programming"
        "ai_gate"
        "ai_monitor"
    )
    
    for module in "${CORE_MODULES[@]}"; do
        if grep -q "$module" "$MENU_FILE"; then
            echo "✓ 核心模块 $module 存在"
        else
            echo "✗ 错误: 核心模块 $module 不存在"
        fi
    done
else
    echo "✗ 菜单配置不存在"
    exit 1
fi

echo ""
echo "=============================================="
echo "验证完成！"
echo "=============================================="
