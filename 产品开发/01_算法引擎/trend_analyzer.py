#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trend_analyzer.py
运动系统面板 —— 长期趋势分析引擎

职责：
    对用户历史运动数据进行周/月/季度汇总分析，
    输出趋势报告、能力成长曲线、目标达成率统计。

输入：
    历史运动记录列表
输出：
    趋势报告字典，可直接用于 history_dashboard.html 展示

[待验证]：
    趋势判定阈值（如"进步/退步"的判定标准）基于经验设定，
    需在 Phase 3 根据真实用户数据校准。
    form_score 字段当前依赖加速度传感器数据（Phase 2），
    Phase 1 阶段聚合时该字段将始终为默认值 0。
"""

import json
import math
from typing import List, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict


@dataclass
class SessionRecord:
    """单次运动记录"""
    session_id: str
    timestamp: str          # ISO 8601
    sport_id: str
    sport_name: str
    duration_min: float
    total_calories: float
    avg_hr: float
    avg_met: float
    max_hr: float
    form_score: float       # 动作标准度 0-100


class TrendAnalyzer:
    """长期趋势分析引擎"""

    def __init__(self, user_weight_kg: float, user_max_hr: int, daily_target_kcal: float = 500.0):
        """
        Args:
            user_weight_kg: 用户体重（kg）
            user_max_hr: 用户最大心率
            daily_target_kcal: 用户每日目标消耗（kcal）。
                [待验证] 默认值 500 为通用估算，实际应从用户目标表读取。
        """
        self.weight = user_weight_kg
        self.max_hr = user_max_hr
        self.daily_target_kcal = daily_target_kcal

    def analyze_weekly(self, sessions: List[SessionRecord], week_start: Optional[str] = None) -> Dict:
        """
        分析单周数据
        week_start: "YYYY-MM-DD"，默认本周一
        """
        if not sessions:
            return {'error': '无数据'}

        if week_start:
            start = datetime.fromisoformat(week_start)
        else:
            today = datetime.now()
            start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=7)

        week_sessions = [
            s for s in sessions
            if start <= datetime.fromisoformat(s.timestamp) < end
        ]

        return self._aggregate(week_sessions, 'week')

    def analyze_monthly(self, sessions: List[SessionRecord], year_month: Optional[str] = None) -> Dict:
        '''分析单月数据，year_month: "YYYY-MM"'''
        if not sessions:
            return {'error': '无数据'}

        if year_month:
            year, month = map(int, year_month.split('-'))
            start = datetime(year, month, 1)
            if month == 12:
                end = datetime(year + 1, 1, 1)
            else:
                end = datetime(year, month + 1, 1)
        else:
            today = datetime.now()
            start = datetime(today.year, today.month, 1)
            if today.month == 12:
                end = datetime(today.year + 1, 1, 1)
            else:
                end = datetime(today.year, today.month + 1, 1)

        month_sessions = [
            s for s in sessions
            if start <= datetime.fromisoformat(s.timestamp) < end
        ]

        return self._aggregate(month_sessions, 'month')

    def analyze_quarterly(self, sessions: List[SessionRecord], year_quarter: Optional[str] = None) -> Dict:
        '''分析季度数据，year_quarter: "YYYY-Q1"'''
        if not sessions:
            return {'error': '无数据'}

        if year_quarter:
            year, q = year_quarter.split('-')
            year = int(year)
            q_num = int(q[1])
            month_start = (q_num - 1) * 3 + 1
            start = datetime(year, month_start, 1)
            if month_start + 3 > 12:
                end = datetime(year + 1, (month_start + 3) % 12 or 12, 1)
            else:
                end = datetime(year, month_start + 3, 1)
        else:
            today = datetime.now()
            q = (today.month - 1) // 3 + 1
            month_start = (q - 1) * 3 + 1
            start = datetime(today.year, month_start, 1)
            if month_start + 3 > 12:
                end = datetime(today.year + 1, (month_start + 3) % 12 or 12, 1)
            else:
                end = datetime(today.year, month_start + 3, 1)

        quarter_sessions = [
            s for s in sessions
            if start <= datetime.fromisoformat(s.timestamp) < end
        ]

        return self._aggregate(quarter_sessions, 'quarter')

    def compare_periods(self, current: Dict, previous: Dict) -> Dict:
        """
        对比两个周期，输出变化趋势
        [待验证]：变化百分比阈值需根据真实数据校准
        """
        def pct_change(cur, prev):
            if prev == 0:
                return 0.0
            return ((cur - prev) / prev) * 100

        calories_change = pct_change(current.get('total_calories', 0), previous.get('total_calories', 0))
        count_change = pct_change(current.get('session_count', 0), previous.get('session_count', 0))
        met_change = pct_change(current.get('avg_met', 0), previous.get('avg_met', 0))
        goal_change = pct_change(current.get('goal_achievement_pct', 0), previous.get('goal_achievement_pct', 0))

        # [待验证] threshold=5.0 为经验值，需根据真实用户数据校准
        def trend_label(change, threshold=5.0):
            if change > threshold:
                return 'up'
            elif change < -threshold:
                return 'down'
            return 'stable'

        return {
            'calories_change_pct': round(calories_change, 1),
            'count_change_pct': round(count_change, 1),
            'met_change_pct': round(met_change, 1),
            'goal_change_pct': round(goal_change, 1),
            'calories_trend': trend_label(calories_change),
            'count_trend': trend_label(count_change),
            'met_trend': trend_label(met_change, 2.0),  # MET 变化容忍度更小 [待验证]
            'goal_trend': trend_label(goal_change),
            'summary_text': self._generate_summary(current, previous, calories_change, count_change)
        }

    def _aggregate(self, sessions: List[SessionRecord], period_type: str) -> Dict:
        """聚合统计"""
        if not sessions:
            return {
                'period_type': period_type,
                'total_calories': 0.0,
                'session_count': 0,
                'total_duration_min': 0.0,
                'avg_met': 0.0,
                'avg_hr': 0.0,
                'avg_form_score': 0.0,
                'goal_achievement_pct': 0.0,
                'sport_breakdown': {},
                'daily_breakdown': []
            }

        total_cal = sum(s.total_calories for s in sessions)
        total_duration = sum(s.duration_min for s in sessions)
        avg_met = sum(s.avg_met for s in sessions) / len(sessions)
        avg_hr = sum(s.avg_hr for s in sessions) / len(sessions)
        avg_form = sum(s.form_score for s in sessions) / len(sessions)

        # 运动类型分布
        sport_stats = defaultdict(lambda: {'count': 0, 'calories': 0.0, 'duration': 0.0})
        for s in sessions:
            sport_stats[s.sport_id]['count'] += 1
            sport_stats[s.sport_id]['calories'] += s.total_calories
            sport_stats[s.sport_id]['duration'] += s.duration_min
            sport_stats[s.sport_id]['name'] = s.sport_name

        # 按运动类型排序（按次数）
        sorted_sports = sorted(sport_stats.items(), key=lambda x: x[1]['count'], reverse=True)

        # 日分布
        daily = defaultdict(float)
        for s in sessions:
            day = datetime.fromisoformat(s.timestamp).strftime('%Y-%m-%d')
            daily[day] += s.total_calories
        daily_list = [{'date': d, 'calories': round(c, 1)} for d, c in sorted(daily.items())]

        # 目标达成率 [待验证]
        # 使用用户实际每日目标（默认 500 kcal）；Phase 3 应从用户目标表动态读取
        daily_target = self.daily_target_kcal
        days_with_data = len(daily)
        total_target = days_with_data * daily_target
        goal_pct = min(100, (total_cal / total_target) * 100) if total_target > 0 else 0

        return {
            'period_type': period_type,
            'total_calories': round(total_cal, 1),
            'session_count': len(sessions),
            'total_duration_min': round(total_duration, 1),
            'avg_met': round(avg_met, 2),
            'avg_hr': round(avg_hr, 1),
            'avg_form_score': round(avg_form, 1),
            'goal_achievement_pct': round(goal_pct, 1),
            'sport_breakdown': {
                k: {
                    'name': v['name'],
                    'count': v['count'],
                    'calories': round(v['calories'], 1),
                    'duration': round(v['duration'], 1)
                }
                for k, v in sorted_sports
            },
            'daily_breakdown': daily_list
        }

    def _generate_summary(self, cur, prev, cal_change, count_change) -> str:
        """
        生成趋势总结文字。
        [待验证] 变化百分比阈值（15%/10%）为经验设定，需根据用户反馈调整。
        """
        if cal_change > 15 and count_change > 10:
            return "本周表现优异！运动量和消耗双双提升，继续保持！"
        elif cal_change > 15:
            return "运动效率提升明显，单次消耗增加，动作可能更标准了。"
        elif count_change > 10:
            return "运动频率增加，习惯正在养成，注意避免过度训练。"
        elif cal_change < -15:
            return "本周运动量有所下降，是否需要调整目标或休息？"
        else:
            return "运动表现平稳，保持当前节奏即可。"

    def generate_mock_sessions(self, days: int = 30) -> List[SessionRecord]:
        """生成模拟历史数据，用于自测"""
        import random
        random.seed(42)

        sports = [
            ('pushup_standard', '标准俯卧撑', 3.8),
            ('situp_standard', '标准仰卧起坐', 2.8),
            ('squat_standard', '标准深蹲', 5.0),
            ('jumping_jack', '开合跳', 8.0),
            ('rope_skip', '跳绳', 12.3),
        ]

        sessions = []
        base_date = datetime.now() - timedelta(days=days)

        for day in range(days):
            # 随机决定是否运动 (70%概率)
            if random.random() > 0.3:
                num_sessions = random.randint(1, 2)
                for _ in range(num_sessions):
                    sport = random.choice(sports)
                    duration = random.randint(15, 45)
                    # 模拟渐进提升
                    progress_factor = 1.0 + (day / days) * 0.2
                    met = sport[2] * progress_factor * random.uniform(0.9, 1.1)
                    cal = (met * 3.5 * self.weight / 200) * duration
                    hr = int(120 + random.randint(-10, 30) + day * 0.3)
                    hr = min(hr, self.max_hr - 10)

                    sessions.append(SessionRecord(
                        session_id=f"sess_{day:03d}_{random.randint(1000,9999)}",
                        timestamp=(base_date + timedelta(days=day, hours=random.randint(6, 21))).isoformat(),
                        sport_id=sport[0],
                        sport_name=sport[1],
                        duration_min=duration,
                        total_calories=round(cal, 2),
                        avg_hr=hr,
                        avg_met=round(met, 2),
                        max_hr=hr + random.randint(5, 15),
                        form_score=round(random.uniform(60, 95), 1)
                    ))

        return sessions


# ============================================================
# 使用示例
# ============================================================
if __name__ == '__main__':
    print("=== 长期趋势分析引擎自测 ===\n")

    analyzer = TrendAnalyzer(user_weight_kg=70, user_max_hr=195)

    # 生成30天模拟数据
    sessions = analyzer.generate_mock_sessions(days=30)
    print(f"生成模拟数据: {len(sessions)} 条记录\n")

    # 本周分析
    weekly = analyzer.analyze_weekly(sessions)
    print(f"【本周统计】")
    print(f"  总消耗: {weekly['total_calories']} kcal")
    print(f"  运动次数: {weekly['session_count']}")
    print(f"  平均MET: {weekly['avg_met']}")
    print(f"  目标达成率: {weekly['goal_achievement_pct']}%")
    print(f"  运动分布: {list(weekly['sport_breakdown'].keys())}")
    print()

    # 本月分析
    monthly = analyzer.analyze_monthly(sessions)
    print(f"【本月统计】")
    print(f"  总消耗: {monthly['total_calories']} kcal")
    print(f"  运动次数: {monthly['session_count']}")
    print(f"  平均动作标准度: {monthly['avg_form_score']}")
    print()

    # 周期对比 (模拟上周 vs 本周)
    prev_week_start = (datetime.now() - timedelta(days=14)).strftime('%Y-%m-%d')
    cur_week_start = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    prev = analyzer.analyze_weekly(sessions, week_start=prev_week_start)
    cur = analyzer.analyze_weekly(sessions, week_start=cur_week_start)
    comparison = analyzer.compare_periods(cur, prev)
    print(f"【周环比】")
    print(f"  消耗变化: {comparison['calories_change_pct']:+}% ({comparison['calories_trend']})")
    print(f"  次数变化: {comparison['count_change_pct']:+}% ({comparison['count_trend']})")
    print(f"  MET变化: {comparison['met_change_pct']:+}% ({comparison['met_trend']})")
    print(f"  总结: {comparison['summary_text']}")