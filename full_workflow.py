#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整盯盘工作流 - 全天候定时任务版
包含：早盘预判 → 集合竞价 → 盘中监控 → 午间总结 → 收盘总结 → 完整日报

用法: python3 full_workflow.py
      python3 full_workflow.py --once   # 只跑一次（测试用）
"""

import json
import time
import datetime
import os
import sys
from typing import List, Dict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ['SKIP_AKSHARE'] = '1'

from trading_monitor_v3 import (
    Config, Position, DEFAULT_POSITIONS,
    EnhancedAnalyzer, WeChatPusher, LiteTechnicalAnalyzer
)
from ai_analyzer import AIAnalyzer

# ============================================================
# 完整工作流
# ============================================================

class FullWorkflow:
    """完整盯盘工作流 - 含所有时间节点"""
    
    def __init__(self):
        self.positions = DEFAULT_POSITIONS
        self.analyzer = EnhancedAnalyzer()
        self.wechat = WeChatPusher()
        self.data_source = self.analyzer.data_source
        self.ai = AIAnalyzer()
        
        # 日报数据积累
        self.today_alerts = []
        self.today_signals = []
        self.today_rounds = 0
        
        # 定时任务标记
        self.morning_done = False
        self.premarket_done = False
        self.midday_done = False
        self.closing_done = False
        self.daily_done = False
    
    def run(self):
        """主循环 - 全天候运行"""
        print("=" * 60)
        print("   智能盯盘工作流 v3.1 - 全时程版")
        print(f"   ETF: 8只 | 个股: 6只 | 止损: -20%/-30%")
        print("=" * 60)
        
        self._morning_analysis()  # 启动即跑早盘
        
        while True:
            try:
                now = datetime.datetime.now()
                weekday = now.weekday()  # 0=周一, 6=周日
                time_str = now.strftime("%H:%M")
                
                # 周末休市
                if weekday >= 5:
                    print(f"\n📅 {now.strftime('%Y-%m-%d')} 周末休市，跳过")
                    time.sleep(3600)
                    continue
                
                # ===== 时间节点判断 =====
                
                # 盘前：集合竞价 (09:15-09:25)
                if "09:15" <= time_str <= "09:25" and not self.premarket_done:
                    self._premarket_tracking()
                    self.premarket_done = True
                
                # 盘中监控 (09:30-11:30, 13:00-15:00)
                is_trading = ("09:30" <= time_str <= "11:30") or ("13:00" <= time_str <= "15:00")
                
                # 午间总结 (11:30-13:00)
                if "11:30" <= time_str <= "13:00" and not self.midday_done:
                    self._midday_summary()
                    self.midday_done = True
                
                # 收盘总结 (15:00-15:30)
                if "15:00" <= time_str <= "15:30" and not self.closing_done:
                    self._closing_summary()
                    self.closing_done = True
                
                # 完整日报 (18:00-19:00)
                if "18:00" <= time_str <= "19:00" and not self.daily_done:
                    self._daily_full_report()
                    self.daily_done = True
                
                # 重置次日标记 (凌晨)
                if time_str == "00:00":
                    self._reset_daily()
                
                # ===== 盘中实时监控 =====
                if is_trading:
                    self._trading_scan()
                    sleep_time = 30
                else:
                    # 非交易时间降低频率
                    sleep_time = 60
                
                print(f"\n⏳ [{time_str}] 等待 {sleep_time}秒...")
                time.sleep(sleep_time)
                
            except KeyboardInterrupt:
                print("\n🛑 工作流已停止")
                break
            except Exception as e:
                print(f"❌ 异常: {e}")
                time.sleep(60)
    
    # ============ 1. 早盘预判 (08:00-09:15) ============
    def _morning_analysis(self):
        """早盘预判 - AI简报 + 走势预测"""
        now = datetime.datetime.now()
        print(f"\n{'='*60}")
        print(f"  🌅 早盘预判 [{now.strftime('%H:%M')}]")
        print(f"{'='*60}")
        
        # AI 简报
        positions_dict = [{"name": p.name, "code": p.code} for p in self.positions]
        report = self.ai.generate_premarket_report(positions_dict)
        print(report)
        
        # 推送
        self.wechat.push("🌅 早盘预判", report, "info")
        self.morning_done = True
    
    # ============ 2. 集合竞价 (09:15-09:25) ============
    def _premarket_tracking(self):
        """集合竞价跟踪"""
        print(f"\n{'='*60}")
        print(f"  📈 集合竞价跟踪 [{datetime.datetime.now().strftime('%H:%M')}]")
        print(f"{'='*60}")
        
        # 获取行情
        quotes = self.data_source.get_all_quotes(self.positions)
        self._update_positions(quotes)
        
        alerts = []
        for pos in self.positions:
            if abs(pos.daily_change_pct) >= 2.0:
                level = "urgent" if abs(pos.daily_change_pct) >= 5 else "warning"
                alerts.append({
                    "name": pos.name, "code": pos.code,
                    "change": pos.daily_change_pct, "level": level
                })
        
        if alerts:
            content = "📈 集合竞价异动:\n"
            for a in alerts:
                emoji = "🚨" if a['level'] == 'urgent' else "⚠️"
                content += f"  {emoji} {a['name']}: {a['change']:+.2f}%\n"
            
            print(content)
            self.wechat.push("📈 集合竞���异动", content, "warning")
        else:
            msg = "✅ 集合竞价正常，无异常异动"
            print(msg)
    
    # ============ 3. 盘中扫描 ============
    def _trading_scan(self):
        """盘中实时扫描"""
        self.today_rounds += 1
        
        quotes = self.data_source.get_all_quotes(self.positions)
        self._update_positions(quotes)
        
        # 信号
        signals = self.analyzer.analyze_positions(self.positions)
        urgent_signals = [s for s in signals if s['level'] == 'urgent']
        
        # 异动
        alerts = self.analyzer.detect_alerts(self.positions)
        urgent_alerts = [a for a in alerts if a['level'] == 'urgent']
        
        # 只在新异动/信号时推送
        if urgent_signals or urgent_alerts:
            print(f"\n⚠️ [{datetime.datetime.now().strftime('%H:%M')}] 紧急信号:")
            
            for s in urgent_signals:
                title = f"🔴 {s['signal']}信号 - {s['name']}"
                content = f"{s['reason']}"
                print(f"  {title}")
                self.wechat.push(title, content, "urgent")
                self.today_signals.append(s)
            
            for a in urgent_alerts:
                title = f"🚨 {a['name']} 异动"
                content = f"{a['message']}"
                print(f"  {title}")
                self.wechat.push(title, content, "urgent")
                self.today_alerts.append(a)
        
        # 每5分钟打印一次摘要
        if self.today_rounds % 10 == 0:
            weighted = sum(p.float_profit_pct * p.position_pct/100 for p in self.positions)
            print(f"\n📊 [{datetime.datetime.now().strftime('%H:%M')}] "
                  f"第{self.today_rounds}轮 | 加权盈亏: {weighted:.2f}% | "
                  f"信号: {len(signals)} | 异动: {len(alerts)}")
    
    # ============ 4. 午间总结 (11:30) ============
    def _midday_summary(self):
        """午间总结"""
        print(f"\n{'='*60}")
        print(f"  📝 午间总结 [{datetime.datetime.now().strftime('%H:%M')}]")
        print(f"{'='*60}")
        
        content = self._build_summary("午间")
        print(content)
        self.wechat.push("📝 午间盯盘总结", content, "info")
    
    # ============ 5. 收盘总结 (15:00) ============
    def _closing_summary(self):
        """收盘总结"""
        print(f"\n{'='*60}")
        print(f"  📊 收盘总结 [{datetime.datetime.now().strftime('%H:%M')}]")
        print(f"{'='*60}")
        
        content = self._build_summary("收盘")
        print(content)
        self.wechat.push("📊 收盘盯盘总结", content, "info")
    
    # ============ 6. 完整日报 (18:00) ============
    def _daily_full_report(self):
        """完整日报"""
        print(f"\n{'='*60}")
        print(f"  📋 完整日报 [{datetime.datetime.now().strftime('%H:%M')}]")
        print(f"{'='*60}")
        
        content = self._build_full_daily_report()
        print(content)
        self.wechat.push("📋 每日完整盯盘报告", content, "info")
    
    # ============ 工具方法 ============
    
    def _update_positions(self, quotes):
        if not quotes:
            return
        for pos in self.positions:
            q = quotes.get(pos.code)
            if q:
                pos.daily_change_pct = q.get('change_pct', pos.daily_change_pct)
    
    def _build_summary(self, period: str) -> str:
        """构建时段总结"""
        weighted = sum(p.float_profit_pct * p.position_pct/100 for p in self.positions)
        signals = self.analyzer.analyze_positions(self.positions)
        alerts = self.analyzer.detect_alerts(self.positions)
        
        lines = [
            f"📅 {datetime.datetime.now().strftime('%Y-%m-%d')} {period}总结",
            f"━━━━━━━━━━━━━━━━",
            f"📊 持仓: {len(self.positions)}只 | 加权盈亏: {weighted:.2f}%",
            f"🔔 今日异动: {len(alerts)}条 | 交易信号: {len(signals)}条",
            f"━━━━━━━━━━━━━━━━",
        ]
        
        # 涨跌榜
        sorted_pos = sorted(self.positions, key=lambda p: p.daily_change_pct)
        lines.append(f"\n📈 涨幅前3:")
        for p in sorted_pos[-3:]:
            lines.append(f"  🟢 {p.name}: {p.daily_change_pct:+.2f}%")
        lines.append(f"\n📉 跌幅前3:")
        for p in sorted_pos[:3]:
            lines.append(f"  🔴 {p.name}: {p.daily_change_pct:+.2f}%")
        
        # 信号
        if signals:
            lines.append(f"\n🎯 当前信号 ({len(signals)}条):")
            for s in signals:
                lines.append(f"  {s['signal']}: {s['name']} - {s['reason']}")
        
        # 技术面
        lines.append(f"\n📈 技术面:")
        watch = [p for p in self.positions if abs(p.float_profit_pct) > 15]
        for pos in watch[:5]:
            try:
                klines = self.data_source.get_daily_kline(pos.code, 30)
                if klines and len(klines) >= 20:
                    result = LiteTechnicalAnalyzer.analyze(klines)
                    t = {"多头": "🟢", "空头": "🔴", "震荡": "⚪"}.get(result['trend'], '❓')
                    lines.append(f"  {t} {pos.name}: {result['trend']} RSI{result['rsi']}")
                    for s in result.get('signals', []):
                        lines.append(f"    → {s['type']}: {s['desc']}")
            except:
                pass
        
        return "\n".join(lines)
    
    def _build_full_daily_report(self) -> str:
        """构建完整日报"""
        weighted = sum(p.float_profit_pct * p.position_pct/100 for p in self.positions)
        
        lines = [
            f"📋 每日完整盯盘报告",
            f"📅 {datetime.datetime.now().strftime('%Y-%m-%d')}",
            f"━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            f"📊 持仓概况",
            f"  标的: {len(self.positions)}只 (ETF 8 + 个股 6)",
            f"  加权盈亏: {weighted:.2f}%",
            f"  总仓位: 100%",
            "",
            f"🔔 今日异动: {len(self.today_alerts)}条",
            f"🎯 交易信号: {len(self.today_signals)}条",
            f"🔄 扫描轮次: {self.today_rounds}轮",
            "",
            f"━━━━━━━━━━━━━━━━━━━━━━━━",
            "",
            f"📈 持仓明细:",
        ]
        
        for pos in self.positions:
            emoji = "🔴" if pos.float_profit_pct < -15 else ("🟢" if pos.float_profit_pct > 10 else "⚪")
            kind = "ETF" if pos.is_etf else "个股"
            lines.append(f"  {emoji} {pos.name}({kind}) | 仓位{pos.position_pct:.1f}% | 浮{pos.float_profit_pct:+.2f}%")
        
        # 仓位建议
        lines.append(f"\n💡 仓位建议:")
        summary = self.analyzer.get_position_summary(self.positions)
        lines.append(summary)
        
        lines.append(f"\n━━━━━━━━━━━━━━━━━━━━━━━━")
        lines.append(f"⚠️ 以上为系统分析，最终决策由你拍板")
        
        return "\n".join(lines)
    
    def _reset_daily(self):
        """重置每日状态"""
        self.today_alerts = []
        self.today_signals = []
        self.today_rounds = 0
        self.morning_done = False
        self.premarket_done = False
        self.midday_done = False
        self.closing_done = False
        self.daily_done = False
        print("\n🔄 新交易日，状态已重置")


# ============================================================
# 主入口
# ============================================================

def main():
    import argparse
    parser = argparse.ArgumentParser(description="完整盯盘工作流")
    parser.add_argument("--once", action="store_true", help="只跑一次完整流程")
    args = parser.parse_args()
    
    wf = FullWorkflow()
    
    if args.once:
        print("🧪 单次测试模式\n")
        
        # 早盘预判
        wf._morning_analysis()
        
        # 模拟盘中扫描
        print(f"\n--- 模拟盘中扫描 ---")
        wf._trading_scan()
        
        # 午间总结
        wf._midday_summary()
        
        # 收盘总结
        wf._closing_summary()
        
        # 完整日报
        wf._daily_full_report()
        
        print(f"\n✅ 全流程测试完成")
        return
    
    # 全时程运行
    wf.run()


if __name__ == "__main__":
    main()
