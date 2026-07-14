#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实时数据接入模块
支持：akshare / tushare / 东方财富 等数据源
"""

import requests
import json
import time
from typing import Dict, List, Optional

class DataSource:
    """数据源基类"""
    
    def get_realtime_quote(self, code: str) -> Dict:
        raise NotImplementedError
    
    def get_daily_kline(self, code: str, days: int = 20) -> List[Dict]:
        raise NotImplementedError
    
    def get_chip_data(self, code: str) -> Dict:
        raise NotImplementedError


class AkshareDataSource(DataSource):
    """akshare数据源（免费，推荐）"""
    
    def __init__(self):
        try:
            import akshare as ak
            self.ak = ak
        except ImportError:
            print("⚠️ akshare 未安装，正在安装...")
            import os
            os.system("pip install akshare -q")
            import akshare as ak
            self.ak = ak
    
    def get_realtime_quote(self, code: str) -> Dict:
        """获取实时行情"""
        try:
            # ETF和股票使用不同接口
            if code.startswith('5') or code.startswith('1'):
                # ETF
                df = self.ak.fund_etf_spot_em()
                row = df[df['代码'] == code]
            else:
                # 股票
                df = self.ak.stock_zh_a_spot_em()
                row = df[df['代码'] == code]
            
            if not row.empty:
                return {
                    "code": code,
                    "name": row.iloc[0].get('名称', ''),
                    "price": float(row.iloc[0].get('最新价', 0)),
                    "change_pct": float(row.iloc[0].get('涨跌幅', 0)),
                    "volume": int(row.iloc[0].get('成交量', 0)),
                    "turnover": float(row.iloc[0].get('成交额', 0)),
                    "high": float(row.iloc[0].get('最高', 0)),
                    "low": float(row.iloc[0].get('最低', 0)),
                    "open": float(row.iloc[0].get('今开', 0)),
                    "prev_close": float(row.iloc[0].get('昨收', 0)),
                }
        except Exception as e:
            print(f"❌ 获取 {code} 行情失败: {e}")
        
        return {}
    
    def get_daily_kline(self, code: str, days: int = 20) -> List[Dict]:
        """获取日K数据"""
        try:
            if code.startswith('5') or code.startswith('1'):
                df = self.ak.fund_etf_hist_em(symbol=code, period="daily", adjust="qfq")
            else:
                df = self.ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq")
            
            return df.tail(days).to_dict('records')
        except Exception as e:
            print(f"❌ 获取 {code} K线失败: {e}")
            return []
    
    def get_chip_data(self, code: str) -> Dict:
        """获取筹码分布（模拟，需Level2数据）"""
        return {
            "avg_cost": 0,
            "profit_ratio": 0,
            "concentration": 0,
        }


class TushareDataSource(DataSource):
    """tushare数据源（需API Key）"""
    
    def __init__(self, api_key: str = ""):
        self.api_key = api_key
        if api_key:
            try:
                import tushare as ts
                self.pro = ts.pro_api(api_key)
            except ImportError:
                print("⚠️ tushare 未安装")
                self.pro = None
        else:
            self.pro = None
    
    def get_realtime_quote(self, code: str) -> Dict:
        if not self.pro:
            return {}
        try:
            df = self.pro.daily(ts_code=code, limit=1)
            if not df.empty:
                return {
                    "code": code,
                    "price": df.iloc[0]['close'],
                    "change_pct": df.iloc[0]['pct_chg'],
                    "volume": df.iloc[0]['vol'],
                }
        except Exception as e:
            print(f"❌ Tushare获取 {code} 失败: {e}")
        return {}


class EastmoneyDataSource(DataSource):
    """东方财富数据源（直接HTTP）"""
    
    def __init__(self):
        self.base_url = "https://push2.eastmoney.com/api"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
    
    def get_realtime_quote(self, code: str) -> Dict:
        """通过东方财富获取实时行情"""
        try:
            # 构造请求URL
            url = f"{self.base_url}/qt/stock/get"
            params = {
                "secid": self._get_secid(code),
                "fields": "f43,f44,f45,f46,f47,f48,f57,f58,f60,f170"
            }
            
            resp = requests.get(url, params=params, headers=self.headers, timeout=5)
            data = resp.json()
            
            if data.get('data'):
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
                }
        except Exception as e:
            print(f"❌ 东方财富获取 {code} 失败: {e}")
        
        return {}
    
    def _get_secid(self, code: str) -> str:
        """获取secid前缀"""
        # 上海
        if code.startswith('6') or code.startswith('5'):
            return f"1.{code}"
        # 深圳
        else:
            return f"0.{code}"
    
    def get_daily_kline(self, code: str, days: int = 20) -> List[Dict]:
        """获取K线数据"""
        try:
            url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
            params = {
                "secid": self._get_secid(code),
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                "klt": "101",  # 日K
                "fqt": "0",
                "end": "20500101",
                "lmt": days,
            }
            
            resp = requests.get(url, params=params, headers=self.headers, timeout=5)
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
                        "amount": float(parts[6]),
                    })
            
            return klines
        except Exception as e:
            print(f"❌ 获取K线失败: {e}")
            return []
    
    def get_chip_data(self, code: str) -> Dict:
        """获取筹码分布"""
        # 东方财富筹码数据需要特殊接口
        return {}


def get_data_source(source_type: str = "eastmoney", **kwargs) -> DataSource:
    """工厂函数：获取数据源"""
    if source_type == "akshare":
        return AkshareDataSource()
    elif source_type == "tushare":
        return TushareDataSource(kwargs.get('api_key', ''))
    elif source_type == "eastmoney":
        return EastmoneyDataSource()
    else:
        raise ValueError(f"不支持的数据源: {source_type}")


# 测试
if __name__ == "__main__":
    print("🧪 测试数据接入...")
    
    # 测试东方财富数据源
    ds = EastmoneyDataSource()
    
    test_codes = ["513500", "688167", "600487"]
    
    for code in test_codes:
        print(f"\n📊 获取 {code} 行情:")
        quote = ds.get_realtime_quote(code)
        if quote:
            print(f"  名称: {quote.get('name')}")
            print(f"  价格: {quote.get('price')}")
            print(f"  涨跌: {quote.get('change_pct'):+.2f}%")
        else:
            print("  ❌ 获取失败")
    
    # 测试K线
    print("\n📈 获取K线数据:")
    klines = ds.get_daily_kline("513500", 5)
    for k in klines:
        print(f"  {k['date']}: 开{k['open']:.2f} 收{k['close']:.2f} 高{k['high']:.2f} 低{k['low']:.2f}")
