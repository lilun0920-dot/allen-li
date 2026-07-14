#!/bin/bash
# ============================================================
# 智能盯盘工作流 - 一键本地部署脚本
# 适用于: macOS / Ubuntu / CentOS / Debian
# 用法: bash deploy.sh
# ============================================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

INSTALL_DIR="$HOME/trading_workflow"
LOG_DIR="$INSTALL_DIR/logs"
VENV_DIR="$INSTALL_DIR/.venv"
CRON_SCHEDULE="*/5 * * * 1-5"  # 工作日每5分钟

echo ""
echo -e "${CYAN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║       智能盯盘工作流 v3.0 - 一键部署            ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}安装目录: ${INSTALL_DIR}${NC}"
echo ""

# ============================================================
# Step 1: 环境检查
# ============================================================
echo -e "${YELLOW}[1/6] 环境检查...${NC}"

# Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 未安装，请先安装 Python 3.9+${NC}"
    exit 1
fi

PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo -e "  ${GREEN}✅ Python ${PY_VER}${NC}"

# pip
if ! command -v pip3 &> /dev/null; then
    echo -e "${RED}❌ pip3 未安装${NC}"
    exit 1
fi
echo -e "  ${GREEN}✅ pip3 已就绪${NC}"

# 网络检查
echo -e "  ${BLUE}⏳ 检查行情API连通性...${NC}"
if curl -s --connect-timeout 5 "https://push2.eastmoney.com/api/qt/stock/get?secid=1.513500&fields=f43" > /dev/null 2>&1; then
    echo -e "  ${GREEN}✅ 东方财富行情API 可达${NC}"
else
    echo -e "  ${YELLOW}⚠️ 东方财富行情API 不可达（可能需代理）${NC}"
fi

# ============================================================
# Step 2: 创建目录结构
# ============================================================
echo ""
echo -e "${YELLOW}[2/6] 创建目录...${NC}"

mkdir -p "$INSTALL_DIR"
mkdir -p "$LOG_DIR"
mkdir -p "$INSTALL_DIR/data"       # K线数据缓存
mkdir -p "$INSTALL_DIR/backups"    # 配置备份

echo -e "  ${GREEN}✅ 目录已创建${NC}"

# ============================================================
# Step 3: 安装 Python 依赖
# ============================================================
echo ""
echo -e "${YELLOW}[3/6] 安装 Python 依赖...${NC}"

# 创建虚拟环境（可选）
if [ "$USE_VENV" = "yes" ]; then
    echo -e "  ${BLUE}创建虚拟环境...${NC}"
    python3 -m venv "$VENV_DIR"
    source "$VENV_DIR/bin/activate"
    PIP="$VENV_DIR/bin/pip"
else
    PIP="pip3"
fi

echo -e "  ${BLUE}安装 requests...${NC}"
$PIP install -q requests 2>/dev/null || true

echo -e "  ${BLUE}安装 schedule...${NC}"
$PIP install -q schedule 2>/dev/null || true

echo -e "  ${BLUE}安装 akshare（行情核心）...${NC}"
if $PIP install -q akshare 2>/dev/null; then
    echo -e "  ${GREEN}✅ akshare 安装成功${NC}"
    AKSHARE_OK=true
else
    echo -e "  ${YELLOW}⚠️ akshare 安装失败，将使用东方财富直连${NC}"
    AKSHARE_OK=false
fi

echo -e "  ${BLUE}安装 ta-lib（技术指标，可选）...${NC}"
$PIP install -q TA-Lib 2>/dev/null && echo -e "  ${GREEN}✅ TA-Lib 已安装${NC}" || echo -e "  ${YELLOW}⚠️ TA-Lib 未安装（技术分析使用自研实现，不受影响）${NC}"

# ============================================================
# Step 4: 部署代码文件
# ============================================================
echo ""
echo -e "${YELLOW}[4/6] 部署代码文件...${NC}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 从当前目录复制文件
if [ -f "$SCRIPT_DIR/trading_monitor_v3.py" ]; then
    cp "$SCRIPT_DIR/trading_monitor_v3.py" "$INSTALL_DIR/"
    cp "$SCRIPT_DIR/ai_analyzer.py" "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/technical_analysis.py" "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/data_source.py" "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/quote_server.py" "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/start_v3.sh" "$INSTALL_DIR/start.sh" 2>/dev/null || true
    cp "$SCRIPT_DIR/config_v3.ini" "$INSTALL_DIR/config.ini" 2>/dev/null || true
    chmod +x "$INSTALL_DIR/start.sh" 2>/dev/null || true
    echo -e "  ${GREEN}✅ 从当前目录复制完成${NC}"
