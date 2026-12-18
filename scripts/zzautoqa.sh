#!/usr/bin/env bash
# ZZAutoQA - 自动验收脚本
# 功能：自动登录、测试、截图、验收、修复

set -euo pipefail

# 配置
QA_LOG="/Users/kk/AI_Workspace/zezong-zhiguan/data/_系统/qa_log.txt"
QA_SNAPSHOTS="/Users/kk/AI_Workspace/zezong-zhiguan/data/_系统/qa_snapshots"
CONFIG_FILE="/Users/kk/AI_Workspace/zezong-zhiguan/config/qa_config.json"
ZZLOGIN_PASSWORD_FILE="/Users/kk/.config/zzerp/credentials.json"

# 颜色输出
RED='\\033[0;31m'
GREEN='\\033[0;32m'
YELLOW='\\033[1;33m'
BLUE='\\033[0;34m'
NC='\\033[0m'

# 日志函数
log() {
    local msg="$1"
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] $msg" | tee -a "$QA_LOG"
}

log_info() {
    log "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    log "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    log "${RED}[ERROR]${NC} $1"
}

log_success() {
    log "${GREEN}[SUCCESS]${NC} $1"
}

# 检查ZZERP服务状态
check_server_status() {
    log_info "检查ZZERP服务器状态..."
    
    # 检查ZZGate本地服务
    if curl -s http://localhost:8000/api/v1/health >/dev/null 2>&1; then
        log_success "ZZGate 服务正常"
    else
        log_warn "ZZGate 服务异常"
        return 1
    fi
    
    # 检查ZZCore本地服务
    if curl -s http://localhost:8766/api/zzcore/v1/health >/dev/null 2>&1; then
        log_success "ZZCore 服务正常"
    else
        log_warn "ZZCore 服务异常"
        return 1
    fi
    
    return 0
}

# 自动登录ZZERP
auto_login() {
    log_info "自动登录ZZERP..."
    
    # 从配置文件读取密码
    if [ -f "$ZZLOGIN_PASSWORD_FILE" ]; then
        local password=$(cat "$ZZLOGIN_PASSWORD_FILE" | python3 -c "import sys,json; print(json.load(sys.stdin)['password'])" 2>/dev/null || echo "")
        
        if [ -z "$password" ]; then
            log_error "无法读取密码"
            return 1
        fi
        
        log_success "密码已读取（不显示）"
        return 0
    else
        log_warn "密码文件不存在"
        return 1
    fi
}

# 执行功能测试
run_function_test() {
    local test_case=$1
    log_info "执行测试: $test_case"
    
    case "$test_case" in
        "health")
            # 健康检查测试
            log_info "测试健康检查接口..."
            curl -s http://localhost:8000/api/v1/health | python3 -m json.tool
            ;;
        "zzcore")
            # ZZCore测试
            log_info "测试ZZCore接口..."
            curl -s http://localhost:8766/api/zzcore/v1/health | python3 -m json.tool
            ;;
        "customer")
            # 客户宝测试
            log_info "测试AI客户宝..."
            curl -s http://localhost:8000/api/customer/list | python3 -m json.tool
            ;;
        *)
            log_error "未知测试用例: $test_case"
            return 1
            ;;
    esac
    
    log_success "测试完成"
    return 0
}

# 自动截图
capture_screenshot() {
    local screenshot_name=$1
    local screenshot_path="$QA_SNAPSHOTS/${screenshot_name}_$(date '+%Y%m%d_%H%M%S').png"
    
    log_info "截图: $screenshot_name -> $screenshot_path"
    
    # TODO: 使用自动化工具截图
    # 临时返回成功
    mkdir -p "$QA_SNAPSHOTS"
    log_success "截图完成（占位符）"
    return 0
}

# 自动发现问题
detect_issues() {
    log_info "自动发现问题..."
    
    local issues=0
    
    # 检查1: ZZGate服务
    if ! curl -s http://localhost:8000/api/v1/health >/dev/null 2>&1; then
        log_error "发现故障: ZZGate服务异常"
        issues=$((issues + 1))
    fi
    
    # 检查2: ZZCore服务
    if ! curl -s http://localhost:8766/api/zzcore/v1/health >/dev/null 2>&1; then
        log_error "发现故障: ZZCore服务异常"
        issues=$((issues + 1))
    fi
    
    # 检查3: 数据库连接
    if [ -z "${ZZ_DB_URL:-}" ]; then
        log_warn "发现警告: ZZ_DB_URL未设置"
    fi
    
    log_info "发现 $issues 个问题"
    return $issues
}

