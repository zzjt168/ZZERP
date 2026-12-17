#!/bin/bash
# ZZAI-Workspace 广州VPS异地同步脚本
# 同步策略：每6小时同步一次完整的加密备份包
# 同步方式：rsync + SHA-256校验

set -e

# 配置
SOURCE_DIR="/Users/kk/ZZAI-Workspace/06_企业加密数据备份"
VPS_HOST="vps-new-via-vps"
REMOTE_BASE="/srv/zzai-backup"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_DIR="/Users/kk/ZZAI-Workspace/08_校验与审计日志"
LOG_FILE="$LOG_DIR/zzai_backup_sync_$(date +%Y%m).log"

# 确保日志目录存在
mkdir -p "$LOG_DIR"

# 目录映射 (英文名称)
DIRS=("ERP数据库:01_ERP数据库" "OA数据库:02_OA数据库" "人效数据库:03_人效数据库" "公钥加密备份:04_完整灾备包" "GitHub源码备份:05_GitHub源码备份" "企业资料备份:06_企业资料备份" "系统恢复配置:07_系统恢复配置" "校验与审计日志:08_校验与审计日志" "灾难恢复指南:09_灾难恢复指南")

log() {
    local msg="[$(date '+%Y-%m-%d %H:%M:%S')] $1"
    echo "$msg" | tee -a "$LOG_FILE"
}

sync_directory() {
    local local_dir_name="$1"
    local remote_dir_name="$2"
    
    local local_path="$SOURCE_DIR/$local_dir_name"
    
    if [ ! -d "$local_path" ]; then
        log "⚠️ 本地目录不存在: $local_dir_name"
        return 1
    fi
    
    log "开始同步: $local_dir_name -> $REMOTE_BASE/$remote_dir_name"
    
    # 使用 rsync + SHA-256 校验
    if rsync -avz --progress --delete --checksum "$local_path"/ "$VPS_HOST:$REMOTE_BASE/$remote_dir_name/" 2>&1 | tee -a "$LOG_FILE"; then
        log "✅ 同步完成: $local_dir_name"
        return 0
    else
        log "❌ 同步失败: $local_dir_name"
        return 1
    fi
}

main() {
    mkdir -p "$LOG_DIR"
    log "=========================================="
    log "开始异地同步: $TIMESTAMP"
    log "源目录: $SOURCE_DIR"
    log "目标: $VPS_HOST:$REMOTE_BASE"
    log "=========================================="
    
    local failed=0
    local total=${#DIRS[@]}
    
    for entry in "${DIRS[@]}"; do
        local local_dir="${entry%%:*}"
        local remote_dir="${entry##*:}"
        
        if ! sync_directory "$local_dir" "$remote_dir"; then
            failed=$((failed + 1))
        fi
    done
    
    log "=========================================="
    if [ $failed -eq 0 ]; then
        log "✅ 异地同步完成: $TIMESTAMP (成功: $total, 失败: $failed)"
    else
        log "❌ 异地同步完成: $TIMESTAMP (成功: $((total - failed)), 失败: $failed)"
    fi
    log "=========================================="
    
    # 生成同步摘要
    local summary_file="$LOG_DIR/zzai_backup_sync_summary_$TIMESTAMP.txt"
    {
        echo "异地同步摘要"
        echo "时间: $TIMESTAMP"
        echo "同步源: $SOURCE_DIR"
        echo "目标主机: $VPS_HOST"
        echo "目标路径: $REMOTE_BASE"
        echo "同步目录数: $total"
        echo "成功目录: $((total - failed))"
        echo "失败目录: $failed"
        echo "同步日志: $LOG_FILE"
    } > "$summary_file"
    
    echo ""
    echo "同步摘要: $summary_file"
    cat "$summary_file"
}

main "$@"
