#!/bin/bash
# ZZCoder Server 守护进程管理脚本
# =================================
# 用法: bash scripts/zzcoder-daemon.sh {start|stop|status|restart}

set -e

DAEMON_NAME="zzcoder-server"
DAEMON_PIDFILE="/tmp/zzcoder-server.pid"
DAEMON_LOG="/tmp/zzcoder-server.log"

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "$1" in
  start)
    echo "启动 ZZCoder 守护进程..."
    
    # 检查是否已运行
    if [ -f "$DAEMON_PIDFILE" ]; then
      PID=$(cat "$DAEMON_PIDFILE")
      if kill -0 "$PID" 2>/dev/null; then
        echo "❌ 错误: ZZCoder 已在运行 (PID: $PID)"
        exit 1
      else
        echo "⚠️  清理旧 PID 文件..."
        rm -f "$DAEMON_PIDFILE"
      fi
    fi
    
    # 启动进程
    cd "$SCRIPT_DIR/.."
    cd web
    nohup node src/server/index.js > "$DAEMON_LOG" 2>&1 &
    PID=$!
    echo $PID > "$DAEMON_PIDFILE"
    
    echo "✅ ZZCoder 已启动 (PID: $PID)"
    echo "日志文件: $DAEMON_LOG"
    ;;
    
  stop)
    echo "停止 ZZCoder 守护进程..."
    
    if [ ! -f "$DAEMON_PIDFILE" ]; then
      echo "❌ 错误: PID 文件不存在，进程可能未运行"
      exit 1
    fi
    
    PID=$(cat "$DAEMON_PIDFILE")
    
    if kill -0 "$PID" 2>/dev/null; then
      echo "正在停止进程 (PID: $PID)..."
      kill "$PID"
      sleep 2
      
      # 强制停止
      if kill -0 "$PID" 2>/dev/null; then
        echo "强制终止进程..."
        kill -9 "$PID"
      fi
      
      rm -f "$DAEMON_PIDFILE"
      echo "✅ ZZCoder 已停止"
    else
      echo "❌ 错误: 进程不存在"
      rm -f "$DAEMON_PIDFILE"
      exit 1
    fi
    ;;
    
  status)
    if [ -f "$DAEMON_PIDFILE" ]; then
      PID=$(cat "$DAEMON_PIDFILE")
      if kill -0 "$PID" 2>/dev/null; then
        echo "✅ ZZCoder 正在运行 (PID: $PID)"
        
        # 检查端口
        PORT=${ZZCODER_PORT:-8765}
        if lsof -i :$PORT &> /dev/null; then
          echo "  端口: $PORT (监听中)"
        else
          echo "  端口: $PORT (未监听)"
        fi
        
        # 显示日志最后 10 行
        if [ -f "$DAEMON_LOG" ]; then
          echo ""
          echo "最后日志:"
          tail -n 10 "$DAEMON_LOG" | sed 's/^/  /'
        fi
      else
        echo "❌ ZZCoder 未运行 (PID 文件存在但进程不存在)"
        rm -f "$DAEMON_PIDFILE"
      fi
    else
      echo "❌ ZZCoder 未运行"
    fi
    ;;
    
  restart)
    "$0" stop
    sleep 1
    "$0" start
    ;;
    
  log)
    if [ -f "$DAEMON_LOG" ]; then
      tail -f "$DAEMON_LOG"
    else
      echo "❌ 日志文件不存在"
    fi
    ;;
    
  *)
    echo "用法: $0 {start|stop|status|restart|log}"
    exit 1
    ;;
esac
