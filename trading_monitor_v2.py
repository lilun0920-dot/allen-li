#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增强版主控程序 - 集成所有模块
"""

import json
import time
import datetime
import os
import sys
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum

# 导入各模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data_source import EastmoneyDataSource, get_data_source
from technical_analysis import TechnicalAnalyzer, analyze_stock
from ai_analyzer import AIAnalyzer

# ============================================================
# 配置
# ============================================================

class Config:
    NOTIFY_CHANNELS = ["console"]  # console/wecom/dingtalk/feishu/email
    
    # 阈值
    PRICE_CHANGE_ALERT = 3.0
    STOP_LOSS_PCT = -8.0
    TAKE_PROFIT_PCT = 15.0
    ADD_POSITION_DIP = -5.0
    MAX_SINGLE_POSITION = 20.0
    
    # 监控
    MONITOR_INTERVAL = 30

@dataclass
class Position:
    name: str
    code: str
    position_pct: float
    market_value: float
    float_profit_pct: float
    daily_change_pct: float

# 持仓数据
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
# 通知器
# ============================================================

class Notifier:
    def __init__(self, channels):
        self.channels = channels
    
    def send(self, title: str, content: str, level: str = "info"):
        emoji = {"info": "ℹ️", "warning": "⚠️", "urgent": "🚨", "success": "✅"}
        e = emoji.get(level, "🔔")
        
        msg = f"\n{'='*60}\n{e} {title}\n{'='*60}\n{content}\n{'='*60}\n"
        print(msg)
        
        # TODO: 接入企业微信/钉钉/飞书
        # 需要配置webhook后取消注释
        # self._send_wecom(msg)

# ============================================================
# 分析引擎
# ============================================================

class EnhancedAnalyzer:
    def __init__(self, config: Config):
        self.config = config
        self.data_source = EastmoneyDataSource()
        self.ai_analyzer = AIAnalyzer()
    
    def analyze_positions(self, positions: List[Position]) -> List[Dict]:
        signals = []
        for pos in positions:
            signal = self._analyze_single(pos)
            if signal:
                signals.append(signal)
        return signals
    
    def _analyze_single(self, pos: Position) -> Optional[Dict]:
        # 止损
        if pos.float_profit_pct <= self.config.STOP_LOSS_PCT:
            return {
                "code": pos.code, "name": pos.name,
                "signal": "止损", "level": "urgent",
                "reason": f"浮亏 {pos.float_profit_pct:.2f}% 触发止损线 {self.config.STOP_LOSS_PCT}%",
                "confidence": 9
            }
        # 止盈
        if pos.float_profit_pct >= self.config.TAKE_PROFIT_PCT:
            return {
                "code": pos.code, "name": pos.name,
                "signal": "止盈", "level": "warning",
                "reason": f"浮盈 {pos.float_profit_pct:.2f}% 触发止盈线 {self.config.TAKE_PROFIT_PCT}%",
                "confidence": 8
            }
        # 深跌加仓
        if pos.float_profit_pct <= self.config.ADD_POSITION_DIP:
            return {
                "code": pos.code, "name": pos.name,
                "signal": "加仓", "level": "warning",
                "reason": f"深跌 {pos.float_profit_pct:.2f}%，可考虑分批加仓",
                "confidence": 6
            }
        return None
    
    def detect_alerts(self, positions: List[Position]) -> List[Dict]:
        alerts = []
        for pos in positions:
            if abs(pos.daily_change_pct) >= self.config.PRICE_CHANGE_ALERT:
                alerts.append({
                    "code": pos.code, "name": pos.name,
                    "type": "价格异动",
                    "message": f"当日 {pos.daily_change_pct:+.2f}%",
                    "level": "urgent" if abs(pos.daily_change_pct) >= 5 else "warning"
                })
        return alerts
    
    def get_position_advice(self, positions: List[Position]) -> str:
        total = sum(p.position_pct for p in positions)
        high_loss = [p for p in positions if p.float_profit_pct < -15]
        profit = [p for p in positions if p.float_profit_pct > 10]
        
        lines = [f"总仓位: {total:.1f}% | 现金: {100-total:.1f}%"]
        
        if high_loss:
            lines.append(f"\n⚠️ 深度亏损({len(high_loss)}只):")
            for p in high_loss:
                lines.append(f"  {p.name}: {p.float_profit_pct:.2f}%")
        
        if profit:
            lines.append(f"\n✅ 盈利({len(profit)}只):")
            for p in profit:
                lines.append(f"  {p.name}: {p.float_profit_pct:.2f}%")
        
        # 仓位建议
        lines.append("\n💡 建议:")
        if total > 95:
            lines.append("  仓位过重，建议保留10%现金应对波动")
        if len(high_loss) >= 5:
            lines.append("  多只个股深跌，建议审视持仓集中度")
        
        return "\n".join(lines)
    
    def get_technical_analysis(self, code: str, name: str) -> str:
        """获取技术分析"""
        try:
            klines = self.data_source.get_daily_kline(code, 30)
            if klines and len(klines) >= 20:
                return analyze_stock(code, name, klines)
        except Exception as e:
            pass
        return f"{name}: 技术数据获取失败"

# ============================================================
# 工作流
# ============================================================

class EnhancedWorkflow:
    def __init__(self):
        self.config = Config()
        self.positions = DEFAULT_POSITIONS
        self.analyzer = EnhancedAnalyzer(self.config)
        self.notifier = Notifier(self.config.NOTIFY_CHANNELS)
    
    def run_full_analysis(self):
        """运行完整分析"""
        print("=" * 60)
        print("   智能盯盘工作流 v2.0")
        print("   集成：AI预判 | 技术分析 | 异动监控 | 仓位管理")
        print("=" * 60)
        
        # 1. AI盘前分析
        self._ai_premarket()
        
        # 2. 持仓信号分析
        self._position_signals()
        
        # 3. 异动检测
        self._abnormal_detection()
        
        # 4. 技术分析（尝试获取实时数据）
        self._technical_analysis()
        
        # 5. 仓位建议
        self._position_advice()
        
        # 6. 日报
        self._daily_report()
        
        print("\n" + "=" * 60)
        print("✅ 分析完成")
        print("💡 配置Webhook后可启用消息推送")
        print("=" * 60)
    
    def _ai_premarket(self):
        """AI盘前分析"""
        print("\n🌅 AI盘前分析...")
        positions_dict = [{"name": p.name, "code": p.code} for p in self.positions]
        report = self.analyzer.ai_analyzer.generate_premarket_report(positions_dict)
        self.notifier.send("早盘预判", report, "info")
    
    def _position_signals(self):
        """持仓信号"""
        print("\n📊 持仓信号分析...")
        signals = self.analyzer.analyze_positions(self.positions)
        
        if signals:
            for s in signals:
                emoji = {"止损": "🔴", "止盈": "🟢", "加仓": "🟡", "减仓": "🟠"}
                self.notifier.send(
                    f"{emoji.get(s['signal'], '🔔')} {s['signal']}信号 - {s['name']}",
                    f"置信度: {'⭐'*s['confidence']}\n原因: {s['reason']}",
                    s['level']
                )
        else:
            print("  ✅ 当前无紧急交易信号")
    
    def _abnormal_detection(self):
        """异动检测"""
        print("\n🔔 异动检测...")
        alerts = self.analyzer.detect_alerts(self.positions)
        
        if alerts:
            for a in alerts:
                self.notifier.send(
                    f"{'🚨' if a['level']=='urgent' else '⚠️'} {a['name']} - {a['type']}",
                    a['message'],
                    a['level']
                )
        else:
            print("  ✅ 当前无异常异动")
    
    def _technical_analysis(self):
        """技术分析"""
        print("\n📈 技术分析（尝试获取实时数据）...")
        # 对重点标的进行技术分析
        watch_list = [p for p in self.positions if abs(p.float_profit_pct) > 10]
        
        for pos in watch_list[:3]:  # 只分析前3只
            analysis = self.analyzer.get_technical_analysis(pos.code, pos.name)
            print(analysis)
            print()
    
    def _position_advice(self):
        """仓位建议"""
        print("\n💡 仓位建议...")
        advice = self.analyzer.get_position_advice(self.positions)
        self.notifier.send("仓位分析", advice, "info")
    
    def _daily_report(self):
        """日报"""
        print("\n📋 生成日报...")
        total_profit = sum(p.float_profit_pct * p.position_pct / 100 for p in self.positions)
        watch = [p for p in self.positions if abs(p.float_profit_pct) > 10]
        
        report = []
        report.append(f"📅 {datetime.datetime.now().strftime('%Y-%m-%d')}")
        report.append(f"📊 持仓: {len(self.positions)}只 | 加权盈亏: {total_profit:.2f}%")
        
        if watch:
            report.append(f"\n👀 重点关注({len(watch)}只):")
            for p in watch:
                report.append(f"  {p.name}: {p.float_profit_pct:+.2f}%")
        
        self.notifier.send("每日报告", "\n".join(report), "info")


# ============================================================
# 主入口
# ============================================================

def main():
    workflow = EnhancedWorkflow()
    workflow.run_full_analysis()

if __name__ == "__main__":
    main()
