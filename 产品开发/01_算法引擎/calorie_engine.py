#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calorie_engine.py
运动系统面板 —— 核心能量计算引擎（Phase 1 MVP）

职责：
    1. 个人档案建立（BMR / TDEE / 目标总消耗）
    2. 实时卡路里消耗计算（MET 基准 + 心率动态修正）
    3. 运动强度等级、心率区间、等效运动换算等衍生指标

重要提示：
    本文档中所有公式系数、MET 基准值、活动系数均为 [待验证] 参数。
    MET 基准值优先采用 ACSM 2011 Compendium of Physical Activities；
    Mifflin-St Jeor 公式在中国人群中可能高估 BMR（Camps SG, et al. 2016）；
    活动系数为常见 PAL 值，但可能高估实际 TDEE；
    所有参数需在 Phase 3 通过真实用户对照实验校准。
"""

import json
import math
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


def _load_met_database(path: Optional[str] = None) -> dict:
    """加载 MET 值数据库。"""
    if path is None:
        path = os.path.join(os.path.dirname(__file__), "met_database.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


MET_DB = _load_met_database()


@dataclass
class UserProfile:
    """用户个人档案。"""
    gender: str  # 'male' or 'female'
    age: int
    height_cm: float
    weight_kg: float
    resting_hr: Optional[int] = None
    body_fat_pct: Optional[float] = None
    activity_level: str = "sedentary"  # sedentary/light/moderate/high/very_high


@dataclass
class ExerciseSession:
    """一次运动会话的实时数据。"""
    exercise_key: str
    duration_minutes: float
    heart_rate_samples: List[int]  # 每分钟平均心率，或更细粒度样本
    weight_kg: Optional[float] = None  # 若为空则使用用户档案体重


class CalorieEngine:
    """卡路里与运动强度计算引擎。"""

    ACTIVITY_MULTIPLIERS = {
        # [待验证] 活动系数为常见 PAL（Physical Activity Level）值，广泛应用于 BMR/TDEE 估算；
        #          但 2026 年综述指出这些乘数可能系统性地高估实际 TDEE（KCALM 2026）。
        "sedentary": 1.20,
        "light": 1.375,
        "moderate": 1.55,
        "high": 1.725,
        "very_high": 1.90,
    }

    GOAL_TYPES = {"fat_loss", "muscle_gain", "maintenance"}

    def __init__(self, met_db: Optional[dict] = None):
        self.met_db = met_db or MET_DB

    # ------------------------------------------------------------------
    # 1. 目标总消耗计算
    # ------------------------------------------------------------------
    def bmr_mifflin_st_jeor(self, profile: UserProfile) -> float:
        """
        Mifflin-St Jeor 基础代谢率公式。
        [待验证] 研究表明该公式在中国人群中可能高估 BMR（Camps SG, Henry CJK. 2016.
        Estimation of basal metabolic rate in Chinese: are the current prediction
        equations applicable? Nutr J 15:62）。Phase 3 建议用本地数据校准。
        """
        s = 5 if profile.gender == "male" else -161
        return (
            10 * profile.weight_kg
            + 6.25 * profile.height_cm
            - 5 * profile.age
            + s
        )

    def tdee(self, profile: UserProfile) -> float:
        """每日总能量消耗 = BMR × 活动系数。"""
        multiplier = self.ACTIVITY_MULTIPLIERS.get(profile.activity_level, 1.2)
        return self.bmr_mifflin_st_jeor(profile) * multiplier

    def target_total_calories(
        self,
        profile: UserProfile,
        goal_type: str,
        target_value: float,
        period_days: int = 30,
        daily_surplus: int = 400,
    ) -> float:
        """
        根据目标类型生成目标总消耗。

        Args:
            goal_type: 'fat_loss' | 'muscle_gain' | 'maintenance'
            target_value: 减脂/增肌目标量（kg）或维持周期天数
            period_days: 目标周期天数
            daily_surplus: 增肌期每日热量盈余（kcal），[待验证]
        """
        if goal_type not in self.GOAL_TYPES:
            raise ValueError(f"不支持的目标类型: {goal_type}")

        if goal_type == "fat_loss":
            # [待验证] 7700 kcal/kg 为常用估算值，但实际减脂涉及水分、肌肉流失、
            #          代谢适应，Thomas DM 等（2014）认为该规则已显过时。
            return target_value * 7700
        if goal_type == "muscle_gain":
            # [待验证] 盈余量需根据训练强度个体化调整
            return period_days * daily_surplus
        # maintenance
        return self.tdee(profile) * period_days

    def daily_target(self, profile: UserProfile, total_target: float, period_days: int) -> float:
        """将目标总消耗拆分为每日目标。"""
        if period_days <= 0:
            raise ValueError("period_days 必须大于 0")
        return total_target / period_days

    # ------------------------------------------------------------------
    # 2. 心率区间与最大心率
    # ------------------------------------------------------------------
    @staticmethod
    def max_hr(profile: UserProfile) -> float:
        """
        最大心率估算（Fox 公式）。
        [待验证] 不同人群适用公式有差异，可替换为 Tanaka 或实测值。
        """
        return 220 - profile.age

    def hr_percentage(self, profile: UserProfile, hr: int) -> float:
        """当前心率占最大心率的百分比（HR%）。"""
        return hr / self.max_hr(profile)

    def hr_zone(self, profile: UserProfile, hr: int) -> str:
        """根据 HR% 返回心率区间名称。"""
        hr_pct = self.hr_percentage(profile, hr)
        if hr_pct < 0.50:
            return "静息"
        if hr_pct < 0.60:
            return "燃脂"
        if hr_pct < 0.75:
            return "有氧"
        if hr_pct < 0.85:
            return "无氧"
        return "极限"

    # ------------------------------------------------------------------
    # 3. 心率动态 MET 修正
    # ------------------------------------------------------------------
    def hr_adjusted_met(
        self,
        exercise_key: str,
        profile: UserProfile,
        current_hr: int,
    ) -> Tuple[float, Dict]:
        """
        基于心率百分比对 MET 基准值进行动态修正。

        修正逻辑：
            expected_mid = 该运动预期心率区间的中点
            delta_hr_pct = HR% - expected_mid
            adjustment = clamp(delta_hr_pct / bandwidth * sensitivity, -clamp, +clamp)
            MET_adj = MET_base + adjustment

        [待验证] sensitivity=0.5, bandwidth=0.1, clamp=2.0 为初步设定值。
        """
        exercise = self.met_db["exercises"].get(exercise_key)
        if exercise is None:
            raise ValueError(f"未知运动类型: {exercise_key}")

        met_base = exercise["met_base"]
        hr_range = exercise["expected_hr_range"]
        expected_mid = (hr_range["min"] + hr_range["max"]) / 2

        hr_pct = self.hr_percentage(profile, current_hr)
        delta = hr_pct - expected_mid

        params = self.met_db["hr_correction_params"]
        sensitivity = params["sensitivity"]
        bandwidth = params["bandwidth"]
        clamp_limit = params["clamp_limit"]

        adjustment = max(-clamp_limit, min(clamp_limit, delta / bandwidth * sensitivity))
        met_adj = met_base + adjustment
        # MET 不应低于 1.0（静息代谢当量）
        met_adj = max(1.0, met_adj)

        return met_adj, {
            "met_base": met_base,
            "hr_pct": round(hr_pct, 3),
            "expected_mid": expected_mid,
            "delta_hr_pct": round(delta, 3),
            "adjustment": round(adjustment, 3),
            "met_adjusted": round(met_adj, 3),
        }

    # ------------------------------------------------------------------
    # 4. 实时卡路里消耗
    # ------------------------------------------------------------------
    def calories_per_minute(
        self,
        exercise_key: str,
        profile: UserProfile,
        current_hr: int,
        weight_kg: Optional[float] = None,
    ) -> Tuple[float, Dict]:
        """
        计算当前分钟卡路里消耗。
        公式：kcal/min = MET × 3.5 × 体重(kg) / 200
        [待验证] 3.5 ml/kg/min 为氧气消耗常数，200 为换算系数。
        """
        met_adj, debug = self.hr_adjusted_met(exercise_key, profile, current_hr)
        w = weight_kg if weight_kg is not None else profile.weight_kg
        kcal_min = met_adj * 3.5 * w / 200
        return kcal_min, debug

    def session_summary(
        self,
        profile: UserProfile,
        session: ExerciseSession,
    ) -> Dict:
        """汇总一次运动会话的卡路里与强度信息。"""
        samples = session.heart_rate_samples
        if not samples:
            raise ValueError("心率样本不能为空")

        weight = session.weight_kg or profile.weight_kg
        exercise = self.met_db["exercises"][session.exercise_key]

        total_kcal = 0.0
        per_minute = []
        for hr in samples:
            kcal, debug = self.calories_per_minute(
                session.exercise_key, profile, hr, weight
            )
            total_kcal += kcal
            per_minute.append({
                "hr": hr,
                "hr_zone": self.hr_zone(profile, hr),
                "kcal_min": round(kcal, 2),
                **debug,
            })

        avg_hr = sum(samples) / len(samples)
        max_hr_sample = max(samples)
        min_hr_sample = min(samples)

        # 时长若与样本数不一致，按样本数折算每分钟消耗
        duration_factor = session.duration_minutes / len(samples)
        total_kcal = total_kcal * duration_factor

        return {
            "exercise_name": exercise["name"],
            "duration_minutes": session.duration_minutes,
            "sample_count": len(samples),
            "avg_hr": round(avg_hr, 1),
            "max_hr": max_hr_sample,
            "min_hr": min_hr_sample,
            "total_kcal": round(total_kcal, 2),
            "avg_kcal_min": round(total_kcal / session.duration_minutes, 2) if session.duration_minutes else 0,
            "per_minute": per_minute,
        }

    # ------------------------------------------------------------------
    # 5. 等效运动换算
    # ------------------------------------------------------------------
    def equivalent_exercise(
        self,
        kcal: float,
        profile_weight_kg: float,
        ref_key: str = "jogging",
    ) -> Dict:
        """将卡路里消耗换算为等效运动时长。"""
        ref = self.met_db["equivalent_exercises"].get(ref_key)
        if ref is None:
            raise ValueError(f"未知等效运动: {ref_key}")
        # kcal = MET × 3.5 × weight / 200 × minutes  =>  minutes = kcal × 200 / (MET × 3.5 × weight)
        minutes = kcal * 200 / (ref["met"] * 3.5 * profile_weight_kg)
        return {
            "exercise_name": ref["name"],
            "equivalent_minutes": round(minutes, 1),
        }

    # ------------------------------------------------------------------
    # 6. 进度与强度等级
    # ------------------------------------------------------------------
    @staticmethod
    def intensity_level(avg_hr_pct: float) -> str:
        """根据平均心率百分比给出强度等级。"""
        if avg_hr_pct < 0.50:
            return "低"
        if avg_hr_pct < 0.70:
            return "中"
        if avg_hr_pct < 0.85:
            return "高"
        return "极高"

    def progress(self, current_kcal: float, target_kcal: float) -> Dict:
        """目标完成进度。"""
        pct = min(100.0, (current_kcal / target_kcal * 100)) if target_kcal else 0.0
        return {
            "current_kcal": round(current_kcal, 2),
            "target_kcal": round(target_kcal, 2),
            "percentage": round(pct, 2),
            "remaining_kcal": round(max(0, target_kcal - current_kcal), 2),
        }


# --------------------------------------------------------------------
# 自包含示例
# --------------------------------------------------------------------
def demo():
    engine = CalorieEngine()

    profile = UserProfile(
        gender="male",
        age=28,
        height_cm=175.0,
        weight_kg=70.0,
        resting_hr=65,
        activity_level="moderate",
    )

    print("=== 个人档案与目标 ===")
    print(f"BMR: {engine.bmr_mifflin_st_jeor(profile):.1f} kcal/day")
    print(f"TDEE: {engine.tdee(profile):.1f} kcal/day")

    fat_loss_target = engine.target_total_calories(profile, "fat_loss", target_value=3.0)
    print(f"减脂 3kg 目标总消耗: {fat_loss_target:.0f} kcal")
    print(f"日均目标: {engine.daily_target(profile, fat_loss_target, 60):.0f} kcal/day")

    print("\n=== 实时运动监测（跳绳 10 分钟） ===")
    # 模拟 10 分钟跳绳，心率逐渐上升
    hr_samples = [110, 125, 140, 155, 165, 170, 172, 168, 165, 160]
    session = ExerciseSession(
        exercise_key="rope_skip",
        duration_minutes=10,
        heart_rate_samples=hr_samples,
    )
    summary = engine.session_summary(profile, session)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    print("\n=== 等效运动换算 ===")
    eq = engine.equivalent_exercise(summary["total_kcal"], profile.weight_kg)
    print(f"本次消耗 ≈ {eq['exercise_name']} {eq['equivalent_minutes']} 分钟")


if __name__ == "__main__":
    demo()