elif [ -f "$SCRIPT_DIR/../trading_workflow/trading_monitor_v3.py" ]; then
    cp "$SCRIPT_DIR/../trading_workflow/"*.py "$INSTALL_DIR/"
    cp "$SCRIPT_DIR/../trading_workflow/"*.sh "$INSTALL_DIR/" 2>/dev/null || true
    cp "$SCRIPT_DIR/../trading_workflow/config_v3.ini" "$INSTALL_DIR/config.ini" 2>/dev/null || true
    chmod +x "$INSTALL_DIR/"*.sh 2>/dev/null || true
    echo -e "  ${GREEN}✅ 从上级目录复制完成${NC}"
else
    echo -e "  ${RED}❌ 找不到源代码文件，请确保在 trading_workflow 目录中运行${NC}"
    exit 1
fi

echo -e "  ${GREEN}✅ 文件部署完成${NC}"
echo ""
echo -e "  文件清单:"
ls -la "$INSTALL_DIR"/*.py "$INSTALL_DIR"/*.sh "$INSTALL_DIR"/*.ini 2>/dev/null | awk '{print "    " $NF}'

# ============================================================
# Step 5: 初始化测试
# ============================================================
echo ""
echo -e "${YELLOW}[5/6] 运行初始化测试...${NC}"

# 快速测试行情接口
echo -e "  ${BLUE}测试行情接口...${NC}"
TEST_RESULT=$(python3 -c "
import sys, json
sys.path.insert(0, '$INSTALL_DIR')
try:
    from data_source import EastmoneyDataSource
    ds = EastmoneyDataSource()
    q = ds.get_realtime_quote('513500')
    if q:
        print(f'OK|{q[\"price\"]}|{q[\"change_pct\"]}')
    else:
        print('NO_DATA')
except Exception as e:
    print(f'ERROR|{e}')
" 2>/dev/null || echo "ERROR|测试异常")

if [[ "$TEST_RESULT" == OK* ]]; then
    IFS='|' read -r _ PRICE CHANGE <<< "$TEST_RESULT"
    echo -e "  ${GREEN}✅ 行情接口正常${NC}"
    echo -e "    标普500ETF(513500): ${PRICE} ${CHANGE}%"
else
    echo -e "  ${YELLOW}⚠️ 行情接口测试失败: ${TEST_RESULT}${NC}"
    echo -e "  ${YELLOW}  系统会使用截图数据运行，部署到本地后自动恢复${NC}"
fi

# 测试行情服务器
echo -e "  ${BLUE}测试行情服务器...${NC}"
python3 -c "
import sys
sys.path.insert(0, '$INSTALL_DIR')
from quote_server import QuoteServer
s = QuoteServer()
print('行情服务器初始化成功')
print(f'监控标的: {len(s.WATCH_CODES)} 只')
" 2>/dev/null && echo -e "  ${GREEN}✅ 行情服务器就绪${NC}" || echo -e "  ${YELLOW}⚠️ 行情服务器测试跳过${NC}"

# 测试主程序
echo -e "  ${BLUE}测试主程序...${NC}"
python3 -c "
import sys
sys.path.insert(0, '$INSTALL_DIR')
from trading_monitor_v3 import TradingWorkflowV3
wf = TradingWorkflowV3()
print('主程序初始化成功')
print(f'持仓: {len(wf.positions)}只 | ETF止损: -20% | 个股止损: -30%')
" 2>/dev/null && echo -e "  ${GREEN}✅ 主程序初始化成功${NC}" || echo -e "  ${RED}❌ 主程序初始化失败${NC}"

# ============================================================
# Step 6: 配置启动
# ============================================================
echo ""
echo -e "${YELLOW}[6/6] 配置启动选项...${NC}"

# 生成 systemd 服务文件（Linux）
if [[ "$OSTYPE" == "linux-gnu"* ]]; then
    SERVICE_FILE="/etc/systemd/system/trading-monitor.service"
    echo -e "  ${BLUE}生成 systemd 服务...${NC}"
    
    cat > "$INSTALL_DIR/trading-monitor.service" << SYSTEMD
[Unit]
Description=智能盯盘工作流
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$INSTALL_DIR
ExecStart=$(which python3) -u $INSTALL_DIR/trading_monitor_v3.py --watch
Restart=always
RestartSec=10
StandardOutput=append:$LOG_DIR/monitor.log
StandardError=append:$LOG_DIR/monitor.log

[Install]
WantedBy=multi-user.target
SYSTEMD

    # 行情服务器 systemd
    cat > "$INSTALL_DIR/quote-server.service" << SYSTEMD2
[Unit]
Description=行情缓存服务器
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$INSTALL_DIR
ExecStart=$(which python3) -u $INSTALL_DIR/quote_server.py --interval 30
Restart=always
RestartSec=10
StandardOutput=append:$LOG_DIR/quote_server.log
StandardError=append:$LOG_DIR/quote_server.log

[Install]
WantedBy=multi-user.target
SYSTEMD2

    echo -e "  ${GREEN}✅ systemd 服务已生成${NC}"
    echo ""
    echo -e "  ${CYAN}设置开机自启:${NC}"
    echo -e "    sudo cp $INSTALL_DIR/trading-monitor.service /etc/systemd/system/"
    echo -e "    sudo cp $INSTALL_DIR/quote-server.service /etc/systemd/system/"
    echo -e "    sudo systemctl daemon-reload"
    echo -e "    sudo systemctl enable quote-server trading-monitor"
    echo -e "    sudo systemctl start quote-server trading-monitor"
fi

# 生成 launchd plist（macOS）
if [[ "$OSTYPE" == "darwin"* ]]; then
    PLIST_FILE="$HOME/Library/LaunchAgents/com.trading.monitor.plist"
    echo -e "  ${BLUE}生成 launchd 配置...${NC}"
    
    cat > "$INSTALL_DIR/com.trading.monitor.plist" << LAUNCHD
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.trading.monitor</string>
    <key>ProgramArguments</key>
    <array>
        <string>$(which python3)</string>
        <string>-u</string>
        <string>$INSTALL_DIR/trading_monitor_v3.py</string>
        <string>--watch</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$INSTALL_DIR</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$LOG_DIR/monitor.log</string>
    <key>StandardErrorPath</key>
    <string>$LOG_DIR/monitor.log</string>
</dict>
</plist>
LAUNCHD

    echo -e "  ${GREEN}✅ launchd 配置已生成${NC}"
    echo ""
    echo -e "  ${CYAN}设置开机自启:${NC}"
    echo -e "    cp $INSTALL_DIR/com.trading.monitor.plist $PLIST_FILE"
    echo -e "    launchctl load $PLIST_FILE"
fi

# 生成 crontab 备份方案
CRON_LINE="*/5 * * * 1-5 cd $INSTALL_DIR && $(which python3) trading_monitor_v3.py --report >> $LOG_DIR/cron.log 2>&1"
echo ""
echo -e "  ${CYAN}crontab 备选方案 (每5分钟):${NC}"
echo -e "    ${CRON_LINE}"

