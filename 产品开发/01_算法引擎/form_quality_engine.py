#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
form_quality_engine.py
运动系统面板 —— 动作标准度评分引擎

职责：
    基于心率稳定性与加速度节律性，综合评估一次运动会话的动作标准度。

评估维度：
    1. 心率稳定性（50% 权重）：标准动作心率应呈阶梯式平稳上升，波动较小。
    2. 加速度节律性（50% 权重）：标准动作加速度波形应具有强周期性。

说明：
    所有阈值与权重均为 [待验证]，需通过真实标准/非标准动作数据训练校准。
"""

import math
import random
from typing import Dict, List, Optional

import numpy as np


class FormQualityEngine:
    """动作标准度评分引擎。"""

    # [待验证] 权重与阈值
    WEIGHT_HR_STABILITY = 0.5
    WEIGHT_ACCEL_RHYTHM = 0.5

    def __init__(self):
        pass

    # ------------------------------------------------------------------
    # 1. 心率稳定性评分
    # ------------------------------------------------------------------
    @staticmethod
    def hr_stability_score(hr_samples: List[int]) -> Dict:
        """
        通过心率序列的变异系数（CV）评估稳定性。
        CV = 标准差 / 均值
        越小的 CV 越稳定。
        """
        if not hr_samples or len(hr_samples) < 2:
            return {"score": 0, "cv": None, "note": "心率样本不足"}

        arr = np.array(hr_samples, dtype=float)
        mean = arr.mean()
        std = arr.std()
        cv = std / mean if mean > 0 else 0

        # [待验证] 将 CV 映射到 0–100 分
        # 经验：CV < 0.05 非常稳定，CV > 0.20 极不稳定
        if cv <= 0.05:
            score = 100
        elif cv >= 0.25:
            score = 0
        else:
            score = int(100 * (0.25 - cv) / (0.25 - 0.05))

        return {
            "score": max(0, min(100, score)),
            "cv": round(float(cv), 4),
            "mean_hr": round(float(mean), 1),
            "std_hr": round(float(std), 2),
        }

    # ------------------------------------------------------------------
    # 2. 加速度节律性评分
    # ------------------------------------------------------------------
    @staticmethod
    def accel_rhythm_score(accel_magnitude: List[float]) -> Dict:
        """
        通过自相关函数（ACF）评估加速度波形的节律性。
        返回第一显著峰值处的自相关值作为节律性指标。
        """
        if not accel_magnitude or len(accel_magnitude) < 10:
            return {"score": 0, "acf_peak": None, "note": "加速度样本不足"}

        arr = np.array(accel_magnitude, dtype=float)
        arr = arr - arr.mean()

        # 计算自相关
        n = len(arr)
        corr = np.correlate(arr, arr, mode="full")[n - 1 :]
        corr = corr / corr[0] if corr[0] != 0 else corr

        # 寻找第一个显著峰值（排除 lag=0）
        # [待验证] 最小 lag 根据运动频率设定，假设每组动作 1–3 秒，采样率 10Hz
        min_lag = 10
        max_lag = min(len(corr) // 2, 90)
        if max_lag <= min_lag:
            return {"score": 0, "acf_peak": None, "note": "样本过短，无法计算周期"}

        peak_lag = int(np.argmax(corr[min_lag:max_lag])) + min_lag
        peak_value = float(corr[peak_lag])

        # [待验证] 峰值 > 0.6 认为节律性良好
        score = int(max(0, min(100, peak_value * 100)))

        return {
            "score": score,
            "acf_peak": round(peak_value, 3),
            "peak_lag": peak_lag,
        }

    # ------------------------------------------------------------------
    # 3. 综合评分
    # ------------------------------------------------------------------
    def evaluate(
        self,
        hr_samples: Optional[List[int]] = None,
        accel_magnitude: Optional[List[float]] = None,
    ) -> Dict:
        """
        综合评估动作标准度。
        若缺少某一维度数据，则仅使用可用维度，并调整权重。
        """
        hr_result = {"score": 50, "note": "无心率数据"}
        accel_result = {"score": 50, "note": "无加速度数据"}

        has_hr = hr_samples is not None and len(hr_samples) >= 2
        has_accel = accel_magnitude is not None and len(accel_magnitude) >= 10

        if has_hr:
            hr_result = self.hr_stability_score(hr_samples)
        if has_accel:
            accel_result = self.accel_rhythm_score(accel_magnitude)

        # 动态权重
        if has_hr and has_accel:
            total_weight = self.WEIGHT_HR_STABILITY + self.WEIGHT_ACCEL_RHYTHM
            combined = (
                hr_result["score"] * self.WEIGHT_HR_STABILITY
                + accel_result["score"] * self.WEIGHT_ACCEL_RHYTHM
            ) / total_weight
        elif has_hr:
            combined = hr_result["score"]
        elif has_accel:
            combined = accel_result["score"]
        else:
            combined = 0

        return {
            "overall_score": round(combined, 1),
            "level": self._score_level(combined),
            "hr_stability": hr_result,
            "accel_rhythm": accel_result,
        }

    @staticmethod
    def _score_level(score: float) -> str:
        """将分数转换为等级建议。"""
        if score >= 85:
            return "优秀"
        if score >= 70:
            return "良好"
        if score >= 55:
            return "一般"
        if score >= 40:
            return "需改进"
        return "动作不标准"


# --------------------------------------------------------------------
# 自包含示例
# --------------------------------------------------------------------
def demo():
    engine = FormQualityEngine()

    # 标准动作：心率稳定上升，加速度周期性强
    hr_standard = [90, 95, 102, 110, 118, 125, 130, 132, 135, 138]
    accel_standard = []
    for i in range(100):
        accel_standard.append(1.0 + 0.5 * math.sin(2 * math.pi * i / 20) + random.gauss(0, 0.05))

    # 非标准动作：心率波动大，加速度紊乱
    hr_poor = [90, 115, 100, 130, 110, 145, 120, 150, 125, 160]
    accel_poor = [random.gauss(1.0, 0.4) for _ in range(100)]

    print("=== 标准动作评估 ===")
    print(engine.evaluate(hr_standard, accel_standard))

    print("\n=== 非标准动作评估 ===")
    print(engine.evaluate(hr_poor, accel_poor))


if __name__ == "__main__":
    demo()
