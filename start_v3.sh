#!/bin/bash
# ============================================================
# 智能盯盘工作流 v3.0 - 启动脚本
# ============================================================

WORK_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$WORK_DIR/logs"
PID_FILE="$WORK_DIR/monitor.pid"
MAIN_SCRIPT="trading_monitor_v3.py"

mkdir -p "$LOG_DIR"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; BLUE='\033[0;34m'; NC='\033[0m'

show_help() {
    echo -e "${BLUE}智能盯盘工作流 v3.0${NC}"
    echo ""
    echo "用法: ./start_v3.sh [命令]"
    echo ""
    echo "命令:"
    echo "  start       启动实时监控"
    echo "  stop        停止监控"
    echo "  restart     重启监控"
    echo "  status      查看状态"
    echo "  test        运行一次完整分析"
    echo "  report      仅生成日报推送"
    echo "  setup       配置微信推送向导"
    echo "  install     安装依赖 (akshare + requests)"
    echo "  log         查看实时日志"
    echo "  push-test   测试微信推送"
    echo ""
}

install_deps() {
    echo -e "${YELLOW}📦 安装依赖...${NC}"
    pip3 install -q requests schedule 2>/dev/null || true
    pip3 install -q akshare 2>/dev/null && echo -e "${GREEN}✅ akshare 安装成功${NC}" || echo -e "${YELLOW}⚠️ akshare 安装失败，将使用东方财富直连${NC}"
    echo -e "${GREEN}✅ 依赖安装完成${NC}"
}

start_monitor() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${YELLOW}⚠️ 已在运行 (PID: $(cat $PID_FILE))${NC}"
        return
    fi
    
    echo -e "${GREEN}🚀 启动实时监控...${NC}"
    nohup python3 "$WORK_DIR/$MAIN_SCRIPT" --watch > "$LOG_DIR/monitor.log" 2>&1 &
    echo $! > "$PID_FILE"
    sleep 2
    
    if kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${GREEN}✅ 监控已启动 (PID: $(cat $PID_FILE))${NC}"
        echo -e "${BLUE}   ETF止损: -20% | 个股止损: -30%${NC}"
        echo -e "${BLUE}   扫描间隔: 30秒${NC}"
    else
        echo -e "${RED}❌ 启动失败，查看日志: tail $LOG_DIR/monitor.log${NC}"
    fi
}

stop_monitor() {
    if [ ! -f "$PID_FILE" ]; then
        echo -e "${YELLOW}⚠️ 未运行${NC}"; return
    fi
    PID=$(cat "$PID_FILE")
    kill "$PID" 2>/dev/null && echo -e "${GREEN}✅ 已停止 (PID: $PID)${NC}" || echo -e "${YELLOW}⚠️ 进程不存在${NC}"
    rm -f "$PID_FILE"
}

show_status() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo -e "${GREEN}✅ 运行中 (PID: $(cat $PID_FILE))${NC}"
        echo -e "${BLUE}   最新日志:${NC}"
        tail -n 10 "$LOG_DIR/monitor.log" 2>/dev/null || true
    else
        echo -e "${RED}❌ 未运行${NC}"
    fi
}

run_test() {
    echo -e "${YELLOW}🧪 运行完整分析...${NC}"
    python3 "$WORK_DIR/$MAIN_SCRIPT"
}

generate_report() {
    echo -e "${YELLOW}📋 生成日报...${NC}"
    python3 "$WORK_DIR/$MAIN_SCRIPT" --report
}

run_setup() {
    python3 "$WORK_DIR/$MAIN_SCRIPT" --setup
}

show_log() {
    if [ -f "$LOG_DIR/monitor.log" ]; then
        tail -f "$LOG_DIR/monitor.log"
    else
        echo -e "${RED}❌ 日志文件不存在${NC}"
    fi
}

test_push() {
    echo -e "${YELLOW}📱 测试微信推送...${NC}"
    python3 -c "
import sys
sys.path.insert(0, '$WORK_DIR')
from trading_monitor_v3 import WeChatPusher
w = WeChatPusher()
if w.channels:
    w.push('🧪 盯盘系统测试', '如果你收到这条消息，说明微信推送配置成功！\n\n通道: ' + ', '.join(w.channels) + '\n时间: $(date)', 'info')
else:
    print('❌ 未配置任何推送通道')
    print()
    print('推荐方案:')
    print('  WxPusher: https://wxpusher.zjiecode.com 扫码即用')
    print('  企业微信: 建群→添加机器人→获取webhook')
    print()
    print('修改 Config 类填入 token 后重试')
"
}
}

case "${1:-}" in
    start)    start_monitor ;;
    stop)     stop_monitor ;;
    restart)  stop_monitor; sleep 1; start_monitor ;;
    status)   show_status ;;
    test)     run_test ;;
    report)   generate_report ;;
    setup)    run_setup ;;
    install)  install_deps ;;
    log)      show_log ;;
    push-test) test_push ;;
    *)        show_help ;;
esac
