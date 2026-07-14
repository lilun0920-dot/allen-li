#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能盯盘工作流 v3.1 - 增强版
新功能：
  1. 微信消息推送 (PushPlus/Server酱/WxPusher)
  2. 接入真实行情 (akshare + 东方财富 + 本地缓存)
  3. 差异化止损线：ETF -20%, 个股 -30%
  4. 本地行情缓存服务器支持
  5. 其他阈值保持不变
"""

import json
import time
import datetime
import os
import sys
import threading
from typing import List, Dict, Optional
from dataclasses import dataclass, field
from enum import Enum

# 模块导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ============================================================
# 核心配置
# ============================================================

# 数据目录
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CACHE_FILE = os.path.join(DATA_DIR, "quotes_cache.json")
KLINE_DIR = os.path.join(DATA_DIR, "klines")

# ============================================================
# 核心配置
# ============================================================

class Config:
    """全局配置"""
    
    # ============ 差异化止损/止盈/阈值 ============
    # ETF 参数
    ETF_STOP_LOSS_PCT = -20.0
    ETF_TAKE_PROFIT_PCT = 15.0
    ETF_ADD_POSITION_DIP = -10.0
    ETF_REDUCE_POSITION_RALLY = 8.0
    
    # 个股参数
    STOCK_STOP_LOSS_PCT = -30.0
    STOCK_TAKE_PROFIT_PCT = 20.0
    STOCK_ADD_POSITION_DIP = -15.0
    STOCK_REDUCE_POSITION_RALLY = 10.0
    
    # 通用参数
    MAX_SINGLE_POSITION = 20.0
    MIN_SINGLE_POSITION = 3.0
    CASH_RESERVE = 10.0
    
    # 异动阈值
    PRICE_CHANGE_ALERT = 3.0
    VOLUME_SPIKE_ALERT = 2.0
    POSITION_DEVIATION_ALERT = 5.0
    
    # 监控
    MONITOR_INTERVAL = 30  # 秒
    
    # ============ 微信推送配置 ============
    # 
    # ★ 推荐方式：WxPusher（扫码即用，推送到微信"服务通知"）
    #   1. 打开 https://wxpusher.zjiecode.com/admin/main/app/list
    #   2. 微信扫码登录 → 创建应用 → 获得 APP_TOKEN
    #   3. 点击"关注"→ 微信扫码关注你的应用 → 获得 UID
    #   4. 填入下方:
    WXPUSHER_APP_TOKEN = ""   # 应用 token
    WXPUSHER_UID = ""          # 你的用户 uid
    
    # ★ 备选方式：企业微信群机器人（推送到企业微信群）
    #   1. 下载"企业微信"APP，用个人微信注册
    #   2. 建一个群 → 群设置 → 群机器人 → 添加 → 复制 webhook URL
    #   3. 填入下方:
    WECOM_WEBHOOK = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=050d1024-c8df-4496-baf6-e4bff53393c8"
    
    # 旧方案（也可用）:
    PUSHPLUS_TOKEN = ""        # pushplus.plus 注册获取
    SERVERCHAN_KEY = ""        # sct.ftqq.com 注册获取
    
    # 推送优先级: wxpusher > wecom > pushplus > serverchan
    # 多个通道可同时启用，取消注释即可:
    WECHAT_CHANNELS = ["wxpusher"]  # 可选: wxpusher, wecom, pushplus, serverchan


# ============================================================
# 标的数据模型
# ============================================================

@dataclass
class Position:
    name: str
    code: str
    position_pct: float
    market_value: float
    float_profit_pct: float
    daily_change_pct: float
    cost_price: float = 0.0
    is_etf: bool = False  # ETF 还是个股
    
    def get_stop_loss(self) -> float:
        """获取止损线"""
        return Config.ETF_STOP_LOSS_PCT if self.is_etf else Config.STOCK_STOP_LOSS_PCT
    
    def get_take_profit(self) -> float:
        """获取止盈线"""
        return Config.ETF_TAKE_PROFIT_PCT if self.is_etf else Config.STOCK_TAKE_PROFIT_PCT
    
    def get_add_dip(self) -> float:
        """获取加仓线"""
        return Config.ETF_ADD_POSITION_DIP if self.is_etf else Config.STOCK_ADD_POSITION_DIP


# ============================================================
# 持仓数据（含 ETF/个股 标记）
# ============================================================

DEFAULT_POSITIONS = [
    # ETF 持仓
    Position("标普500ETF", "513500", 16.54, 204757.30, 6.02, -0.52, is_etf=True),
    Position("日经225ETF", "513520", 15.79, 195468.00, 13.53, -2.83, is_etf=True),
    Position("纳指科技ETF", "159509", 13.76, 170302.40, 1.99, -0.46, is_etf=True),
    Position("半导体设备ETF", "159516", 5.41, 67037.50, 3.72, -4.21, is_etf=True),
    Position("通信ETF", "515880", 5.28, 65386.80, -16.70, -4.96, is_etf=True),
    Position("电网设备ETF", "159669", 4.84, 59896.80, -16.32, -5.07, is_etf=True),
    Position("集成电路ETF", "159546", 4.40, 54432.40, -4.11, -5.29, is_etf=True),
    Position("科创材料", "588160", 4.39, 54400.40, -9.24, -5.97, is_etf=True),
    
    # 个股持仓
    Position("炬光科技", "688167", 8.54, 105780.00, -19.96, -4.89, is_etf=False),
    Position("腾景科技", "688195", 4.75, 58780.00, -18.53, -6.00, is_etf=False),
    Position("科创智能", "588930", 4.56, 56479.20, -2.92, -4.50, is_etf=False),
    Position("亨通光电", "600487", 4.52, 56008.00, -23.25, -8.20, is_etf=False),
    Position("天孚通信", "300394", 4.19, 51862.00, -21.95, -2.51, is_etf=False),
    Position("沪电股份", "002463", 3.02, 37398.00, -8.97, -3.69, is_etf=False),
]


# ============================================================
# 微信推送模块 (支持 PushPlus / Server酱 / WxPusher)
# ============================================================

class WeChatPusher:
    """微信消息推送器 - 支持 WxPusher / 企业微信 / PushPlus / Server酱 多通道并行"""
    
    def __init__(self):
        self.channels = []  # 已配置的通道列表
        
        # WxPusher - 推荐首选，扫码即用
        if Config.WXPUSHER_APP_TOKEN and Config.WXPUSHER_UID:
            self.channels.append("wxpusher")
        
        # 企业微信群机器人 - 推荐备选
        if Config.WECOM_WEBHOOK:
            self.channels.append("wecom")
        
        # PushPlus
        if Config.PUSHPLUS_TOKEN:
            self.channels.append("pushplus")
        
        # Server酱
        if Config.SERVERCHAN_KEY:
            self.channels.append("serverchan")
        
        if self.channels:
            print(f"✅ 微信推送: {', '.join(self.channels)} ({len(self.channels)}通道)")
        else:
            print("⚠️ 微信推送: 未配置")
            print("   推荐: WxPusher → https://wxpusher.zjiecode.com 扫码即用")
            print("   备选: 企业微信 → 建群添加机器人获取 webhook")
    
    def push(self, title: str, content: str, level: str = "info") -> bool:
        """发送微信消息（多通道并行）"""
        if not self.channels:
            print(f"  [未推送] {title}: {content[:50]}...")
            return False
        
        success = False
        import requests
        
        for ch in self.channels:
            try:
                if ch == "wxpusher" and self._wxpusher(title, content, level):
                    success = True
                elif ch == "wecom" and self._wecom(title, content, level):
                    success = True
                elif ch == "pushplus" and self._pushplus(title, content, level):
                    success = True
                elif ch == "serverchan" and self._serverchan(title, content, level):
                    success = True
            except Exception as e:
                print(f"  ❌ {ch} 推送异常: {e}")
        
        return success
    
    # ============ WxPusher ============
    def _wxpusher(self, title: str, content: str, level: str) -> bool:
        """WxPusher 推送 - 微信服务通知"""
        import requests
        url = "https://wxpusher.zjiecode.com/api/send/message"
        data = {
            "appToken": Config.WXPUSHER_APP_TOKEN,
            "content": f"{title}\n\n{content}",
            "summary": title[:50],
            "contentType": 1,
            "uids": [Config.WXPUSHER_UID],
        }
        resp = requests.post(url, json=data, timeout=10)
        result = resp.json()
        if result.get('code') == 1000:
            print(f"  📱 WxPusher → 微信: {title}")
            return True
        print(f"  ❌ WxPusher: {result.get('msg')}")
        return False
    
    # ============ 企业微信群机器人 ============
    def _wecom(self, title: str, content: str, level: str) -> bool:
        """企业微信群机器人推送"""
        import requests
        
        emoji_map = {"info": "ℹ️", "warning": "⚠️", "urgent": "🚨"}
        e = emoji_map.get(level, "🔔")
        
        msg = {
            "msgtype": "markdown",
            "markdown": {
                "content": f"## {e} {title}\n{content}\n\n> 智能盯盘系统 · {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
            }
        }
        
        resp = requests.post(Config.WECOM_WEBHOOK, json=msg, timeout=10)
        result = resp.json()
        if result.get('errcode') == 0:
            print(f"  📱 企业微信 → 群: {title}")
            return True
        print(f"  ❌ 企业微信: {result.get('errmsg')}")
        return False
    
    # ============ PushPlus ============
    def _pushplus(self, title: str, content: str, level: str) -> bool:
        """PushPlus 推送"""
        import requests
        url = "http://www.pushplus.plus/send"
        data = {
            "token": Config.PUSHPLUS_TOKEN,
            "title": title,
            "content": content.replace('\n', '<br>'),
            "template": "html",
        }
        resp = requests.post(url, json=data, timeout=10)
        result = resp.json()
        if result.get('code') == 200:
            print(f"  📱 PushPlus → 微信: {title}")
            return True
        print(f"  ❌ PushPlus: {result.get('msg')}")
        return False
    
    # ============ Server酱 ============
    def _serverchan(self, title: str, content: str, level: str) -> bool:
        """Server酱 推送"""
        import requests
        url = f"https://sctapi.ftqq.com/{Config.SERVERCHAN_KEY}.send"
        data = {"title": title, "desp": content}
        resp = requests.post(url, data=data, timeout=10)
        result = resp.json()
        if result.get('code') == 0:
            print(f"  📱 Server酱 → 微信: {title}")
            return True
        print(f"  ❌ Server酱: {result.get('message')}")
        return False


# ============================================================
# 真实行情数据接入 (akshare 优先，东方财富兜底)
# ============================================================

class RealtimeDataSource:
    """实时行情数据源 - 三层降级: 本地缓存 → akshare → 东方财富"""
    
    def __init__(self):
        self.ak = None
        self.use_akshare = False
        self.cache_file = CACHE_FILE
        self.kline_dir = KLINE_DIR
        self._init_akshare()
    
    def _init_akshare(self):
        """尝试初始化 akshare"""
        # 沙箱/受限环境跳过 akshare，直接用东方财富直连（更快）
        _skip_akshare = os.environ.get('SKIP_AKSHARE', '0')
        if _skip_akshare == '1':
            print("⚠️ 跳过 akshare（SKIP_AKSHARE=1），使用东方财富直连")
            return
        try:
            import akshare as ak
            self.ak = ak
            self.use_akshare = True
            print("✅ 行情数据: akshare 已就绪")
        except ImportError:
            print("⚠️ akshare 未安装，将使用东方财富直连")
            print("   安装: pip install akshare")
    
    def _load_cache(self) -> Dict:
        """读取本地行情缓存"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    age = (datetime.datetime.now() - datetime.datetime.fromisoformat(data.get('updated_at', '2000-01-01'))).total_seconds()
                    if age < 120:  # 2分钟内缓存有效
                        return data.get('quotes', {})
        except:
            pass
        return {}
    
    def get_quote(self, code: str) -> Dict:
        """获取实时行情 - 三层降级: 缓存 → akshare → 东方财富"""
        # 1. 优先读本地缓存
        cache = self._load_cache()
        if code in cache:
            return cache[code]
        
        # 2. akshare
        if self.use_akshare:
            q = self._get_akshare_quote(code)
            if q:
                return q
        
        # 3. 东方财富直连
        return self._get_eastmoney_quote(code)
    
    def _get_akshare_quote(self, code: str) -> Dict:
        """akshare 获取行情"""
        try:
            if code.startswith('5') or code.startswith('1'):
                df = self.ak.fund_etf_spot_em()
                row = df[df['代码'] == code]
            else:
                df = self.ak.stock_zh_a_spot_em()
                row = df[df['代码'] == code]
            
            if row.empty:
                return {}
            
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
                "amplitude": float(r.get('振幅', 0) or 0),
                "turnover_rate": float(r.get('换手率', 0) or 0),
            }
        except Exception as e:
            print(f"  ⚠️ akshare 获取 {code} 失败: {e}, 降级到东方财富")
            return self._get_eastmoney_quote(code)
    
    def _get_eastmoney_quote(self, code: str) -> Dict:
        """东方财富直连获取行情"""
        try:
            import requests
            
            # 判断市场
            if code.startswith('6') or code.startswith('5'):
                secid = f"1.{code}"  # 上海
            else:
                secid = f"0.{code}"  # 深圳
            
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
            price = d.get('f43', 0) / 100 if d.get('f43') else 0
            change_pct = d.get('f170', 0) / 100 if d.get('f170') else 0
            
            return {
                "code": code,
                "name": d.get('f58', ''),
                "price": price,
                "change_pct": change_pct,
                "volume": d.get('f47', 0),
                "turnover": d.get('f48', 0),
                "high": d.get('f44', 0) / 100 if d.get('f44') else 0,
                "low": d.get('f45', 0) / 100 if d.get('f45') else 0,
                "open": d.get('f46', 0) / 100 if d.get('f46') else 0,
                "prev_close": d.get('f60', 0) / 100 if d.get('f60') else 0,
                "amplitude": d.get('f50', 0) / 100 if d.get('f50') else 0,
                "turnover_rate": d.get('f171', 0) / 100 if d.get('f171') else 0,
            }
        except Exception as e:
            print(f"  ❌ 东方财富获取 {code} 失败: {e}")
            return {}
    
    def get_all_quotes(self, positions: List[Position]) -> Dict[str, Dict]:
        """批量获取所有持仓行情 - 优先本地缓存"""
        # 1. 先读缓存
        cache = self._load_cache()
        if cache and len(cache) >= len(positions):
            age = (datetime.datetime.now() - datetime.datetime.fromisoformat(
                sorted([v.get('timestamp', '2000-01-01') for v in cache.values()])[0]
            )).total_seconds() if cache else 999
            if age < 600:  # 缓存10分钟内直接用（离线/网络不通时也能工作）
                print(f"\n📡 使用本地缓存 ({len(cache)} 只, {age:.0f}秒前)")
                return cache
        
        # 2. 在线获取
        print(f"\n📡 获取 {len(positions)} 只标的实时行情...")
        quotes = {}
        
        for pos in positions:
            q = self.get_quote(pos.code)
            if q:
                quotes[pos.code] = q
                print(f"  {q['name']}({pos.code}): {q['price']:.2f} {q['change_pct']:+.2f}%")
            time.sleep(0.1)
        
        # 3. 缓存结果
        if quotes:
            os.makedirs(DATA_DIR, exist_ok=True)
            cache_data = {
                "updated_at": datetime.datetime.now().isoformat(),
                "count": len(quotes),
                "quotes": quotes,
            }
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, ensure_ascii=False, indent=2)
        
        print(f"  ✅ 成功获取 {len(quotes)}/{len(positions)} 只行情")
        return quotes
    
    def get_daily_kline(self, code: str, days: int = 30) -> List[Dict]:
        """获取日K线 - 优先本地缓存"""
        # 1. 读取本地K线缓存
        kline_file = os.path.join(self.kline_dir, f"{code}.json")
        try:
            if os.path.exists(kline_file):
                with open(kline_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    age = (datetime.datetime.now() - datetime.datetime.fromisoformat(data.get('updated_at', '2000-01-01'))).total_seconds()
                    if age < 86400:  # 24小时内有效（离线也能用）
                        klines = data.get('klines', [])
                        if len(klines) >= days:
                            return klines[-days:]
        except:
            pass
        
        # 2. 在线获取
        try:
            if self.use_akshare:
                result = self._get_akshare_kline(code, days)
            else:
                result = self._get_eastmoney_kline(code, days)
            
            # 缓存到本地
            if result:
                os.makedirs(self.kline_dir, exist_ok=True)
                with open(kline_file, 'w', encoding='utf-8') as f:
                    json.dump({
                        "code": code,
                        "updated_at": datetime.datetime.now().isoformat(),
                        "klines": result,
                    }, f, ensure_ascii=False)
            
            return result
        except:
            return []
    
    def _get_akshare_kline(self, code: str, days: int) -> List[Dict]:
        try:
            if code.startswith('5') or code.startswith('1'):
                df = self.ak.fund_etf_hist_em(symbol=code, period="daily", adjust="qfq")
            else:
                df = self.ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq")
            
            records = df.tail(days).to_dict('records')
            return [{
                "date": str(r.get('日期', '')),
                "open": float(r.get('开盘', 0) or 0),
                "close": float(r.get('收盘', 0) or 0),
                "high": float(r.get('最高', 0) or 0),
                "low": float(r.get('最低', 0) or 0),
                "volume": int(r.get('成交量', 0) or 0),
            } for r in records]
        except:
            return []
    
    def _get_eastmoney_kline(self, code: str, days: int) -> List[Dict]:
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
                "klt": "101",
                "fqt": "0",
                "lmt": days,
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


# ============================================================
# 增强版分析引擎 (差异化止损)
# ============================================================

class EnhancedAnalyzer:
    """分析引擎 - 支持 ETF/个股 差异化阈值"""
    
    def __init__(self):
        self.data_source = RealtimeDataSource()
    
    def analyze_positions(self, positions: List[Position]) -> List[Dict]:
        """分析所有持仓，生成差异化信号"""
        signals = []
        for pos in positions:
            signal = self._analyze_single(pos)
            if signal:
                signals.append(signal)
        return signals
    
    def _analyze_single(self, pos: Position) -> Optional[Dict]:
        """分析单个持仓 - 使用差异化止损线"""
        stop_loss = pos.get_stop_loss()
        take_profit = pos.get_take_profit()
        add_dip = pos.get_add_dip()
        kind = "ETF" if pos.is_etf else "个股"
        
        # 止损检查 - 使用差异化阈值
        if pos.float_profit_pct <= stop_loss:
            return {
                "code": pos.code, "name": pos.name, "kind": kind,
                "signal": "止损",
                "reason": f"浮亏 {pos.float_profit_pct:.2f}% 触发{kind}止损线 {stop_loss:.0f}%",
                "confidence": 9, "level": "urgent"
            }
        
        # 止盈检查
        if pos.float_profit_pct >= take_profit:
            return {
                "code": pos.code, "name": pos.name, "kind": kind,
                "signal": "止盈",
                "reason": f"浮盈 {pos.float_profit_pct:.2f}% 触发{kind}止盈线 {take_profit:.0f}%",
                "confidence": 8, "level": "warning"
            }
        
        # 加仓信号（深跌到加仓线）
        if pos.float_profit_pct <= add_dip and pos.position_pct < Config.MAX_SINGLE_POSITION:
            return {
                "code": pos.code, "name": pos.name, "kind": kind,
                "signal": "加仓",
                "reason": f"浮亏 {pos.float_profit_pct:.2f}% 达{kind}加仓线 {add_dip:.0f}%，可分批加仓",
                "confidence": 6, "level": "warning"
            }
        
        # 仓位过重
        if pos.position_pct > Config.MAX_SINGLE_POSITION:
            return {
                "code": pos.code, "name": pos.name, "kind": kind,
                "signal": "减仓",
                "reason": f"仓位 {pos.position_pct:.1f}% 超过上限 {Config.MAX_SINGLE_POSITION}%",
                "confidence": 7, "level": "warning"
            }
        
        return None
    
    def detect_alerts(self, positions: List[Position]) -> List[Dict]:
        """异动检测"""
        alerts = []
        for pos in positions:
            if abs(pos.daily_change_pct) >= Config.PRICE_CHANGE_ALERT:
                kind = "ETF" if pos.is_etf else "个股"
                alerts.append({
                    "code": pos.code, "name": pos.name, "kind": kind,
                    "type": "价格异动",
                    "message": f"当日 {pos.daily_change_pct:+.2f}%",
                    "level": "urgent" if abs(pos.daily_change_pct) >= 5 else "warning"
                })
        return alerts
    
    def get_position_summary(self, positions: List[Position]) -> str:
        """仓位总结"""
        etfs = [p for p in positions if p.is_etf]
        stocks = [p for p in positions if not p.is_etf]
        total_pct = sum(p.position_pct for p in positions)
        
        lines = [
            f"📊 持仓概况",
            f"   ETF: {len(etfs)}只, 仓位 {sum(p.position_pct for p in etfs):.1f}%",
            f"   个股: {len(stocks)}只, 仓位 {sum(p.position_pct for p in stocks):.1f}%",
            f"   总仓位: {total_pct:.1f}% | 现金: {100-total_pct:.1f}%",
            f"   加权盈亏: {sum(p.float_profit_pct * p.position_pct/100 for p in positions):.2f}%",
        ]
        
        # ETF 止损检查
        etf_stop = [p for p in etfs if p.float_profit_pct <= Config.ETF_STOP_LOSS_PCT]
        if etf_stop:
            lines.append(f"\n  🔴 ETF止损(-20%): {len(etf_stop)}只触发")
            for p in etf_stop:
                lines.append(f"     {p.name}: {p.float_profit_pct:.2f}%")
        
        # 个股止损检查
        stock_stop = [p for p in stocks if p.float_profit_pct <= Config.STOCK_STOP_LOSS_PCT]
        if stock_stop:
            lines.append(f"\n  🔴 个股止损(-30%): {len(stock_stop)}只触发")
            for p in stock_stop:
                lines.append(f"     {p.name}: {p.float_profit_pct:.2f}%")
        
        # 盈利标的
        profit = [p for p in positions if p.float_profit_pct > 10]
        if profit:
            lines.append(f"\n  ✅ 浮盈>10%: {len(profit)}只")
            for p in profit:
                lines.append(f"     {p.name}: +{p.float_profit_pct:.2f}%")
        
        return "\n".join(lines)


# ============================================================
# 技术分析模块（轻量版，从 technical_analysis.py 精简）
# ============================================================

class LiteTechnicalAnalyzer:
    """轻量技术分析"""
    
    @staticmethod
    def analyze(klines: List[Dict]) -> Dict:
        if len(klines) < 20:
            return {"trend": "数据不足", "signals": []}
        
        closes = [k['close'] for k in klines]
        volumes = [k.get('volume', 0) for k in klines]
        
        signals = []
        
        # 均线趋势
        ma5 = sum(closes[-5:]) / 5
        ma10 = sum(closes[-10:]) / 10
        ma20 = sum(closes[-20:]) / 20
        
        trend = "震荡"
        if ma5 > ma10 > ma20:
            trend = "多头"
        elif ma5 < ma10 < ma20:
            trend = "空头"
        
        # 金叉/死叉
        ma5_prev = sum(closes[-6:-1]) / 5
        ma10_prev = sum(closes[-11:-1]) / 10
        
        if ma5_prev <= ma10_prev and ma5 > ma10:
            signals.append({"type": "金叉", "desc": "MA5上穿MA10"})
        elif ma5_prev >= ma10_prev and ma5 < ma10:
            signals.append({"type": "死叉", "desc": "MA5下穿MA10"})
        
        # RSI 简易计算
        deltas = [closes[i] - closes[i-1] for i in range(1, len(closes))]
        gains = sum(d for d in deltas[-14:] if d > 0)
        losses = sum(abs(d) for d in deltas[-14:] if d < 0)
        rsi = 100 - 100/(1 + gains/losses) if losses > 0 else 100
        
        if rsi > 70:
            signals.append({"type": "超买", "desc": f"RSI={rsi:.0f}"})
        elif rsi < 30:
            signals.append({"type": "超卖", "desc": f"RSI={rsi:.0f}"})
        
        # 成交量
        avg_vol = sum(volumes[-5:]) / 5
        today_vol = volumes[-1]
        vol_ratio = today_vol / avg_vol if avg_vol > 0 else 1
        
        if vol_ratio > 2:
            signals.append({"type": "放量", "desc": f"成交量放大 {vol_ratio:.1f}倍"})
        elif vol_ratio < 0.5:
            signals.append({"type": "缩量", "desc": f"成交量萎缩至 {vol_ratio:.1f}倍"})
        
        return {
            "trend": trend,
            "ma5": round(ma5, 2),
            "ma10": round(ma10, 2),
            "ma20": round(ma20, 2),
            "rsi": round(rsi, 1),
            "vol_ratio": round(vol_ratio, 2),
            "signals": signals,
            "price": closes[-1],
        }


# ============================================================
# 工作流主控
# ============================================================

class TradingWorkflowV3:
    """盯盘工作流 v3.0"""
    
    def __init__(self):
        self.positions = DEFAULT_POSITIONS
        self.analyzer = EnhancedAnalyzer()
        self.wechat = WeChatPusher()
        self.data_source = self.analyzer.data_source
        
        # 统计
        self.etf_count = sum(1 for p in self.positions if p.is_etf)
        self.stock_count = sum(1 for p in self.positions if not p.is_etf)
    
    def run_full_analysis(self):
        """运行完整分析"""
        print("=" * 60)
        print("   智能盯盘工作流 v3.0")
        print(f"   ETF: {self.etf_count}只 | 个股: {self.stock_count}只")
        print(f"   ETF止损: {Config.ETF_STOP_LOSS_PCT:.0f}% | 个股止损: {Config.STOCK_STOP_LOSS_PCT:.0f}%")
        print("=" * 60)
        
        # 1. 获取实时行情
        quotes = self.data_source.get_all_quotes(self.positions)
        
        # 2. 更新当日数据
        self._update_positions(quotes)
        
        # 3. 持仓信号分析
        self._position_signals()
        
        # 4. 异动检测
        self._abnormal_detection()
        
        # 5. 技术分析
        self._technical_analysis()
        
        # 6. 仓位总结
        self._position_summary()
        
        # 7. 微信推送日报
        self._push_daily_report()
        
        print("\n" + "=" * 60)
        print("✅ 分析完成")
        print("=" * 60)
    
    def _update_positions(self, quotes: Dict[str, Dict]):
        """用实时行情更新持仓数据"""
        if not quotes:
            return
        
        for pos in self.positions:
            q = quotes.get(pos.code)
            if q:
                pos.daily_change_pct = q.get('change_pct', pos.daily_change_pct)
    
    def _position_signals(self):
        """持仓信号分析"""
        print("\n🎯 持仓信号分析...")
        signals = self.analyzer.analyze_positions(self.positions)
        
        if signals:
            for s in signals:
                emoji = {"止损": "🔴", "止盈": "🟢", "加仓": "🟡", "减仓": "🟠"}
                kind_tag = f"[{s.get('kind', '')}]"
                title = f"{emoji.get(s['signal'], '🔔')} {s['signal']}信号 - {kind_tag} {s['name']}"
                content = f"置信度: {'⭐'*s['confidence']}\n原因: {s['reason']}"
                
                print(f"\n  {title}")
                print(f"  {content}")
                
                # 紧急信号立即推微信
                if s['level'] == 'urgent':
                    self.wechat.push(title, content, "urgent")
        else:
            print("  ✅ 当前无触发信号")
    
    def _abnormal_detection(self):
        """异动检测"""
        print("\n🔔 异动检测...")
        alerts = self.analyzer.detect_alerts(self.positions)
        
        if alerts:
            urgent_count = sum(1 for a in alerts if a['level'] == 'urgent')
            print(f"  发现 {len(alerts)} 条异动 (紧急: {urgent_count})")
            
            for a in alerts:
                title = f"{'🚨' if a['level']=='urgent' else '⚠️'} {a['name']} {a['type']}"
                print(f"  {title}: {a['message']}")
                
                if a['level'] == 'urgent':
                    self.wechat.push(title, a['message'], "urgent")
        else:
            print("  ✅ 无异常异动")
    
    def _technical_analysis(self):
        """技术分析"""
        print("\n📈 技术分析（重点标的）...")
        # 分析深度亏损和大幅盈利的标的
        watch = [p for p in self.positions if abs(p.float_profit_pct) > 15]
        
        for pos in watch[:5]:
            try:
                klines = self.data_source.get_daily_kline(pos.code, 30)
                if klines and len(klines) >= 20:
                    result = LiteTechnicalAnalyzer.analyze(klines)
                    trend_emoji = {"多头": "🟢", "空头": "🔴", "震荡": "⚪"}
                    print(f"\n  {pos.name}: {trend_emoji.get(result['trend'], '❓')} {result['trend']} | "
                          f"MA5:{result['ma5']} MA10:{result['ma10']} MA20:{result['ma20']} | RSI:{result['rsi']}")
                    for s in result.get('signals', []):
                        print(f"    → {s['type']}: {s['desc']}")
                else:
                    print(f"  {pos.name}: K线数据不足")
                time.sleep(0.1)
            except Exception as e:
                print(f"  {pos.name}: 分析失败 - {e}")
    
    def _position_summary(self):
        """仓位总结"""
        print("\n💡 仓位总结...")
        summary = self.analyzer.get_position_summary(self.positions)
        print(summary)
    
    def _push_daily_report(self):
        """微信推送日报"""
        if not self.wechat.channels:
            return
        
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        weighted_pnl = sum(p.float_profit_pct * p.position_pct/100 for p in self.positions)
        
        # 统计
        etf_stop = [p for p in self.positions if p.is_etf and p.float_profit_pct <= Config.ETF_STOP_LOSS_PCT]
        stock_stop = [p for p in self.positions if not p.is_etf and p.float_profit_pct <= Config.STOCK_STOP_LOSS_PCT]
        
        content = (
            f"📅 {now}\n"
            f"━━━━━━━━━━━━━━━━\n"
            f"📊 持仓: {len(self.positions)}只 | 加权盈亏: {weighted_pnl:.2f}%\n"
            f"━━━━━━━━━━━━━━━━\n"
        )
        
        if etf_stop:
            content += f"\n🔴 ETF止损(-20%)触发: {len(etf_stop)}只\n"
            for p in etf_stop:
                content += f"  • {p.name}: {p.float_profit_pct:.2f}%\n"
        
        if stock_stop:
            content += f"\n🔴 个股止损(-30%)触发: {len(stock_stop)}只\n"
            for p in stock_stop:
                content += f"  • {p.name}: {p.float_profit_pct:.2f}%\n"
        
        if not etf_stop and not stock_stop:
            content += "\n✅ 无止损信号触发\n"
        
        content += f"\n━━━━━━━━━━━━━━━━\n💡 系统自动生成，决策请自行判断"
        
        self.wechat.push("📊 每日盯盘报告", content, "info")


# ============================================================
# 配置向导 - 帮助用户配置微信推送
# ============================================================

def setup_wizard():
    """配置向导"""
    print("=" * 60)
    print("   🔧 微信推送配置向导")
    print("=" * 60)
    print()
    print("所有方案均免费、无需企业认证，选一个即可:")
    print()
    print("  ★★★ WxPusher (首选推荐)")
    print("  ├─ 推送到: 微信「服务通知」(像公众号消息一样)")
    print("  ├─ 步骤: ")
    print("  │   1. 浏览器打开 https://wxpusher.zjiecode.com/admin/")
    print("  │   2. 微信扫码登录 → 创建应用 → 复制 APP_TOKEN")
    print("  │   3. 点击「关注」→ 微信扫码关注 → 复制你的 UID")
    print("  │   4. 填入: WXPUSHER_APP_TOKEN + WXPUSHER_UID")
    print("  └─ 官网: https://wxpusher.zjiecode.com")
    print()
    print("  ★★★ 企业微信群机器人 (备选推荐)")
    print("  ├─ 推送到: 企业微信群消息")
    print("  ├─ 步骤:")
    print("  │   1. 下载「企业微信」APP，个人微信即可注册")
    print("  │   2. 建一个群 → 群设置 → 群机器人 → 添加")
    print("  │   3. 复制 webhook URL → 填入 WECOM_WEBHOOK")
    print("  └─ 优点: 消息到达率极高，支持 Markdown 格式")
    print()
    print("  ★★ PushPlus")
    print("  ├─ 推送到: 微信公众号模板消息")
    print("  └─ 注册: https://www.pushplus.plus/ → 填入 PUSHPLUS_TOKEN")
    print()
    print("  ★★ Server酱")
    print("  ├─ 推送到: 微信消息")
    print("  └─ 注册: https://sct.ftqq.com/ → 填入 SERVERCHAN_KEY")
    print()
    print("配置后修改 Config 类中的对应变量即可")
    print("支持同时启用多个通道: WECHAT_CHANNELS = ['wxpusher', 'wecom']")
    print("=" * 60)


# ============================================================
# 主入口
# ============================================================

def main():
    import argparse
    parser = argparse.ArgumentParser(description="智能盯盘工作流 v3.0")
    parser.add_argument("--setup", action="store_true", help="配置向导")
    parser.add_argument("--watch", action="store_true", help="启动实时监控")
    parser.add_argument("--report", action="store_true", help="仅生成日报")
    args = parser.parse_args()
    
    if args.setup:
        setup_wizard()
        return
    
    workflow = TradingWorkflowV3()
    
    if args.report:
        # 仅日报
        workflow._push_daily_report()
        return
    
    if args.watch:
        # 实时监控模式
        print("\n🚀 启动实时监控 (按 Ctrl+C 停止)...")
        try:
            while True:
                workflow.run_full_analysis()
                print(f"\n⏳ 等待 {Config.MONITOR_INTERVAL} 秒后下次扫描...")
                time.sleep(Config.MONITOR_INTERVAL)
        except KeyboardInterrupt:
            print("\n🛑 监控已停止")
        return
    
    # 默认：运行一次完整分析
    workflow.run_full_analysis()


if __name__ == "__main__":
    main()
