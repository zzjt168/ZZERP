#!/bin/bash
# zzai_automated_backup.sh - ZZAI-Workspace 自动备份脚本
# 说明：此脚本由 launchd 调度执行

set -euo pipefail

# 配置
BACKUP_SCRIPT="/Users/kk/AI_Workspace/zezong-zhiguan/scripts/create_encrypted_backup_v2.py"
LOG_DIR="/Users/kk/ZZAI-Workspace/11_自动备份日志"
BACKUP_DIR="/Users/kk/ZZAI-Workspace/06_企业加密数据备份"
ERROR_LOG="$LOG_DIR/backup_error.log"
SUCCESS_LOG="$LOG_DIR/backup_success.log"

# 确保目录存在
mkdir -p "$LOG_DIR"

# 记录日志函数
log() {
    local msg="[$(date '+%Y-%m-%d %H:%M:%S')] $1"
    echo "$msg"
    echo "$msg" >> "$LOG_DIR/backup.log"
}

# 错误处理函数
error_exit() {
    local msg="ERROR: $1"
    echo "$msg" >> "$ERROR_LOG"
    log "$msg"
    exit 1
}

log "开始自动备份..."

# 检查 Python 脚本
if [[ ! -f "$BACKUP_SCRIPT" ]]; then
    error_exit "备份脚本不存在: $BACKUP_SCRIPT"
fi

# 检查 GPG
if ! command -v gpg &> /dev/null; then
    error_exit "GPG 未安装"
fi

log "检查依赖: ✅ Python 和 GPG 可用"

# 执行备份
log "正在执行备份..."
if python3 "$BACKUP_SCRIPT" >> "$LOG_DIR/backup.log" 2>&1; then
    log "备份完成: ✅ 成功"
    
    # 检查是否有新的备份包
    if ls "$BACKUP_DIR"/ERP数据库/备份包/*.gpg &> /dev/null; then
        LATEST_BACKUP=$(ls -t "$BACKUP_DIR"/ERP数据库/备份包/*.gpg | head -1)
        log "最新备份包: $(basename "$LATEST_BACKUP")"
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] 成功: $(basename "$LATEST_BACKUP")" >> "$SUCCESS_LOG"
    fi
else
    error_exit "备份失败"
fi

log "自动备份完成"
