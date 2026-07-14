#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能盯盘工作流系统 - 主控脚本
功能：每日自动盯盘、异动提醒、AI预判、买卖点信号、仓位建议
作者：WorkBuddy
"""

import json
import time
import datetime
import os
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from enum import Enum
import threading
import schedule

# ============================================================
# 配置区域 - 用户可自定义
# ============================================================

class Config:
    """用户配置"""
    # 消息推送渠道 (可多选: wecom/dingtalk/feishu/email)
    NOTIFY_CHANNELS = ["wecom"]  # 默认企业微信，可扩展
    
    # 盯盘时间配置
    MARKET_OPEN = "09:30"
    MARKET_CLOSE = "15:00"
    PRE_MARKET_START = "09:15"  # 集合竞价开始
    
    # 监控频率（秒）
    MONITOR_INTERVAL = 30  # 实时监控间隔
    
    # 异动阈值
    PRICE_CHANGE_ALERT = 3.0      # 价格异动 ±3%
    VOLUME_SPIKE_ALERT = 2.0      # 成交量异动 2倍均值
    POSITION_CHANGE_ALERT = 5.0     # 仓位偏离 ±5%
    
    # 买卖点策略参数
    STOP_LOSS_PCT = -8.0          # 止损线 -8%
    TAKE_PROFIT_PCT = 15.0        # 止盈线 +15%
    ADD_POSITION_DIP = -5.0       # 加仓点 -5%
    REDUCE_POSITION_RALLY = 8.0   # 减仓点 +8%
    
    # 仓位管理
    MAX_SINGLE_POSITION = 20.0    # 单标的最大仓位%
    MIN_SINGLE_POSITION = 3.0     # 单标的最小仓位%
    CASH_RESERVE = 10.0           # 现金储备%


# ============================================================
# 数据模型
# ============================================================

class SignalType(Enum):
    BUY = "买入"
    SELL = "卖出"
    HOLD = "持有"
    ADD = "加仓"
    REDUCE = "减仓"
    STOP_LOSS = "止损"
    TAKE_PROFIT = "止盈"
    WATCH = "关注"

class AlertLevel(Enum):
    INFO = "信息"
    WARNING = "警告"
    URGENT = "紧急"

@dataclass
class Position:
    """持仓数据"""
    name: str
    code: str
    position_pct: float      # 仓位占比
    market_value: float        # 市值
    float_profit_pct: float    # 浮动盈亏%
    daily_change_pct: float    # 当日涨跌%
    cost_price: float = 0.0    # 成本价（可选）
    
@dataclass
class MarketSignal:
    """交易信号"""
    code: str
    name: str
    signal: SignalType
    price: float
    reason: str
    confidence: int           # 置信度 1-10
    level: AlertLevel
    timestamp: str

@dataclass
class MarketAlert:
    """市场异动提醒"""
    code: str
    name: str
    alert_type: str
    message: str
    level: AlertLevel
    timestamp: str


# ============================================================
# 持仓数据（从截图识别）
# ============================================================

DEFAULT_POSITIONS = [
    Position("标普500ETF", "513500", 16.54, 204757.30, 6.02, -0.52),
    Position("日经225ETF", "513520", 15.79, 195468.00, 13.53, -2.83),
    Position("纳指科技ETF", "159509", 13.76, 170302.40, 1.99, -0.46),
    Position("炬光科技", "688167", 8.54, 105780.00, -19.96, -4.89),
    Position("半导体设备ETF", "159516", 5.41, 67037.50, 3.72, -4.21),
    Position("通信ETF", "515880", 5.28, 65386.80, -16.70, -4.96),
    Position("电网设备ETF", "159669", 4.84, 59896.80, -16.32, -5.07),
    Position("腾景科技", "688195", 4.75, 58780.00, -18.53, -6.00),
    Position("科创智能", "588930", 4.56, 56479.20, -2.92, -4.50),
    Position("亨通光电", "600487", 4.52, 56008.00, -23.25, -8.20),
    Position("集成电路ETF", "159546", 4.40, 54432.40, -4.11, -5.29),
    Position("科创材料", "588160", 4.39, 54400.40, -9.24, -5.97),
    Position("天孚通信", "300394", 4.19, 51862.00, -21.95, -2.51),
    Position("沪电股份", "002463", 3.02, 37398.00, -8.97, -3.69),
]


# ============================================================
# 数据获取模块（模拟接口，实际可接入真实API）
# ============================================================

class DataFetcher:
    """数据获取器"""
    
    def __init__(self):
        self.mock_data = {}
        
    def get_realtime_quote(self, code: str) -> Dict:
        """获取实时行情（模拟）"""
        # 实际接入：tushare/akshare/券商API
        import random
        base_price = 100.0
        change = random.uniform(-0.05, 0.05)
        return {
            "code": code,
            "price": base_price * (1 + change),
            "change_pct": change * 100,
            "volume": random.randint(100000, 1000000),
            "turnover": random.uniform(1000, 10000),
            "bid1": base_price * (1 + change - 0.001),
            "ask1": base_price * (1 + change + 0.001),
        }
    
    def get_daily_bars(self, code: str, days: int = 20) -> List[Dict]:
        """获取日K数据"""
        # 实际接入：tushare/akshare
        return []
    
    def get_chip_distribution(self, code: str) -> Dict:
        """获取筹码分布"""
        # 实际接入：需要Level2数据或估算
        return {
            "avg_cost": 0,
            "profit_ratio": 0,
            "concentration": 0,
        }
    
    def get_news_summary(self, keywords: List[str]) -> str:
        """获取AI科技简报摘要"""
        # 实际接入：新闻API + LLM总结
        return "【AI科技简报】今日科技板块整体承压，半导体、通信设备领跌..."


# ============================================================
# 分析引擎
# ============================================================

class AnalysisEngine:
    """分析引擎"""
    
    def __init__(self, config: Config):
        self.config = config
        self.data_fetcher = DataFetcher()
        
    def analyze_positions(self, positions: List[Position]) -> List[MarketSignal]:
        """分析持仓，生成交易信号"""
        signals = []
        
        for pos in positions:
            signal = self._analyze_single_position(pos)
            if signal:
                signals.append(signal)
                
        return signals
    
    def _analyze_single_position(self, pos: Position) -> Optional[MarketSignal]:
        """分析单个持仓"""
        # 止损检查
        if pos.float_profit_pct <= self.config.STOP_LOSS_PCT:
            return MarketSignal(
                code=pos.code,
                name=pos.name,
                signal=SignalType.STOP_LOSS,
                price=0,
                reason=f"浮动亏损达 {pos.float_profit_pct:.2f}%，触发止损线 {self.config.STOP_LOSS_PCT}%",
                confidence=8,
                level=AlertLevel.URGENT,
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        
        # 止盈检查
        if pos.float_profit_pct >= self.config.TAKE_PROFIT_PCT:
            return MarketSignal(
                code=pos.code,
                name=pos.name,
                signal=SignalType.TAKE_PROFIT,
                price=0,
                reason=f"浮动盈利达 {pos.float_profit_pct:.2f}%，触发止盈线 {self.config.TAKE_PROFIT_PCT}%",
                confidence=7,
                level=AlertLevel.WARNING,
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        
        # 深跌加仓信号
        if pos.float_profit_pct <= self.config.ADD_POSITION_DIP and pos.position_pct < self.config.MAX_SINGLE_POSITION:
            return MarketSignal(
                code=pos.code,
                name=pos.name,
                signal=SignalType.ADD,
                price=0,
                reason=f"深跌 {pos.float_profit_pct:.2f}%，可考虑分批加仓",
                confidence=6,
                level=AlertLevel.WARNING,
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
        
        # 仓位过重提醒
        if pos.position_pct > self.config.MAX_SINGLE_POSITION:
            return MarketSignal(
                code=pos.code,
                name=pos.name,
                signal=SignalType.REDUCE,
                price=0,
                reason=f"仓位占比 {pos.position_pct:.2f}% 超过上限 {self.config.MAX_SINGLE_POSITION}%",
                confidence=7,
                level=AlertLevel.WARNING,
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
            
        return None
    
    def detect_abnormal_movement(self, positions: List[Position]) -> List[MarketAlert]:
        """检测异动"""
        alerts = []
        
        for pos in positions:
            # 价格异动
            if abs(pos.daily_change_pct) >= self.config.PRICE_CHANGE_ALERT:
                alerts.append(MarketAlert(
                    code=pos.code,
                    name=pos.name,
                    alert_type="价格异动",
                    message=f"当日涨跌 {pos.daily_change_pct:+.2f}%，超过阈值 ±{self.config.PRICE_CHANGE_ALERT}%",
                    level=AlertLevel.URGENT if abs(pos.daily_change_pct) >= 5 else AlertLevel.WARNING,
                    timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))
        
        return alerts
    
    def generate_position_advice(self, positions: List[Position]) -> str:
        """生成仓位调整建议"""
        total_position = sum(p.position_pct for p in positions)
        
        advice = []
        advice.append(f"当前总仓位: {total_position:.2f}%")
        advice.append(f"现金储备: {100 - total_position:.2f}%")
        
        # 高亏损标的建议
        high_loss = [p for p in positions if p.float_profit_pct < -15]
        if high_loss:
            advice.append(f"\n⚠️ 深度亏损标的 ({len(high_loss)}只):")
            for p in high_loss:
                advice.append(f"  - {p.name}: 浮亏 {p.float_profit_pct:.2f}%")
        
        # 盈利标的建议
        profit = [p for p in positions if p.float_profit_pct > 10]
        if profit:
            advice.append(f"\n✅ 盈利标的 ({len(profit)}只):")
            for p in profit:
                advice.append(f"  - {p.name}: 浮盈 {p.float_profit_pct:.2f}%")
        
        return "\n".join(advice)


# ============================================================
# 通知模块
# ============================================================

class Notifier:
    """消息通知器"""
    
    def __init__(self, channels: List[str]):
        self.channels = channels
        
    def send_alert(self, alert: MarketAlert):
        """发送异动提醒"""
        message = self._format_alert(alert)
        self._dispatch(message, alert.level)
    
    def send_signal(self, signal: MarketSignal):
        """发送交易信号"""
        message = self._format_signal(signal)
        self._dispatch(message, signal.level)
    
    def send_daily_report(self, report: str):
        """发送日报"""
        self._dispatch(f"📊 每日盯盘报告\n{'='*40}\n{report}", AlertLevel.INFO)
    
    def send_premarket_analysis(self, analysis: str):
        """发送盘前分析"""
        self._dispatch(f"🌅 早盘预判\n{'='*40}\n{analysis}", AlertLevel.INFO)
    
    def _format_alert(self, alert: MarketAlert) -> str:
        emoji = {"信息": "ℹ️", "警告": "⚠️", "紧急": "🚨"}
        return f"{emoji.get(alert.level.value, '🔔')} [{alert.level.value}] {alert.name}\n类型: {alert.alert_type}\n{alert.message}\n时间: {alert.timestamp}"
    
    def _format_signal(self, signal: MarketSignal) -> str:
        emoji = {
            "买入": "🟢", "卖出": "🔴", "持有": "⚪",
            "加仓": "🟡", "减仓": "🟠", "止损": "🔴", "止盈": "🟢", "关注": "👀"
        }
        return f"{emoji.get(signal.signal.value, '🔔')} {signal.signal.value}信号 - {signal.name}\n置信度: {'⭐'*signal.confidence}\n原因: {signal.reason}\n时间: {signal.timestamp}"
    
    def _dispatch(self, message: str, level: AlertLevel):
        """分发到各渠道"""
        for channel in self.channels:
            if channel == "wecom":
                self._send_wecom(message, level)
            elif channel == "dingtalk":
                self._send_dingtalk(message, level)
            elif channel == "feishu":
                self._send_feishu(message, level)
            elif channel == "email":
                self._send_email(message, level)
        
        # 同时打印到控制台
        print(f"\n{'='*60}")
        print(message)
        print(f"{'='*60}\n")
    
    def _send_wecom(self, message: str, level: AlertLevel):
        """企业微信推送（需配置webhook）"""
        # webhook_url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=YOUR_KEY"
        # requests.post(webhook_url, json={"msgtype": "text", "text": {"content": message}})
        pass
    
    def _send_dingtalk(self, message: str, level: AlertLevel):
        """钉钉推送"""
        pass
    
    def _send_feishu(self, message: str, level: AlertLevel):
        """飞书推送"""
        pass
    
    def _send_email(self, message: str, level: AlertLevel):
        """邮件推送"""
        pass


# ============================================================
# 工作流调度器
# ============================================================

class TradingWorkflow:
    """交易工作流主控"""
    
    def __init__(self):
        self.config = Config()
        self.positions = DEFAULT_POSITIONS
        self.analyzer = AnalysisEngine(self.config)
        self.notifier = Notifier(self.config.NOTIFY_CHANNELS)
        self.is_running = False
        
    def start(self):
        """启动工作流"""
        self.is_running = True
        print("🚀 智能盯盘工作流已启动")
        print(f"📊 监控标的: {len(self.positions)} 只")
        print(f"⏰ 监控频率: 每 {self.config.MONITOR_INTERVAL} 秒")
        print(f"🎯 止损线: {self.config.STOP_LOSS_PCT}% | 止盈线: {self.config.TAKE_PROFIT_PCT}%")
        
        # 注册定时任务
        schedule.every().day.at("08:00").do(self.morning_analysis)
        schedule.every().day.at("09:15").do(self.premarket_tracking)
        schedule.every().day.at("09:30").do(self.market_open)
        schedule.every().day.at("11:30").do(self.midday_summary)
        schedule.every().day.at("13:00").do(self.afternoon_open)
        schedule.every().day.at("15:00").do(self.market_close)
        schedule.every().day.at("18:00").do(self.daily_report)
        
        # 实时监控
        self._run_monitoring()
    
    def morning_analysis(self):
        """早盘预判 - 基于AI科技简报"""
        print("\n🌅 执行早盘预判...")
        
        # 获取AI科技简报
        news = self.analyzer.data_fetcher.get_news_summary(
            ["半导体", "通信", "AI", "科技", "ETF"]
        )
        
        # 分析各标的预判
        analysis = []
        analysis.append("📰 今日科技简报:\n" + news)
        analysis.append("\n🔮 标的走势预判:")
        
        for pos in self.positions:
            trend = self._predict_trend(pos)
            analysis.append(f"  {pos.name}: {trend}")
        
        report = "\n".join(analysis)
        self.notifier.send_premarket_analysis(report)
        return report
    
    def _predict_trend(self, pos: Position) -> str:
        """简单趋势预判（实际可接入LLM）"""
        if pos.float_profit_pct < -15:
            return "⚠️ 弱势，关注反弹机会"
        elif pos.float_profit_pct > 10:
            return "✅ 强势，关注止盈"
        elif pos.daily_change_pct < -3:
            return "📉 承压，谨慎观望"
        else:
            return "➡️ 震荡，持有观察"
    
    def premarket_tracking(self):
        """集合竞价跟踪"""
        print("\n📈 集合竞价跟踪...")
        alerts = []
        
        for pos in self.positions:
            quote = self.analyzer.data_fetcher.get_realtime_quote(pos.code)
            change = quote["change_pct"]
            
            if abs(change) >= 2:  # 集合竞价异动阈值
                alerts.append(MarketAlert(
                    code=pos.code,
                    name=pos.name,
                    alert_type="集合竞价异动",
                    message=f"竞价涨跌幅 {change:+.2f}%",
                    level=AlertLevel.WARNING if abs(change) < 5 else AlertLevel.URGENT,
                    timestamp=datetime.datetime.now().strftime("%H:%M:%S")
                ))
        
        for alert in alerts:
            self.notifier.send_alert(alert)
        
        return alerts
    
    def market_open(self):
        """开盘监控"""
        print("\n🔔 市场开盘，启动实时监控...")
        self.notifier.send_daily_report("市场已开盘，实时监控已启动")
    
    def midday_summary(self):
        """午间总结"""
        print("\n📝 午间总结...")
        self._generate_summary("午间")
    
    def afternoon_open(self):
        """下午开盘"""
        print("\n🔔 下午开盘...")
    
    def market_close(self):
        """收盘总结"""
        print("\n📊 收盘总结...")
        self._generate_summary("收盘")
    
    def daily_report(self):
        """每日报告"""
        print("\n📋 生成每日报告...")
        report = self._generate_daily_report()
        self.notifier.send_daily_report(report)
        return report
    
    def _generate_summary(self, period: str):
        """生成时段总结"""
        signals = self.analyzer.analyze_positions(self.positions)
        alerts = self.analyzer.detect_abnormal_movement(self.positions)
        
        summary = [f"📊 {period}总结 ({datetime.datetime.now().strftime('%H:%M')})"]
        summary.append(f"异动提醒: {len(alerts)} 条")
        summary.append(f"交易信号: {len(signals)} 条")
        
        if signals:
            summary.append("\n🎯 交易信号:")
            for s in signals:
                summary.append(f"  {s.signal.value}: {s.name} - {s.reason}")
        
        report = "\n".join(summary)
        self.notifier.send_daily_report(report)
        return report
    
    def _generate_daily_report(self) -> str:
        """生成完整日报"""
        report = []
        report.append(f"📅 日期: {datetime.datetime.now().strftime('%Y-%m-%d')}")
        report.append(f"📊 持仓标的: {len(self.positions)} 只")
        
        # 盈亏统计
        total_profit = sum(p.float_profit_pct * p.position_pct / 100 for p in self.positions)
        report.append(f"💰 加权盈亏: {total_profit:.2f}%")
        
        # 仓位建议
        advice = self.analyzer.generate_position_advice(self.positions)
        report.append(f"\n{advice}")
        
        # 关注列表
        watch_list = [p for p in self.positions if p.float_profit_pct < -10 or p.float_profit_pct > 10]
        if watch_list:
            report.append(f"\n👀 重点关注 ({len(watch_list)}只):")
            for p in watch_list:
                report.append(f"  {p.name}: {p.float_profit_pct:+.2f}%")
        
        return "\n".join(report)
    
    def _run_monitoring(self):
        """实时监控循环"""
        while self.is_running:
            try:
                # 检查交易信号
                signals = self.analyzer.analyze_positions(self.positions)
                for signal in signals:
                    self.notifier.send_signal(signal)
                
                # 检查异动
                alerts = self.analyzer.detect_abnormal_movement(self.positions)
                for alert in alerts:
                    self.notifier.send_alert(alert)
                
                # 运行定时任务
                schedule.run_pending()
                
                time.sleep(self.config.MONITOR_INTERVAL)
                
            except KeyboardInterrupt:
                print("\n🛑 工作流已停止")
                self.is_running = False
                break
            except Exception as e:
                print(f"❌ 监控异常: {e}")
                time.sleep(60)


# ============================================================
# 筹码分析模块
# ============================================================

class ChipAnalyzer:
    """筹码分析器"""
    
    def __init__(self):
        self.data_fetcher = DataFetcher()
    
    def analyze_chip_change(self, code: str, name: str) -> str:
        """分析筹码变化"""
        chip = self.data_fetcher.get_chip_distribution(code)
        
        analysis = []
        analysis.append(f"📊 {name} 筹码分析")
        analysis.append(f"平均成本: {chip.get('avg_cost', 'N/A')}")
        analysis.append(f"获利比例: {chip.get('profit_ratio', 'N/A')}%")
        analysis.append(f"筹码集中度: {chip.get('concentration', 'N/A')}")
        
        # 筹码变化判断
        if chip.get('concentration', 0) > 70:
            analysis.append("⚠️ 筹码高度集中，注意主力动向")
        elif chip.get('profit_ratio', 0) < 20:
            analysis.append("📉 套牢盘较多，上方压力大")
        else:
            analysis.append("➡️ 筹码分布正常")
        
        return "\n".join(analysis)


# ============================================================
# 主入口
# ============================================================

def main():
    """主函数"""
    print("=" * 60)
    print("   智能盯盘工作流系统 v1.0")
    print("   支持：实时监控 | 异动提醒 | AI预判 | 买卖点信号")
    print("=" * 60)
    
    workflow = TradingWorkflow()
    
    # 测试模式：直接运行一次分析
    print("\n🧪 测试模式 - 运行完整分析...")
    
    # 1. 早盘预判
    workflow.morning_analysis()
    
    # 2. 持仓分析
    print("\n📊 持仓分析:")
    signals = workflow.analyzer.analyze_positions(workflow.positions)
    for s in signals:
        workflow.notifier.send_signal(s)
    
    if not signals:
        print("  当前无紧急交易信号，持仓正常")
    
    # 3. 异动检测
    print("\n🔔 异动检测:")
    alerts = workflow.analyzer.detect_abnormal_movement(workflow.positions)
    for a in alerts:
        workflow.notifier.send_alert(a)
    
    if not alerts:
        print("  当前无异常异动")
    
    # 4. 仓位建议
    print("\n💡 仓位建议:")
    advice = workflow.analyzer.generate_position_advice(workflow.positions)
    print(advice)
    
    # 5. 日报
    print("\n📋 每日报告:")
    report = workflow.daily_report()
    
    print("\n" + "=" * 60)
    print("✅ 测试分析完成")
    print("💡 提示: 配置Webhook后可启用实时消息推送")
    print("   配置方法: 修改 Config.NOTIFY_CHANNELS 和对应推送密钥")
    print("=" * 60)
    
    # 启动实时监控（可选）
    # workflow.start()

if __name__ == "__main__":
    main()
