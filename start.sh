#!/bin/bash
# ============================================================
# 智能盯盘工作流 - 启动脚本
# ============================================================

WORK_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$WORK_DIR/logs"
PID_FILE="$WORK_DIR/monitor.pid"

# 创建日志目录
mkdir -p "$LOG_DIR"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

show_help() {
    echo -e "${BLUE}智能盯盘工作流 - 管理脚本${NC}"
    echo ""
    echo "用法: ./start.sh [命令]"
    echo ""
    echo "命令:"
    echo "  start       启动盯盘工作流"
    echo "  stop        停止盯盘工作流"
    echo "  restart     重启盯盘工作流"
    echo "  status      查看运行状态"
    echo "  test        运行测试分析"
    echo "  install     安装依赖"
    echo "  log         查看实时日志"
    echo "  report      生成日报"
    echo ""
}

install_deps() {
    echo -e "${YELLOW}📦 安装依赖...${NC}"
    
    # 检查Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}❌ Python3 未安装${NC}"
        exit 1
    fi
    
    # 安装Python依赖
    pip3 install -q schedule requests 2>/dev/null || true
    
    # 尝试安装akshare
    pip3 install -q akshare 2>/dev/null || echo -e "${YELLOW}⚠️ akshare 安装失败，将使用东方财富数据源${NC}"
    
    echo -e "${GREEN}✅ 依赖安装完成${NC}"
}

start_monitor() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${YELLOW}⚠️ 工作流已在运行 (PID: $(cat $PID_FILE))${NC}"
        return
    fi
    
    echo -e "${GREEN}🚀 启动盯盘工作流...${NC}"
    
    nohup python3 "$WORK_DIR/trading_monitor.py" > "$LOG_DIR/monitor.log" 2>&1 &
    echo $! > "$PID_FILE"
    
    sleep 2
    
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${GREEN}✅ 工作流已启动 (PID: $(cat $PID_FILE))${NC}"
        echo -e "${BLUE}📊 监控标的: 14只${NC}"
        echo -e "${BLUE}⏰ 监控频率: 每30秒${NC}"
        echo -e "${BLUE}📝 日志文件: $LOG_DIR/monitor.log${NC}"
    else
        echo -e "${RED}❌ 启动失败${NC}"
    fi
}

stop_monitor() {
    if [ ! -f "$PID_FILE" ]; then
        echo -e "${YELLOW}⚠️ 工作流未运行${NC}"
        return
    fi
    
    PID=$(cat "$PID_FILE")
    
    if kill -0 "$PID" 2>/dev/null; then
        echo -e "${YELLOW}🛑 停止工作流 (PID: $PID)...${NC}"
        kill "$PID" 2>/dev/null
        sleep 1
        
        if kill -0 "$PID" 2>/dev/null; then
            kill -9 "$PID" 2>/dev/null
        fi
        
        rm -f "$PID_FILE"
        echo -e "${GREEN}✅ 工作流已停止${NC}"
    else
        echo -e "${YELLOW}⚠️ 工作流未运行${NC}"
        rm -f "$PID_FILE"
    fi
}

show_status() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${GREEN}✅ 工作流运行中 (PID: $(cat $PID_FILE))${NC}"
        echo -e "${BLUE}📊 监控标的: 14只${NC}"
        
        # 显示最近日志
        if [ -f "$LOG_DIR/monitor.log" ]; then
            echo -e "${BLUE}📝 最近日志:${NC}"
            tail -n 5 "$LOG_DIR/monitor.log"
        fi
    else
        echo -e "${RED}❌ 工作流未运行${NC}"
    fi
}

run_test() {
    echo -e "${YELLOW}🧪 运行测试分析...${NC}"
    python3 "$WORK_DIR/trading_monitor.py"
}

show_log() {
    if [ -f "$LOG_DIR/monitor.log" ]; then
        echo -e "${BLUE}📝 实时日志 (按 Ctrl+C 退出):${NC}"
        tail -f "$LOG_DIR/monitor.log"
    else
        echo -e "${RED}❌ 日志文件不存在${NC}"
    fi
}

generate_report() {
    echo -e "${YELLOW}📋 生成日报...${NC}"
    python3 -c "
import sys
sys.path.insert(0, '$WORK_DIR')
from trading_monitor import TradingWorkflow
wf = TradingWorkflow()
report = wf.daily_report()
print(report)
"
}

# 主入口
case "${1:-}" in
    start)
        start_monitor
        ;;
    stop)
        stop_monitor
        ;;
    restart)
        stop_monitor
        sleep 1
        start_monitor
        ;;
    status)
        show_status
        ;;
    test)
        run_test
        ;;
    install)
        install_deps
        ;;
    log)
        show_log
        ;;
    report)
        generate_report
        ;;
    *)
        show_help
        ;;
esac
