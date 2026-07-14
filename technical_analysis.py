#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
技术指标分析模块
支持：均线、MACD、RSI、KDJ、布林带等
"""

import numpy as np
from typing import List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum

class Trend(Enum):
    BULLISH = "多头"
    BEARISH = "空头"
    NEUTRAL = "震荡"

@dataclass
class TechnicalSignal:
    """技术信号"""
    indicator: str      # 指标名称
    signal: str         # 信号类型
    strength: int       # 强度 1-10
    description: str    # 描述

class TechnicalAnalyzer:
    """技术分析器"""
    
    def __init__(self, klines: List[Dict]):
        """
        初始化
        klines: [{date, open, close, high, low, volume}, ...]
        """
        self.klines = klines
        self.closes = np.array([k['close'] for k in klines])
        self.highs = np.array([k['high'] for k in klines])
        self.lows = np.array([k['low'] for k in klines])
        self.volumes = np.array([k.get('volume', 0) for k in klines])
    
    def ma(self, period: int) -> np.ndarray:
        """简单移动平均线"""
        if len(self.closes) < period:
            return np.array([])
        return np.convolve(self.closes, np.ones(period)/period, mode='valid')
    
    def ema(self, period: int) -> np.ndarray:
        """指数移动平均线"""
        if len(self.closes) < period:
            return np.array([])
        alpha = 2 / (period + 1)
        ema = [self.closes[0]]
        for price in self.closes[1:]:
            ema.append(ema[-1] * (1 - alpha) + price * alpha)
        return np.array(ema)
    
    def macd(self, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict:
        """MACD指标"""
        ema_fast = self.ema(fast)
        ema_slow = self.ema(slow)
        
        # 对齐长度
        min_len = min(len(ema_fast), len(ema_slow))
        ema_fast = ema_fast[-min_len:]
        ema_slow = ema_slow[-min_len:]
        
        dif = ema_fast - ema_slow
        dea = np.convolve(dif, np.ones(signal)/signal, mode='valid')
        dif = dif[-len(dea):]
        macd_hist = (dif - dea) * 2
        
        return {
            "dif": dif[-1] if len(dif) > 0 else 0,
            "dea": dea[-1] if len(dea) > 0 else 0,
            "macd": macd_hist[-1] if len(macd_hist) > 0 else 0,
            "trend": "金叉" if len(dif) > 1 and dif[-1] > dea[-1] and dif[-2] <= dea[-2] else \
                    "死叉" if len(dif) > 1 and dif[-1] < dea[-1] and dif[-2] >= dea[-2] else "无"
        }
    
    def rsi(self, period: int = 14) -> float:
        """RSI指标"""
        if len(self.closes) < period + 1:
            return 50
        
        deltas = np.diff(self.closes)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.mean(gains[-period:])
        avg_loss = np.mean(losses[-period:])
        
        if avg_loss == 0:
            return 100
        
        rs = avg_gain / avg_loss
        return 100 - (100 / (1 + rs))
    
    def bollinger(self, period: int = 20, std_dev: int = 2) -> Dict:
        """布林带"""
        if len(self.closes) < period:
            return {"upper": 0, "middle": 0, "lower": 0}
        
        middle = np.mean(self.closes[-period:])
        std = np.std(self.closes[-period:])
        
        return {
            "upper": middle + std_dev * std,
            "middle": middle,
            "lower": middle - std_dev * std,
            "width": (middle + std_dev * std) - (middle - std_dev * std)
        }
    
    def volume_analysis(self) -> Dict:
        """成交量分析"""
        if len(self.volumes) < 5:
            return {"avg": 0, "today": 0, "ratio": 1}
        
        avg_vol = np.mean(self.volumes[-5:])
        today_vol = self.volumes[-1]
        
        return {
            "avg": avg_vol,
            "today": today_vol,
            "ratio": today_vol / avg_vol if avg_vol > 0 else 1
        }
    
    def analyze_all(self) -> List[TechnicalSignal]:
        """综合分析所有指标"""
        signals = []
        
        # MACD
        macd_data = self.macd()
        if macd_data["trend"] == "金叉":
            signals.append(TechnicalSignal("MACD", "买入", 7, "MACD金叉，趋势转强"))
        elif macd_data["trend"] == "死叉":
            signals.append(TechnicalSignal("MACD", "卖出", 7, "MACD死叉，趋势转弱"))
        
        # RSI
        rsi_val = self.rsi()
        if rsi_val > 70:
            signals.append(TechnicalSignal("RSI", "卖出", 6, f"RSI超买 ({rsi_val:.1f})"))
        elif rsi_val < 30:
            signals.append(TechnicalSignal("RSI", "买入", 6, f"RSI超卖 ({rsi_val:.1f})"))
        
        # 布林带
        bb = self.bollinger()
        if len(self.closes) > 0:
            current = self.closes[-1]
            if current > bb["upper"]:
                signals.append(TechnicalSignal("布林带", "卖出", 5, "价格突破布林上轨"))
            elif current < bb["lower"]:
                signals.append(TechnicalSignal("布林带", "买入", 5, "价格跌破布林下轨"))
        
        # 成交量
        vol = self.volume_analysis()
        if vol["ratio"] > 2:
            signals.append(TechnicalSignal("成交量", "关注", 6, f"成交量放大 {vol['ratio']:.1f}倍"))
        
        return signals
    
    def get_trend(self) -> Trend:
        """判断整体趋势"""
        ma5 = self.ma(5)
        ma10 = self.ma(10)
        ma20 = self.ma(20)
        
        if len(ma5) < 3 or len(ma10) < 3 or len(ma20) < 3:
            return Trend.NEUTRAL
        
        # 多头排列
        if ma5[-1] > ma10[-1] > ma20[-1]:
            return Trend.BULLISH
        # 空头排列
        elif ma5[-1] < ma10[-1] < ma20[-1]:
            return Trend.BEARISH
        
        return Trend.NEUTRAL


def analyze_stock(code: str, name: str, klines: List[Dict]) -> str:
    """分析单只标的，返回报告"""
    if not klines or len(klines) < 20:
        return f"{name}: 数据不足，无法分析"
    
    analyzer = TechnicalAnalyzer(klines)
    signals = analyzer.analyze_all()
    trend = analyzer.get_trend()
    
    report = []
    report.append(f"\n📊 {name} ({code}) 技术分析")
    report.append(f"趋势: {trend.value}")
    
    # MACD
    macd = analyzer.macd()
    report.append(f"MACD: DIF={macd['dif']:.3f} DEA={macd['dea']:.3f} MACD={macd['macd']:.3f} ({macd['trend']})")
    
    # RSI
    rsi = analyzer.rsi()
    report.append(f"RSI(14): {rsi:.1f}")
    
    # 布林带
    bb = analyzer.bollinger()
    current = analyzer.closes[-1]
    report.append(f"布林带: 上{bb['upper']:.2f} 中{bb['middle']:.2f} 下{bb['lower']:.2f} 当前{current:.2f}")
    
    # 信号汇总
    if signals:
        report.append(f"\n🎯 技术信号 ({len(signals)}个):")
        for s in signals:
            emoji = {"买入": "🟢", "卖出": "🔴", "关注": "👀"}
            report.append(f"  {emoji.get(s.signal, '🔔')} {s.indicator}: {s.signal} (强度{s.strength}/10) - {s.description}")
    else:
        report.append("\n🎯 暂无明确技术信号")
    
    return "\n".join(report)


# 测试
if __name__ == "__main__":
    # 模拟K线数据
    import random
    base = 100
    klines = []
    for i in range(30):
        change = random.uniform(-0.03, 0.03)
        close = base * (1 + change)
        high = close * (1 + random.uniform(0, 0.02))
        low = close * (1 - random.uniform(0, 0.02))
        open_price = close * (1 - random.uniform(-0.01, 0.01))
        klines.append({
            "date": f"2026-07-{i+1:02d}",
            "open": open_price,
            "close": close,
            "high": high,
            "low": low,
            "volume": random.randint(100000, 1000000)
        })
        base = close
    
    print(analyze_stock("688167", "炬光科技", klines))