# ============================================================
# 部署完成
# ============================================================
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║              ✅ 部署完成！                       ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}📁 安装目录: ${INSTALL_DIR}${NC}"
echo -e "${BLUE}📝 日志目录: ${LOG_DIR}${NC}"
echo ""
echo -e "${CYAN}🚀 快速命令:${NC}"
echo -e "  cd ${INSTALL_DIR}"
echo -e ""
echo -e "  # 行情数据 (先启动，盯盘程序会自动读取缓存)"
echo -e "  python3 quote_server.py --once               # 拉取一次行情"
echo -e "  python3 quote_server.py --interval 30       # 启动行情服务器 (每30秒刷新)"
echo -e ""
echo -e "  # 盯盘分析"
echo -e "  python3 trading_monitor_v3.py               # 运行一次分析"
echo -e "  python3 trading_monitor_v3.py --watch       # 启动实时监控"
echo -e "  python3 trading_monitor_v3.py --setup       # 微信推送配置向导"
echo -e "  ./start.sh start                           # 后台启动"
echo -e "  ./start.sh status                          # 查看状态"
echo -e "  ./start.sh stop                            # 停止"
echo -e "  tail -f ${LOG_DIR}/monitor.log             # 实时日志"
echo ""
echo -e "${YELLOW}⚠️ 部署后需要做的:${NC}"
echo -e "  1. 配置微信推送: 编辑 ${INSTALL_DIR}/trading_monitor_v3.py"
echo -e "     修改 PUSHPLUS_TOKEN = \"你的token\""
echo -e "  2. (Linux) 设置开机自启: sudo systemctl enable trading-monitor"
echo -e "  3. (macOS) 设置开机自启: launchctl load ~/Library/LaunchAgents/com.trading.monitor.plist"
echo ""
echo -e "${CYAN}============================================${NC}"
