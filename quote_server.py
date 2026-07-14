#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地行情服务器 - 定时缓存行情数据
运行在本地，每30秒拉取一次全量行情并缓存到本地JSON文件，
供盯盘主程序读取，避免每次分析都联网请求。
"""

import json
import time
import os
import sys
import signal
import threading
from datetime import datetime
from typing import Dict, List

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CACHE_FILE = os.path.join(DATA_DIR, "quotes_cache.json")
KLINE_DIR = os.path.join(DATA_DIR, "klines")

# 持仓代码列表
WATCH_CODES = [
    "513500",  # 标普500ETF
    "513520",  # 日经225ETF
    "159509",  # 纳指科技ETF
    "159516",  # 半导体设备ETF
    "515880",  # 通信ETF
    "159669",  # 电网设备ETF
    "159546",  # 集成电路ETF
    "588160",  # 科创材料
    "688167",  # 炬光科技
    "688195",  # 腾景科技
    "588930",  # 科创智能
    "600487",  # 亨通光电
    "300394",  # 天孚通信
    "002463",  # 沪电股份
]

is_running = True

def signal_handler(sig, frame):
    global is_running
    print("\n🛑 行情服务器停止中...")
    is_running = False

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


class QuoteServer:
    """本地行情缓存服务器"""
    
    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        os.makedirs(KLINE_DIR, exist_ok=True)
        
        # 初始化数据源
        self.ak = None
        try:
            import akshare as ak
            self.ak = ak
            print("✅ 行情引擎: akshare")
        except ImportError:
            print("⚠️ akshare 不可用，使用东方财富直连")
    
    def fetch_all_quotes(self) -> Dict:
        """获取所有标的实时行情"""
        quotes = {}
        
        for code in WATCH_CODES:
            try:
                q = self._fetch_single(code)
                if q:
                    quotes[code] = q
                    print(f"  {q.get('name', code)}: {q.get('price', 0):.2f} {q.get('change_pct', 0):+.2f}%")
                time.sleep(0.1)  # 限速，避免被封
            except Exception as e:
                print(f"  ❌ {code}: {e}")
        
        return quotes
    
    def _fetch_single(self, code: str) -> Dict:
        """获取单只行情"""
        # 优先 akshare
        if self.ak:
            try:
                if code.startswith('5') or code.startswith('1'):
                    df = self.ak.fund_etf_spot_em()
                    row = df[df['代码'] == code]
                else:
                    df = self.ak.stock_zh_a_spot_em()
                    row = df[df['代码'] == code]
                
                if not row.empty:
                    r = row.iloc[0]
                    return {
                        "code": code,
                        "name": r.get('名称', ''),
                        "price": float(r.get('最新价', 0) or 0),
                        "change_pct": float(r.get('涨跌幅', 0) or 0),
                        "volume": int(r.get('成交量', 0) or 0),
                        "turnover": float(r.get('成交额', 0) or 0),
                        "high": float(r.get('最高', 0) or 0),
                        "low": float(r.get('最低', 0) or 0),
                        "open": float(r.get('今开', 0) or 0),
                        "prev_close": float(r.get('昨收', 0) or 0),
                        "timestamp": datetime.now().isoformat(),
                    }
            except:
                pass
        
        # 降级：东方财富直连
        return self._fetch_eastmoney(code)
    
    def _fetch_eastmoney(self, code: str) -> Dict:
        """东方财富直连"""
        try:
            import requests
            
            if code.startswith('6') or code.startswith('5'):
                secid = f"1.{code}"
            else:
                secid = f"0.{code}"
            
            url = "https://push2.eastmoney.com/api/qt/stock/get"
            params = {
                "secid": secid,
                "fields": "f43,f44,f45,f46,f47,f48,f50,f57,f58,f60,f170,f171"
            }
            
            resp = requests.get(url, params=params, timeout=5)
            data = resp.json()
            
            if not data.get('data'):
                return {}
            
            d = data['data']
            return {
                "code": code,
                "name": d.get('f58', ''),
                "price": d.get('f43', 0) / 100 if d.get('f43') else 0,
                "change_pct": d.get('f170', 0) / 100 if d.get('f170') else 0,
                "volume": d.get('f47', 0),
                "turnover": d.get('f48', 0),
                "high": d.get('f44', 0) / 100 if d.get('f44') else 0,
                "low": d.get('f45', 0) / 100 if d.get('f45') else 0,
                "open": d.get('f46', 0) / 100 if d.get('f46') else 0,
                "prev_close": d.get('f60', 0) / 100 if d.get('f60') else 0,
                "timestamp": datetime.now().isoformat(),
            }
        except Exception as e:
            return {}
    
    def save_cache(self, quotes: Dict):
        """保存行情缓存"""
        cache_data = {
            "updated_at": datetime.now().isoformat(),
            "count": len(quotes),
            "quotes": quotes,
        }
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(cache_data, f, ensure_ascii=False, indent=2)
    
    def fetch_kline_cache(self):
        """获取K线数据并缓存"""
        for code in WATCH_CODES[:3]:  # 每次只更新3只，避免请求过多
            try:
                kline_file = os.path.join(KLINE_DIR, f"{code}.json")
                klines = self._fetch_kline(code, 30)
                if klines:
                    with open(kline_file, 'w', encoding='utf-8') as f:
                        json.dump({
                            "code": code,
                            "updated_at": datetime.now().isoformat(),
                            "klines": klines,
                        }, f, ensure_ascii=False)
                time.sleep(0.2)
            except:
                pass
    
    def _fetch_kline(self, code: str, days: int) -> List:
        """获取K线"""
        try:
            import requests
            if code.startswith('6') or code.startswith('5'):
                secid = f"1.{code}"
            else:
                secid = f"0.{code}"
            
            url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
            params = {
                "secid": secid,
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57",
                "klt": "101", "fqt": "0", "lmt": days,
            }
            
            resp = requests.get(url, params=params, timeout=5)
            data = resp.json()
            
            klines = []
            if data.get('data') and data['data'].get('klines'):
                for line in data['data']['klines']:
                    parts = line.split(',')
                    klines.append({
                        "date": parts[0],
                        "open": float(parts[1]),
                        "close": float(parts[2]),
                        "high": float(parts[3]),
                        "low": float(parts[4]),
                        "volume": int(parts[5]),
                    })
            return klines
        except:
            return []
    
    def run(self, interval: int = 30):
        """运行行情服务器"""
        print(f"\n🚀 行情服务器启动")
        print(f"📊 监控标的: {len(WATCH_CODES)} 只")
        print(f"⏱ 刷新间隔: {interval} 秒")
        print(f"💾 缓存文件: {CACHE_FILE}")
        print(f"📈 K线目录: {KLINE_DIR}")
        print(f"\n按 Ctrl+C 停止\n")
        
        kline_round = 0
        
        while is_running:
            try:
                print(f"\n📡 [{datetime.now().strftime('%H:%M:%S')}] 刷新行情...")
                
                # 获取行情
                quotes = self.fetch_all_quotes()
                
                if quotes:
                    self.save_cache(quotes)
                    print(f"  ✅ 缓存已更新: {len(quotes)} 只")
                else:
                    print(f"  ⚠️ 获取失败，使用上次缓存")
                
                # 每10轮更新一次K线
                kline_round += 1
                if kline_round % 10 == 0:
                    print(f"\n📈 更新K线缓存...")
                    self.fetch_kline_cache()
                
                # 等待
                for _ in range(interval):
                    if not is_running:
                        break
                    time.sleep(1)
                    
            except Exception as e:
                print(f"❌ 异常: {e}")
                time.sleep(5)
        
        print("✅ 行情服务器已停止")


# ============================================================
# 主入口
# ============================================================

def main():
    import argparse
    parser = argparse.ArgumentParser(description="本地行情缓存服务器")
    parser.add_argument("--interval", type=int, default=30, help="刷新间隔(秒), 默认30")
    parser.add_argument("--once", action="store_true", help="只运行一次")
    args = parser.parse_args()
    
    server = QuoteServer()
    
    if args.once:
        print("📡 单次获取行情...")
        quotes = server.fetch_all_quotes()
        if quotes:
            server.save_cache(quotes)
            print(f"\n✅ 已缓存 {len(quotes)} 只行情到 {CACHE_FILE}")
        return
    
    server.run(interval=args.interval)


if __name__ == "__main__":
    main()
