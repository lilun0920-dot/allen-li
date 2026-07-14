#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI科技简报获取与走势预判模块
支持：新闻聚合 + LLM分析
"""

import requests
import json
from typing import List, Dict
from datetime import datetime

class AIAnalyzer:
    """AI分析器"""
    
    def __init__(self):
        self.news_sources = [
            "https://www.cls.cn/telegraph",  # 财联社电报
            "https://www.36kr.com",           # 36氪
            "https://wallstreetcn.com",       # 华尔街见闻
        ]
    
    def fetch_tech_news(self) -> List[Dict]:
        """获取科技新闻（模拟，实际需接入API）"""
        # 实际接入：
        # 1. 财联社API
        # 2. 华尔街见闻API
        # 3. 东方财富新闻API
        # 4. 雪球API
        
        mock_news = [
            {
                "title": "半导体行业景气度回升，设备厂商订单增长",
                "source": "财联社",
                "time": datetime.now().strftime("%H:%M"),
                "keywords": ["半导体", "设备"]
            },
            {
                "title": "AI算力需求持续旺盛，光模块厂商受益",
                "source": "36氪",
                "time": datetime.now().strftime("%H:%M"),
                "keywords": ["AI", "光模块", "通信"]
            },
            {
                "title": "美联储暗示降息预期，全球股市波动",
                "source": "华尔街见闻",
                "time": datetime.now().strftime("%H:%M"),
                "keywords": ["美联储", "降息", "ETF"]
            },
            {
                "title": "日本股市创年内新高，外资持续流入",
                "source": "财联社",
                "time": datetime.now().strftime("%H:%M"),
                "keywords": ["日经", "日本"]
            },
            {
                "title": "电网投资加速，设备企业订单饱满",
                "source": "东方财富",
                "time": datetime.now().strftime("%H:%M"),
                "keywords": ["电网", "设备"]
            }
        ]
        
        return mock_news
    
    def analyze_impact(self, news: List[Dict], positions: List[Dict]) -> Dict:
        """分析新闻对持仓的影响"""
        impact_map = {}
        
        for pos in positions:
            pos_name = pos["name"]
            impact_map[pos_name] = {
                "impact": 0,  # -10 到 +10
                "reasons": [],
                "sentiment": "中性"
            }
            
            for article in news:
                keywords = article.get("keywords", [])
                
                # 匹配关键词
                if any(kw in pos_name for kw in keywords):
                    impact_map[pos_name]["impact"] += 2
                    impact_map[pos_name]["reasons"].append(article["title"])
                
                # 行业匹配
                if "半导体" in pos_name and "半导体" in keywords:
                    impact_map[pos_name]["impact"] += 3
                    impact_map[pos_name]["reasons"].append(article["title"])
                
                if "通信" in pos_name and ("光模块" in keywords or "通信" in keywords):
                    impact_map[pos_name]["impact"] += 3
                    impact_map[pos_name]["reasons"].append(article["title"])
                
                if "ETF" in pos_name and "美联储" in keywords:
                    impact_map[pos_name]["impact"] += 2
                    impact_map[pos_name]["reasons"].append(article["title"])
                
                if "日经" in pos_name and "日本" in keywords:
                    impact_map[pos_name]["impact"] += 3
                    impact_map[pos_name]["reasons"].append(article["title"])
                
                if "电网" in pos_name and "电网" in keywords:
                    impact_map[pos_name]["impact"] += 3
                    impact_map[pos_name]["reasons"].append(article["title"])
        
        # 判断情绪
        for name, data in impact_map.items():
            if data["impact"] >= 5:
                data["sentiment"] = "利好"
            elif data["impact"] <= -5:
                data["sentiment"] = "利空"
            elif data["impact"] > 0:
                data["sentiment"] = "偏利好"
            elif data["impact"] < 0:
                data["sentiment"] = "偏利空"
        
        return impact_map
    
    def generate_premarket_report(self, positions: List[Dict]) -> str:
        """生成盘前分析报告"""
        news = self.fetch_tech_news()
        impact = self.analyze_impact(news, positions)
        
        report = []
        report.append("📰 今日科技要闻")
        report.append("=" * 50)
        
        for article in news[:5]:
            report.append(f"• [{article['source']}] {article['title']}")
        
        report.append("\n🔮 持仓影响分析")
        report.append("=" * 50)
        
        for pos in positions:
            name = pos["name"]
            data = impact.get(name, {"impact": 0, "sentiment": "中性", "reasons": []})
            
            emoji = {"利好": "🟢", "偏利好": "🟡", "中性": "⚪", "偏利空": "🟠", "利空": "🔴"}
            
            report.append(f"\n{emoji.get(data['sentiment'], '⚪')} {name}")
            report.append(f"   情绪: {data['sentiment']} (影响度: {data['impact']:+d})")
            
            if data["reasons"]:
                report.append(f"   相关新闻:")
                for reason in data["reasons"][:2]:
                    report.append(f"     • {reason}")
        
        # 整体建议
        report.append("\n💡 今日策略建议")
        report.append("=" * 50)
        
        positive = sum(1 for p in impact.values() if p["sentiment"] in ["利好", "偏利好"])
        negative = sum(1 for p in impact.values() if p["sentiment"] in ["利空", "偏利空"])
        
        if positive > negative + 3:
            report.append("🟢 整体情绪偏乐观，可关注加仓机会")
        elif negative > positive + 3:
            report.append("🔴 整体情绪偏谨慎，注意控制风险")
        else:
            report.append("⚪ 整体情绪中性，按既有策略执行")
        
        report.append("\n⚠️ 以上分析基于公开新闻，不构成投资建议")
        
        return "\n".join(report)


# 测试
if __name__ == "__main__":
    ai = AIAnalyzer()
    
    positions = [
        {"name": "标普500ETF", "code": "513500"},
        {"name": "日经225ETF", "code": "513520"},
        {"name": "纳指科技ETF", "code": "159509"},
        {"name": "炬光科技", "code": "688167"},
        {"name": "半导体设备ETF", "code": "159516"},
        {"name": "通信ETF", "code": "515880"},
        {"name": "电网设备ETF", "code": "159669"},
    ]
    
    report = ai.generate_premarket_report(positions)
    print(report)
