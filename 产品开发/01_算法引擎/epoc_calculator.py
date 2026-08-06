#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
epoc_calculator.py
运动系统面板 —— EPOC (运动后过量氧耗) 计算模型

职责：
    基于运动强度、时长、用户体质，估算运动结束后持续燃脂的
    过量氧耗效应，用于面板显示"你的身体仍在燃烧"。

科学背景：
    EPOC 指运动结束后，身体为恢复稳态而持续消耗氧气的现象。
    高强度/长时间运动产生的 EPOC 更显著，文献报道可持续数小时至 48 小时
    （TeamUp 2024; EBSCO 2025），但通常集中在 12–24 小时。本模型为简化估算。

[待验证]：
    以下公式与系数基于运动生理学文献的简化模型，
    具体数值（如 EPOC 持续时间、强度系数）需在 Phase 3 通过
    真实实验（运动后代谢率监测）校准。
"""

import math
from typing import Dict, Optional
from dataclasses import dataclass


@dataclass
class EPOCResult:
    """EPOC 计算结果"""
    total_epoc_calories: float      # EPOC 总消耗 (kcal)
    duration_minutes: float           # EPOC 持续时间 (分钟)
    peak_excess_met: float            # 峰值过量 MET
    recovery_curve: list              # 恢复曲线 [{minute, excess_met, cumulative_cal}, ...]
    equivalent_description: str       # 等效描述


class EPOCCalculator:
    """
    EPOC 计算引擎

    核心模型 (简化版):
        EPOC 总消耗 ∝ 运动平均MET × 运动时长 × 用户体重因子 × 体质系数

    [待验证]：以下系数均为初步假设，需实验校准。
    """

    # EPOC 强度系数 [待验证]
    # 基于运动平均MET值，决定 EPOC 的"强度倍数"
    INTENSITY_MULTIPLIERS = {
        'low': {'met_threshold': (1.0, 3.0), 'multiplier': 0.05, 'duration_factor': 30},
        'moderate': {'met_threshold': (3.0, 6.0), 'multiplier': 0.10, 'duration_factor': 45},
        'high': {'met_threshold': (6.0, 9.0), 'multiplier': 0.18, 'duration_factor': 60},
        'extreme': {'met_threshold': (9.0, 20.0), 'multiplier': 0.30, 'duration_factor': 90},
    }

    # 体质系数 [待验证]
    # 反映用户身体恢复能力，训练有素者 EPOC 效率更高但持续时间可能更短
    FITNESS_FACTORS = {
        'beginner': 1.20,      # 初学者：EPOC 更明显（恢复慢）
        'intermediate': 1.00,    # 中级：标准
        'advanced': 0.85,       # 高级：恢复快，EPOC 略低
    }

    def __init__(self, user_fitness_level: str = 'intermediate'):
        self.fitness_factor = self.FITNESS_FACTORS.get(user_fitness_level, 1.0)

    def calculate(
        self,
        avg_met: float,
        exercise_duration_min: float,
        weight_kg: float,
        max_hr: int,
        avg_hr: float
    ) -> EPOCResult:
        """
        计算 EPOC

        Args:
            avg_met: 运动平均 MET 值
            exercise_duration_min: 运动时长 (分钟)
            weight_kg: 用户体重 (kg)
            max_hr: 最大心率
            avg_hr: 平均心率
        """
        # 1. 判定强度等级
        intensity_level = self._classify_intensity(avg_met)
        intensity_cfg = self.INTENSITY_MULTIPLIERS[intensity_level]

        # 2. 基础 EPOC 计算 [待验证]
        # 公式: EPOC = 运动消耗 × 强度倍数 × 体质系数
        exercise_calories = (avg_met * 3.5 * weight_kg / 200) * exercise_duration_min
        epoc_ratio = intensity_cfg['multiplier'] * self.fitness_factor
        total_epoc_cal = exercise_calories * epoc_ratio

        # 3. EPOC 持续时间 [待验证]
        # 基础时长 + 运动时长加成（运动越久，EPOC 越长）
        base_duration = intensity_cfg['duration_factor']
        duration_bonus = math.log1p(exercise_duration_min) * 10  # 对数增长
        total_duration = (base_duration + duration_bonus) * self.fitness_factor
        total_duration = max(15, min(240, total_duration))  # 限制在 15-240 分钟

        # 4. 恢复曲线 (指数衰减) [待验证]
        # excess_met(t) = peak * exp(-t / tau)
        peak_excess_met = (avg_met - 1.0) * 0.3 * self.fitness_factor
        peak_excess_met = max(0.1, peak_excess_met)
        tau = total_duration / 3.0  # 时间常数

        recovery_curve = []
        cumulative = 0.0
        for minute in range(0, int(total_duration) + 1, 5):  # 每5分钟一个点
            excess_met = peak_excess_met * math.exp(-minute / tau)
            cal_per_min = (excess_met * 3.5 * weight_kg / 200)
            cumulative += cal_per_min * 5
            recovery_curve.append({
                'minute': minute,
                'excess_met': round(excess_met, 2),
                'cumulative_calories': round(cumulative, 2)
            })

        # 5. 等效描述
        equivalent = self._generate_description(total_epoc_cal, total_duration)

        return EPOCResult(
            total_epoc_calories=round(total_epoc_cal, 2),
            duration_minutes=round(total_duration, 1),
            peak_excess_met=round(peak_excess_met, 2),
            recovery_curve=recovery_curve,
            equivalent_description=equivalent
        )

    def _classify_intensity(self, avg_met: float) -> str:
        """根据平均MET判定强度等级"""
        for level, cfg in self.INTENSITY_MULTIPLIERS.items():
            low, high = cfg['met_threshold']
            if low <= avg_met < high:
                return level
        return 'extreme'

    def _generate_description(self, epoc_cal: float, duration: float) -> str:
        """生成等效描述"""
        if epoc_cal < 20:
            return f"运动后身体将持续燃烧约 {epoc_cal:.0f} kcal，相当于慢走 {epoc_cal/3:.0f} 分钟"
        elif epoc_cal < 50:
            return f"运动后身体将持续燃烧约 {epoc_cal:.0f} kcal，相当于慢跑 {epoc_cal/8:.0f} 分钟"
        elif epoc_cal < 100:
            return f"运动后身体将持续燃烧约 {epoc_cal:.0f} kcal，燃脂效果持续 {duration:.0f} 分钟"
        else:
            return f"高强度后燃效应！身体将在 {duration:.0f} 分钟内持续燃烧约 {epoc_cal:.0f} kcal"

    def get_panel_data(self, result: EPOCResult) -> Dict:
        """转换为面板展示数据"""
        return {
            'epoc_total': result.total_epoc_calories,
            'epoc_duration': result.duration_minutes,
            'epoc_peak_met': result.peak_excess_met,
            'epoc_description': result.equivalent_description,
            'epoc_curve': result.recovery_curve,
            'display_text': f"🔥 后燃效应: +{result.total_epoc_calories:.0f} kcal ({result.duration_minutes:.0f}min)",
            'progress_bar_pct': min(100, (result.total_epoc_calories / 100) * 100)
        }


# ============================================================
# 使用示例
# ============================================================
if __name__ == '__main__':
    print("=== EPOC 后燃效应计算模型自测 ===\n")

    calculator = EPOCCalculator(user_fitness_level='intermediate')

    test_cases = [
        {'name': '轻度运动(散步)', 'met': 2.5, 'duration': 30, 'weight': 70},
        {'name': '中度运动(俯卧撑)', 'met': 4.5, 'duration': 30, 'weight': 70},
        {'name': '高强度(跳绳)', 'met': 12.0, 'duration': 20, 'weight': 70},
    ]

    for case in test_cases:
        result = calculator.calculate(
            avg_met=case['met'],
            exercise_duration_min=case['duration'],
            weight_kg=case['weight'],
            max_hr=195,
            avg_hr=140
        )
        print(f"【{case['name']}】")
        print(f"  运动消耗: {(case['met']*3.5*case['weight']/200)*case['duration']:.1f} kcal")
        print(f"  EPOC消耗: {result.total_epoc_calories:.1f} kcal")
        print(f"  持续时间: {result.duration_minutes:.0f} 分钟")
        print(f"  峰值过量MET: {result.peak_excess_met:.2f}")
        print(f"  {result.equivalent_description}")
        print()