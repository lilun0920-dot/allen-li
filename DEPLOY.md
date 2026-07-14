# 智能盯盘工作流 v3.1 — 本地部署指南

## 一、前置要求

| 项目 | 要求 |
|------|------|
| 操作系统 | macOS / Ubuntu / CentOS / Debian / Windows WSL |
| Python | 3.9+ |
| 网络 | 能访问东方财富 / akshare（国内网络即可） |
| 微信 | 企业微信群机器人已配置（webhook key 已写入代码） |

## 二、下载代码

### 方式一：直接下载（推荐）

从当前沙箱下载 `trading_workflow_v3.tar.gz`（88KB），上传到你本地机器任意目录。

### 方式二：Git 克隆（如有仓库）

```bash
git clone <仓库地址>
cd trading_workflow
```

## 三、安装依赖

```bash
cd trading_workflow

# 安装 Python 依赖
pip3 install requests schedule

# 安装 akshare（可选，用于更稳定的行情）
pip3 install akshare
```

> 如果 `akshare` 安装失败，系统会自动降级到东方财富直连，不影响使用。

## 四、验证配置

你的企业微信 webhook 已经写入代码，无需再改。直接验证：

```bash
python3 -c "
from trading_monitor_v3 import WeChatPusher
w = WeChatPusher()
print('通道:', w.channels)
w.push('✅ 盯盘系统测试', '本地部署成功，盯盘系统已接入企业微信群', 'info')
"
```

如果企业微信群收到消息，说明配置正确。

## 五、启动盯盘

### 方式 A：前台运行（调试用）

```bash
python3 full_workflow.py
```

- 实时显示所有输出
- 按 `Ctrl+C` 停止
- 适合第一次运行观察是否正常

### 方式 B：后台运行（日常使用）

```bash
nohup python3 -u full_workflow.py > logs/workflow.log 2>&1 &
echo $! > monitor.pid
```

- 后台持续运行
- 日志写入 `logs/workflow.log`
- 查看日志：`tail -f logs/workflow.log`
- 停止：`kill $(cat monitor.pid)`

### 方式 C：开机自启（推荐）

#### macOS

```bash
# 1. 复制 plist 到 LaunchAgents
cp com.trading.monitor.plist ~/Library/LaunchAgents/

# 2. 加载
launchctl load ~/Library/LaunchAgents/com.trading.monitor.plist

# 3. 验证
launchctl list | grep trading
```

#### Linux (systemd)

```bash
# 1. 复制服务文件
sudo cp trading-monitor.service /etc/systemd/system/

# 2. 重载并启用
sudo systemctl daemon-reload
sudo systemctl enable trading-monitor
sudo systemctl start trading-monitor

# 3. 查看状态
sudo systemctl status trading-monitor
sudo journalctl -u trading-monitor -f
```

## 六、工作流时间表

启动后自动按时间触发：

| 时间 | 任务 | 推送到企微 |
|------|------|:--:|
| 08:00 | 🌅 早盘预判（AI简报 + 走势预测） | ✅ |
| 09:15 | 📈 集合竞价异动跟踪 | ✅ |
| 09:30-11:30 | 📊 盘中实时监控（30秒/轮） | 紧急信号时 |
| 11:30 | 📝 午间总结 | ✅ |
| 13:00-15:00 | 📊 盘中实时监控（30秒/轮） | 紧急信号时 |
| 15:00 | 📊 收盘总结 | ✅ |
| 18:00 | 📋 完整日报 | ✅ |

## 七、文件说明

```
trading_workflow/
├── full_workflow.py          # ⭐ 主程序（全时程工作流）
├── trading_monitor_v3.py     # 核心分析引擎
├── quote_server.py           # 行情缓存服务器（可选）
├── ai_analyzer.py            # AI新闻分析
├── technical_analysis.py     # 技术指标（MACD/RSI/布林带）
├── data_source.py            # 行情数据源
├── gen_test_data.py          # 生成测试数据
├── deploy.sh                 # 一键部署脚本
├── start_v3.sh               # 管理脚本
├── config_v3.ini             # 配置参考
├── data/                     # 行情缓存目录
│   ├── quotes_cache.json     # 实时行情缓存
│   └── klines/               # K线数据缓存
└── logs/                     # 日志目录
    └── full_workflow.log     # 运行日志
```

## 八、常见问题

**Q: 行情数据从哪里来？**

A: 三层降级：本地缓存 → akshare → 东方财富直连。本地网络正常时自动获取真实行情。

**Q: 微信推送没收到？**

A: 检查 webhook key 是否正确。企业微信群设置 → 群机器人 → 查看 webhook URL。

**Q: 能改止损线吗？**

A: 编辑 `trading_monitor_v3.py` 顶部的 `Config` 类：
- `ETF_STOP_LOSS_PCT = -20.0`
- `STOCK_STOP_LOSS_PCT = -30.0`

**Q: 周末会运行吗？**

A: 自动识别周末休市，跳过监控，周一自动恢复。

**Q: 怎么添加/删除标的？**

A: 编辑 `trading_monitor_v3.py` 中的 `DEFAULT_POSITIONS` 列表，按格式添加即可。

## 九、快速验证清单

```bash
# 1. 测试分析
python3 full_workflow.py --once

# 2. 测试微信推送
python3 -c "from trading_monitor_v3 import WeChatPusher; WeChatPusher().push('测试','内容','info')"

# 3. 启动全时程
python3 full_workflow.py

# 4. 查看日志
tail -f logs/full_workflow.log
```

---

*版本: v3.1 | 生成时间: 2026-07-14*
