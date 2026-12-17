#!/bin/bash
# zzai_airdrop_backup.sh - ZZAI-Workspace 自动 AirDrop 备份脚本
# 执行时间：每 6 小时一次

set -euo pipefail

# 配置
BACKUP_SCRIPT="/Users/kk/AI_Workspace/zezong-zhiguan/scripts/create_airdrop_backup.py"
LOG_DIR="/Users/kk/ZZAI-Workspace/11_自动备份日志/手机备份"
AIRDROP_DIR="/Users/kk/ZZAI-Workspace/06_企业加密数据备份/手机灾备包"

# 确保目录存在
mkdir -p "$LOG_DIR"

# 记录日志函数
log() {
    local msg="[$(date '+%Y-%m-%d %H:%M:%S')] $1"
    echo "$msg"
    echo "$msg" >> "$LOG_DIR/airdrop_backup.log"
}

# 错误处理函数
error_exit() {
    local msg="ERROR: $1"
    echo "$msg" >> "$LOG_DIR/airdrop_error.log"
    log "$msg"
    exit 1
}

log "开始自动 AirDrop 备份..."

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
log "正在执行 AirDrop 备份..."
if python3 "$BACKUP_SCRIPT" >> "$LOG_DIR/airdrop_backup.log" 2>&1; then
    log "AirDrop 备份完成: ✅ 成功"
    
    # 检查是否有新的备份包
    if ls "$AIRDROP_DIR"/*.gpg &> /dev/null; then
        LATEST_BACKUP=$(ls -t "$AIRDROP_DIR"/*.gpg | head -1)
        log "最新 AirDrop 备份: $(basename "$LATEST_BACKUP")"
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] 成功: $(basename "$LATEST_BACKUP")" >> "$LOG_DIR/airdrop_success.log"
    fi
else
    error_exit "AirDrop 备份失败"
fi

log "自动 AirDrop 备份完成"
