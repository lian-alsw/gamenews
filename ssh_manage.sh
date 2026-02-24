#!/bin/bash
# GameNews 后端服务管理脚本
# 用法：./ssh_manage.sh [start|stop|restart|status|logs|api]

HOST="124.220.81.32"
USER="root"
PASS="LLCAL13@80601245"
REMOTE_DIR="/www/wwwroot/gamenews"

# SSH 执行命令
ssh_exec() {
    sshpass -p "$PASS" ssh -o StrictHostKeyChecking=no "$USER@$HOST" "$1"
}

case "$1" in
    start)
        echo "启动后端服务..."
        ssh_exec "cd $REMOTE_DIR && nohup uvicorn backend_api:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &"
        sleep 2
        ssh_exec "ps aux | grep uvicorn | grep -v grep"
        ;;
    stop)
        echo "停止后端服务..."
        ssh_exec "pkill -f 'uvicorn backend_api:app'"
        ;;
    restart)
        echo "重启后端服务..."
        ssh_exec "pkill -f 'uvicorn backend_api:app' || true"
        sleep 1
        ssh_exec "cd $REMOTE_DIR && nohup uvicorn backend_api:app --host 0.0.0.0 --port 8000 > backend.log 2>&1 &"
        sleep 2
        ssh_exec "ps aux | grep uvicorn | grep -v grep"
        ;;
    status)
        echo "=== 进程状态 ==="
        ssh_exec "ps aux | grep -E 'uvicorn|backend_api' | grep -v grep"
        echo ""
        echo "=== 端口监听 ==="
        ssh_exec "ss -tlnp | grep 8000"
        ;;
    logs)
        echo "=== 最近日志 ==="
        ssh_exec "tail -50 $REMOTE_DIR/backend.log"
        ;;
    logs-f)
        echo "实时日志 (Ctrl+C 退出)..."
        ssh_exec "tail -f $REMOTE_DIR/backend.log"
        ;;
    api)
        echo "=== 测试 API ==="
        ssh_exec "curl -s http://127.0.0.1:8000/api/articles?page_size=3"
        ;;
    shell)
        echo "连接到远程服务器..."
        sshpass -p "$PASS" ssh -o StrictHostKeyChecking=no "$USER@$HOST"
        ;;
    *)
        echo "GameNews 后端服务管理"
        echo ""
        echo "用法：$0 {start|stop|restart|status|logs|logs-f|api|shell}"
        echo ""
        echo "命令说明:"
        echo "  start   - 启动服务"
        echo "  stop    - 停止服务"
        echo "  restart - 重启服务"
        echo "  status  - 查看状态"
        echo "  logs    - 查看日志"
        echo "  logs-f  - 实时日志"
        echo "  api     - 测试 API"
        echo "  shell   - 登录服务器"
        ;;
esac