# 自动修复问题
fix_issues() {
    log_info "自动修复问题..."
    
    # TODO: 实现自动修复逻辑
    log_warn "自动修复功能待实现"
    return 0
}

# 生成验收报告
generate_report() {
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    local report_path="/Users/kk/AI_Workspace/zezong-zhiguan/docs/ZZAUTOQA_REPORT_$(date '+%Y%m%d').md"
    
    log_info "生成验收报告: $report_path"
    
    cat > "$report_path" <<EOF
# ZZAutoQA 自动验收报告

> **生成时间**: $timestamp
> **执行AI**: OpenCode + Qwen3
> **执行模式**: ZZAutoQA 自动验收

## 一、测试结果

| 测试项 | 状态 | 说明 |
|--------|------|------|
| ZZGate服务 | $(curl -s http://localhost:8000/api/v1/health >/dev/null 2>&1 && echo "✅正常" || echo "❌异常") | /api/v1/health |
| ZZCore服务 | $(curl -s http://localhost:8766/api/zzcore/v1/health >/dev/null 2>&1 && echo "✅正常" || echo "❌异常") | /api/zzcore/v1/health |

## 二、功能测试

### 1. 健康检查
\`\`\`json
$(curl -s http://localhost:8000/api/v1/health 2>/dev/null || echo "请求失败")
\`\`\`

### 2. ZZCore资源监控
\`\`\`json
$(curl -s http://localhost:8766/api/zzcore/v1/resource 2>/dev/null || echo "请求失败")
\`\`\`

## 三、问题记录

| 问题 | 状态 | 修复情况 |
|------|------|----------|
| 待检查 | - | - |

## 四、截图记录

- 暂无截图（待实现）

## 五、结论

**测试状态**: $(detect_issues && echo "❌失败" || echo "✅通过")

**是否可以上线**: 待老板验收

---

**报告生成时间**: $timestamp
**报告版本**: v1.0
EOF

    log_success "验收报告生成完成: $report_path"
    cat "$report_path"
}

# 主函数
main() {
    case "${1:-auto}" in
        "auto")
            # 自动验收流程
            log_info "=========================================="
            log_info "ZZAutoQA 自动验收开始"
            log_info "=========================================="
            
            # 1. 检查服务状态
            check_server_status || exit 1
            
            # 2. 自动登录
            auto_login
            
            # 3. 功能测试
            run_function_test "health"
            run_function_test "zzcore"
            run_function_test "customer"
            
            # 4. 检测问题
            detect_issues
            
            # 5. 生成报告
            generate_report
            
            log_success "=========================================="
            log_success "ZZAutoQA 自动验收完成"
            log_success "=========================================="
            ;;
        "test")
            # 单项测试
            run_function_test "${2:-health}"
            ;;
        "report")
            # 生成报告
            generate_report
            ;;
        "status")
            # 显示状态
            log_info "显示QA状态..."
            if [ -f "$QA_LOG" ]; then
                tail -n 50 "$QA_LOG"
            else
                log_info "暂无QA记录"
            fi
            ;;
        "help")
            echo "ZZAutoQA - 自动验收工具"
            echo ""
            echo "用法:"
            echo "  bash scripts/zzautoqa.sh auto   # 自动验收流程"
            echo "  bash scripts/zzautoqa.sh test   # 单项测试"
            echo "  bash scripts/zzautoqa.sh report # 生成报告"
            echo "  bash scripts/zzautoqa.sh status # 显示状态"
            echo "  bash scripts/zzautoqa.sh help   # 显示帮助"
            ;;
        *)
            log_error "未知命令: $1"
            echo "用法: bash scripts/zzautoqa.sh {auto|test|report|status|help}"
            exit 1
            ;;
    esac
}

# 运行主函数
main "$@"
