#!/usr/bin/env bash
# ZZCore 部署脚本 - 自动化部署 ZZCore 到 VPS
# 日期: 2026-12-18
# 作者: AI自主执行

set -euo pipefail

# 配置
ZZCORE_SOURCE="/Users/kk/AI_Workspace/zezong-zhiguan/zzcore"
ZZCORE_VPS_DIR="/srv/zzerp/zzcore"
ZZCORE_VPS_DATA="/srv/zzerp/data/_系统"
ZZCORE_PID_FILE="/srv/zzerp/data/zzcore.pid"
ZZCORE_LOG_FILE="/srv/zzerp/data/zzcore.log"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查SSH连接
log_info "检查VPS SSH连接..."
# 优先尝试直接连接，失败则使用代理
if ! ssh -o BatchMode=yes vps-new "echo 'VPS连接正常'" 2>/dev/null; then
    log_warn "直接连接失败，尝试通过代理..."
    if ! ssh -o BatchMode=yes vps-new-via-vps "echo 'VPS连接正常'" 2>/dev/null; then
        log_error "VPS SSH连接失败（直接和代理都失败）"
        exit 1
    else
        SSH_HOST="vps-new-via-vps"
        log_info "使用代理连接成功"
    fi
else
    SSH_HOST="vps-new"
    log_info "VPS SSH连接正常"
fi

# 上传ZZCore代码
log_info "上传ZZCore代码到VPS..."
ssh "${SSH_HOST}" "mkdir -p ${ZZCORE_VPS_DIR}"
rsync -avz --progress "${ZZCORE_SOURCE}/" "${SSH_HOST}":"${ZZCORE_VPS_DIR}/"

# 安装Python依赖（使用虚拟环境）
log_info "安装Python依赖..."
ssh "${SSH_HOST}" "cd ${ZZCORE_VPS_DIR} && source /srv/zzerp/venv/bin/activate && pip install -r requirements.txt"

# 启动ZZCore服务
log_info "启动ZZCore服务..."

# 先检查是否已有进程
if ssh "${SSH_HOST}" "[ -f ${ZZCORE_PID_FILE} ] && kill -0 \$(cat ${ZZCORE_PID_FILE}) 2>/dev/null"; then
    log_warn "ZZCore服务已在运行，尝试停止..."
    ssh "${SSH_HOST}" "kill \$(cat ${ZZCORE_PID_FILE}) 2>/dev/null || true"
    sleep 2
fi

# 启动新服务（使用虚拟环境）
ssh "${SSH_HOST}" "cd ${ZZCORE_VPS_DIR} && source /srv/zzerp/venv/bin/activate && nohup python -m uvicorn src.zzcore.api.app:app --host 0.0.0.0 --port 8766 --log-level error > ${ZZCORE_LOG_FILE} 2>&1 & echo \$! > ${ZZCORE_PID_FILE}"

sleep 3

# 验证服务
log_info "验证ZZCore服务..."
SSH_CMD="cd ${ZZCORE_VPS_DIR} && curl -s http://localhost:8766/health"
ssh "${SSH_HOST}" "$SSH_CMD" | python3 -m json.tool

log_info "ZZCore部署完成"
log_info "服务日志: ${ZZCORE_LOG_FILE}"
log_info "PID文件: ${ZZCORE_PID_FILE}"
