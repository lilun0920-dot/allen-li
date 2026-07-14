#!/usr/bin/env python3
"""生成模拟行情缓存，用于沙箱环境测试"""
import json, os, datetime, random

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CACHE_FILE = os.path.join(DATA_DIR, "quotes_cache.json")
KLINE_DIR = os.path.join(DATA_DIR, "klines")

os.makedirs(KLINE_DIR, exist_ok=True)

# 14只标的模拟行情（基于截图数据 + 小幅随机波动）
holdings = [
    ("513500", "标普500ETF", 1.634, 6.02, -0.52),
    ("513520", "日经225ETF", 1.419, 13.53, -2.83),
    ("159509", "纳指科技ETF", 1.708, 1.99, -0.46),
    ("159516", "半导体设备ETF", 1.026, 3.72, -4.21),
    ("515880", "通信ETF", 1.141, -16.70, -4.96),
    ("159669", "电网设备ETF", 0.981, -16.32, -5.07),
    ("159546", "集成电路ETF", 1.041, -4.11, -5.29),
    ("588160", "科创材料", 0.694, -9.24, -5.97),
    ("688167", "炬光科技", 84.60, -19.96, -4.89),
    ("688195", "腾景科技", 32.50, -18.53, -6.00),
    ("588930", "科创智能", 18.38, -2.92, -4.50),
    ("600487", "亨通光电", 11.96, -23.25, -8.20),
    ("300394", "天孚通信", 256.03, -21.95, -2.51),
    ("002463", "沪电股份", 29.41, -8.97, -3.69),
]

random.seed(42)

quotes = {}
for code, name, price, profit, daily in holdings:
    # 模拟小幅价格波动
    p = price * (1 + random.uniform(-0.015, 0.015))
    quotes[code] = {
        "code": code,
        "name": name,
        "price": round(p, 2),
        "change_pct": round(daily + random.uniform(-0.5, 0.5), 2),
        "volume": random.randint(50000, 500000),
        "turnover": round(p * random.randint(50000, 500000) / 10000, 2),
        "high": round(p * (1 + random.uniform(0, 0.02)), 2),
        "low": round(p * (1 - random.uniform(0, 0.02)), 2),
        "open": round(p * (1 + random.uniform(-0.01, 0.01)), 2),
        "prev_close": round(price, 2),
        "timestamp": datetime.datetime.now().isoformat(),
    }

# 保存行情缓存
cache_data = {
    "updated_at": datetime.datetime.now().isoformat(),
    "count": len(quotes),
    "quotes": quotes,
}
with open(CACHE_FILE, 'w', encoding='utf-8') as f:
    json.dump(cache_data, f, ensure_ascii=False, indent=2)
print(f"✅ 行情缓存已生成: {CACHE_FILE} ({len(quotes)} 只)")

# 为每只标的生成30天K线
for code, name, price, _, _ in holdings:
    klines = []
    base = price * 0.85  # 30天前价格
    for i in range(30):
        date = (datetime.date.today() - datetime.timedelta(days=30-i)).isoformat()
        close = base * (1 + random.uniform(-0.03, 0.03))
        open_p = close * (1 + random.uniform(-0.015, 0.015))
        high = max(open_p, close) * (1 + random.uniform(0, 0.02))
        low = min(open_p, close) * (1 - random.uniform(0, 0.02))
        vol = random.randint(100000, 2000000)
        klines.append({
            "date": date,
            "open": round(open_p, 2),
            "close": round(close, 2),
            "high": round(high, 2),
            "low": round(low, 2),
            "volume": vol,
        })
        base = close

    kline_file = os.path.join(KLINE_DIR, f"{code}.json")
    with open(kline_file, 'w', encoding='utf-8') as f:
        json.dump({
            "code": code,
            "updated_at": datetime.datetime.now().isoformat(),
            "klines": klines,
        }, f, ensure_ascii=False)
    print(f"  K线: {name}({code}) - {len(klines)} 条")

print(f"\n✅ 所有测试数据已生成，可以直接运行完整分析")
