#!/usr/bin/env bash
# ZZAutoSync - 自动 GitHub 同步脚本
# 执行时间：每天北京时间 23:00
# 功能：自动检测并同步 GitHub，支持断点续传

set -euo pipefail

# 配置
SYNC_LOG="/Users/kk/AI_Workspace/zezong-zhiguan/data/_系统/sync_log.txt"
SYNC_QUEUE="/Users/kk/AI_Workspace/zezong-zhiguan/data/_系统/sync_queue.json"
CONFIG_FILE="/Users/kk/AI_Workspace/zezong-zhiguan/config/sync_config.json"
SCRIPTS_DIR="/Users/kk/AI_Workspace/zezong-zhiguan/scripts"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log() {
    local msg="$1"
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    echo "[$timestamp] $msg" | tee -a "$SYNC_LOG"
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

# 检查网络状态
check_network() {
    log_info "检查网络连接..."
    
    # 检查 GitHub SSH 连接
    if ssh -o BatchMode=yes -o ConnectTimeout=5 github.com "exit 0" 2>/dev/null; then
        log_info "GitHub SSH 连接正常"
        return 0
    fi
    
    # 检查 GitHub HTTPS 连接
    if curl -s --head --connect-timeout 5 "https://github.com" >/dev/null 2>&1; then
        log_info "GitHub HTTPS 连接正常"
        return 0
    fi
    
    log_warn "GitHub 网络连接失败"
    return 1
}

# 检查 Git 状态
check_git_status() {
    log_info "检查 Git 状态..."
    
    cd /Users/kk/AI_Workspace/zezong-zhiguan
    
    # 检查是否有未提交的更改
    if ! git diff-index --quiet HEAD --; then
        log_info "发现未提交的更改"
        return 1
    fi
    
    # 检查与远程的差异
    if ! git fetch origin 2>/dev/null; then
        log_warn "无法获取远程仓库信息"
        return 1
    fi
    
    local local_commit=$(git rev-parse HEAD)
    local remote_commit=$(git rev-parse origin/main)
    
    if [ "$local_commit" != "$remote_commit" ]; then
        log_info "本地与远程存在差异"
        return 1
    fi
    
    log_success "Git 状态正常"
    return 0
}

# 同步代码到 GitHub
sync_to_github() {
    log_info "开始同步到 GitHub..."
    
    cd /Users/kk/AI_Workspace/zezong-zhiguan
    
    # 检查是否有未提交的更改
    if ! git diff-index --quiet HEAD --; then
        log_info "暂存并提交更改..."
        git add -A
        
        # 生成提交信息
        local commit_msg="chore: 自动同步 $(date '+%Y-%m-%d %H:%M:%S')"
        git commit -m "$commit_msg"
        log_success "提交完成"
    fi
    
    # 推送到 GitHub
    log_info "推送到 GitHub..."
    if git push origin main 2>&1; then
        log_success "GitHub 同步成功"
        return 0
    else
        log_error "GitHub 同步失败"
        return 1
    fi
}

# 记录同步结果
record_sync_result() {
    local success=$1
    local commit_id=$(git rev-parse HEAD 2>/dev/null || echo "unknown")
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    
    log_info "记录同步结果..."
    log_info "Commit ID: $commit_id"
    log_info "同步时间: $timestamp"
    log_info "同步状态: $([ $success -eq 0 ] && echo '成功' || echo '失败')"
}

# 检查并处理待同步队列
process_sync_queue() {
    log_info "检查待同步队列..."
    
    if [ -f "$SYNC_QUEUE" ]; then
        local count=$(cat "$SYNC_QUEUE" | grep -c '"status": "pending"' || echo "0")
        log_info "待同步任务数量: $count"
        
        if [ $count -gt 0 ]; then
            log_warn "发现待同步任务，优先处理队列"
            # TODO: 实现队列处理逻辑
        fi
    else
        log_info "同步队列为空"
    fi
}

# 执行每日同步
daily_sync() {
    local timestamp=$(date "+%Y-%m-%d %H:%M:%S")
    log_info "=========================================="
    log_info "每日 GitHub 同步开始 ($timestamp)"
    log_info "=========================================="
    
    # 检查网络
    if ! check_network; then
        log_warn "网络异常，跳过本次同步"
        record_sync_result 1
        return 1
    fi
    
    # 检查 Git 状态
    if ! check_git_status; then
        log_warn "Git 状态异常，跳过本次同步"
        record_sync_result 1
        return 1
    fi
    
    # 处理待同步队列
    process_sync_queue
    
    # 执行同步
    if sync_to_github; then
        log_success "=========================================="
        log_success "每日 GitHub 同步成功"
        log_success "=========================================="
        record_sync_result 0
        return 0
    else
        log_error "=========================================="
        log_error "每日 GitHub 同步失败"
        log_error "=========================================="
        record_sync_result 1
        return 1
    fi
}

# 检查是否需要强制同步
force_sync() {
    log_info "强制同步模式..."
    check_network
    sync_to_github
}

# 主函数
main() {
    case "${1:-}" in
        --force)
            force_sync
            ;;
        --status)
            log_info "显示同步状态..."
            if [ -f "$SYNC_LOG" ]; then
                tail -n 50 "$SYNC_LOG"
            else
                log_info "暂无同步记录"
            fi
            ;;
        --help)
            echo "ZZAutoSync - GitHub 自动同步工具"
            echo ""
            echo "用法:"
            echo "  bash scripts/zzautosync.sh       # 执行每日同步"
            echo "  bash scripts/zzautosync.sh --force  # 强制同步"
            echo "  bash scripts/zzautosync.sh --status # 显示同步状态"
            echo "  bash scripts/zzautosync.sh --help   # 显示帮助"
            ;;
        *)
            daily_sync
            ;;
    esac
}

# 运行主函数
main "$@"
