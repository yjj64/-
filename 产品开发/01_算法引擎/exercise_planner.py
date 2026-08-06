#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
exercise_planner.py
运动系统面板 —— 自动运动规划引擎（规则引擎）

职责：
    根据用户身体数据与运动目标，自动计算每日需消耗能量，
    并基于 MET 数据库与约束条件生成可执行的运动清单。
    注意：这不是机器学习模型，而是规则引擎 + 启发式选择。

输入：
    - 身体数据：性别、年龄、身高、体重、活动水平、静息心率（可选）
    - 运动目标：减脂/增肌/维持、目标值、周期天数
    - 约束：每周运动天数、单次最长时长、偏好运动类型（可选）

输出：
    - 每日目标消耗
    - 每周运动计划（运动类型 + 单次时长 + 预计消耗）
    - 计划可行性评估与风险提示

说明：
    本模型基于 calorie_engine.py 与 met_database.json 构建。
    所有 MET 值、BMR/TDEE 系数、减脂 7700 kcal/kg 等均为 [待验证] 参数。
"""

import json
import os
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from calorie_engine import CalorieEngine, UserProfile


@dataclass
class PlanConstraint:
    """运动计划约束条件。"""
    days_per_week: int = 4              # 每周运动天数
    max_minutes_per_session: int = 60   # 单次最长时长（分钟）
    min_minutes_per_session: int = 15   # 单次最短时长（分钟）
    preferred_categories: List[str] = field(default_factory=list)  # 偏好类别
    avoid_exercises: List[str] = field(default_factory=list)       # 避开某些运动


@dataclass
class PlannedExercise:
    """计划中的单次运动。"""
    exercise_key: str
    name: str
    category: str
    met_base: float
    duration_min: int
    estimated_kcal: float
    intensity_hint: str


@dataclass
class WeeklyPlan:
    """一周运动计划。"""
    daily_target_kcal: float
    weekly_target_kcal: float
    days_per_week: int
    sessions: List[PlannedExercise]
    total_weekly_kcal: float
    feasibility: str
    risk_notes: List[str]


class ExercisePlanner:
    """自动运动规划引擎（规则引擎，非 AI 模型）。"""

    # 运动类别偏好映射：用于确保每周计划有一定多样性
    CATEGORY_BALANCE = {
        "自重训练": 0.4,
        "有氧训练": 0.35,
        "器械训练": 0.25,
    }

    def __init__(self, met_db_path: Optional[str] = None):
        self.engine = CalorieEngine()
        if met_db_path is None:
            met_db_path = os.path.join(os.path.dirname(__file__), "met_database.json")
        with open(met_db_path, "r", encoding="utf-8") as f:
            self.met_db = json.load(f)

    def calculate_targets(
        self,
        profile: UserProfile,
        goal_type: str,
        target_value: float,
        period_days: int,
        daily_surplus: int = 400,
    ) -> Dict:
        """计算目标总消耗与每日目标。"""
        total = self.engine.target_total_calories(
            profile, goal_type, target_value, period_days, daily_surplus
        )
        daily = self.engine.daily_target(profile, total, period_days)
        return {
            "bmr": round(self.engine.bmr_mifflin_st_jeor(profile), 1),
            "tdee": round(self.engine.tdee(profile), 1),
            "total_target_kcal": round(total, 1),
            "daily_target_kcal": round(daily, 1),
            "period_days": period_days,
            "goal_type": goal_type,
        }

    def _select_exercises(self, constraint: PlanConstraint) -> List[Tuple[str, dict]]:
        """根据约束筛选可用的运动。"""
        candidates = []
        for key, ex in self.met_db["exercises"].items():
            if key in constraint.avoid_exercises:
                continue
            if constraint.preferred_categories and ex["category"] not in constraint.preferred_categories:
                continue
            candidates.append((key, ex))
        return candidates

    def _estimate_kcal(self, exercise_key: str, duration_min: int, weight_kg: float) -> float:
        """
        按 MET 基准值估算一次运动消耗（不使用心率修正，做计划时按保守估计）。
        公式：kcal = MET × 3.5 × 体重 / 200 × 分钟
        """
        met = self.met_db["exercises"][exercise_key]["met_base"]
        return met * 3.5 * weight_kg / 200 * duration_min

    def _intensity_hint(self, met: float) -> str:
        """根据 MET 给出强度提示。"""
        if met < 3.0:
            return "低强度，适合热身或恢复日"
        if met < 6.0:
            return "中等强度，可持续进行"
        if met < 9.0:
            return "高强度，注意心率控制"
        return "极高强度，建议有运动基础者进行"

    def generate_weekly_plan(
        self,
        profile: UserProfile,
        goal_type: str,
        target_value: float,
        period_days: int,
        constraint: Optional[PlanConstraint] = None,
        daily_surplus: int = 400,
    ) -> WeeklyPlan:
        """
        生成一周运动计划。

        策略：
        1. 计算每日目标消耗；
        2. 将每周目标按运动天数拆分；
        3. 每次运动不超过 max_minutes_per_session；
        4. 优先选择 MET 适中的运动，保证可完成性；
        5. 同一周内尽量覆盖不同类别，避免单一动作过度使用。
        """
        if constraint is None:
            constraint = PlanConstraint()

        targets = self.calculate_targets(profile, goal_type, target_value, period_days, daily_surplus)
        daily_target = targets["daily_target_kcal"]
        weekly_target = daily_target * 7
        active_days = constraint.days_per_week

        # 每次运动建议消耗 = 周目标 / 运动天数
        kcal_per_session = weekly_target / active_days

        candidates = self._select_exercises(constraint)
        if not candidates:
            raise ValueError("没有符合约束的运动可选，请检查偏好类别或排除项。")

        # 按 MET 从低到高排序，优先安排可持续的动作
        candidates.sort(key=lambda x: x[1]["met_base"])

        sessions: List[PlannedExercise] = []
        risk_notes: List[str] = []
        total_weekly_kcal = 0.0

        # 每周安排 active_days 次训练
        for day in range(active_days):
            remaining_kcal = kcal_per_session
            day_sessions: List[PlannedExercise] = []

            # 每次训练由 1 个主项 + 可选低强度补充组成
            # 先选主项：优先变化，避免连续两天同一动作
            previous_keys = [s.exercise_key for s in sessions[-3:]]
            available = [c for c in candidates if c[0] not in previous_keys]
            if not available:
                available = candidates

            # 选择 MET 适中、能在 max_minutes 内完成目标的动作
            best = None
            for key, ex in available:
                met = ex["met_base"]
                # 计算完成本次目标所需时长
                needed_min = remaining_kcal * 200 / (met * 3.5 * profile.weight_kg)
                if needed_min <= constraint.max_minutes_per_session:
                    best = (key, ex, needed_min)
                    break

            if best is None:
                # 即使最大时长也不够，选 MET 最高的动作做到最长
                key, ex = max(available, key=lambda x: x[1]["met_base"])
                best = (key, ex, constraint.max_minutes_per_session)
                risk_notes.append(
                    f"第 {day + 1} 次训练：单次最大时长仍无法完成目标消耗，"
                    "建议拆分为一天两练或降低每日目标。"
                )

            key, ex, duration = best
            duration = max(constraint.min_minutes_per_session, int(round(duration)))
            duration = min(duration, constraint.max_minutes_per_session)

            kcal = self._estimate_kcal(key, duration, profile.weight_kg)
            day_sessions.append(PlannedExercise(
                exercise_key=key,
                name=ex["name"],
                category=ex["category"],
                met_base=ex["met_base"],
                duration_min=duration,
                estimated_kcal=round(kcal, 1),
                intensity_hint=self._intensity_hint(ex["met_base"]),
            ))
            total_weekly_kcal += kcal

            # 如果主项未完成目标，尝试加一个低强度补充动作
            remaining_after_main = kcal_per_session - kcal
            if remaining_after_main > 20:
                # 选一个不同类别的低强度动作
                low_intensity = [c for c in candidates
                                 if c[0] != key and c[1]["met_base"] < 5.0]
                if low_intensity:
                    key2, ex2 = random.choice(low_intensity)
                    needed2 = remaining_after_main * 200 / (ex2["met_base"] * 3.5 * profile.weight_kg)
                    duration2 = max(constraint.min_minutes_per_session,
                                    min(int(round(needed2)), constraint.max_minutes_per_session))
                    kcal2 = self._estimate_kcal(key2, duration2, profile.weight_kg)
                    day_sessions.append(PlannedExercise(
                        exercise_key=key2,
                        name=ex2["name"],
                        category=ex2["category"],
                        met_base=ex2["met_base"],
                        duration_min=duration2,
                        estimated_kcal=round(kcal2, 1),
                        intensity_hint=self._intensity_hint(ex2["met_base"]),
                    ))
                    total_weekly_kcal += kcal2

            sessions.extend(day_sessions)

        # 可行性评估
        avg_session_kcal = total_weekly_kcal / active_days if active_days else 0
        feasibility = self._evaluate_feasibility(
            avg_session_kcal, constraint.max_minutes_per_session, active_days
        )

        if active_days > 6:
            risk_notes.append("每周运动天数超过 6 天，建议安排至少 1 天完全休息。")
        if constraint.max_minutes_per_session > 90:
            risk_notes.append("单次训练时长超过 90 分钟，初学者建议控制在 45–60 分钟。")

        return WeeklyPlan(
            daily_target_kcal=round(daily_target, 1),
            weekly_target_kcal=round(weekly_target, 1),
            days_per_week=active_days,
            sessions=sessions,
            total_weekly_kcal=round(total_weekly_kcal, 1),
            feasibility=feasibility,
            risk_notes=risk_notes,
        )

    @staticmethod
    def _evaluate_feasibility(avg_session_kcal: float, max_min: int, days_per_week: int) -> str:
        """根据平均单次消耗与时长评估计划可行性。"""
        if avg_session_kcal > 600 or max_min > 75:
            return "偏高，建议拆分训练或延长周期"
        if days_per_week >= 6 and avg_session_kcal > 400:
            return "中高，适合有运动基础者"
        if avg_session_kcal <= 300 and days_per_week <= 5:
            return "合理，适合初学者"
        return "中等，多数人可完成"

    def plan_to_dict(self, plan: WeeklyPlan) -> Dict:
        """将计划转为可序列化的字典。"""
        return {
            "daily_target_kcal": plan.daily_target_kcal,
            "weekly_target_kcal": plan.weekly_target_kcal,
            "days_per_week": plan.days_per_week,
            "total_weekly_kcal": plan.total_weekly_kcal,
            "feasibility": plan.feasibility,
            "risk_notes": plan.risk_notes,
            "sessions": [
                {
                    "exercise_key": s.exercise_key,
                    "name": s.name,
                    "category": s.category,
                    "met_base": s.met_base,
                    "duration_min": s.duration_min,
                    "estimated_kcal": s.estimated_kcal,
                    "intensity_hint": s.intensity_hint,
                }
                for s in plan.sessions
            ],
        }


def interactive_demo():
    """交互式示例：输入身体数据与目标，输出运动清单。"""
    planner = ExercisePlanner()

    # 示例用户：28 岁男性，70kg，175cm，久坐，目标减脂 3kg/60 天
    profile = UserProfile(
        gender="male",
        age=28,
        height_cm=175.0,
        weight_kg=70.0,
        resting_hr=65,
        activity_level="sedentary",
    )

    constraint = PlanConstraint(
        days_per_week=4,
        max_minutes_per_session=40,
        min_minutes_per_session=15,
    )

    plan = planner.generate_weekly_plan(
        profile=profile,
        goal_type="fat_loss",
        target_value=3.0,
        period_days=60,
        constraint=constraint,
    )

    print("=== 自动运动规划结果 ===\n")
    targets = planner.calculate_targets(profile, "fat_loss", 3.0, 60)
    print(f"BMR: {targets['bmr']} kcal/day")
    print(f"TDEE: {targets['tdee']} kcal/day")
    print(f"目标总消耗: {targets['total_target_kcal']} kcal")
    print(f"每日目标消耗: {plan.daily_target_kcal} kcal")
    print(f"每周运动天数: {plan.days_per_week} 天")
    print(f"预计每周消耗: {plan.total_weekly_kcal} kcal")
    print(f"可行性评估: {plan.feasibility}")
    if plan.risk_notes:
        print("\n风险提示:")
        for note in plan.risk_notes:
            print(f"  [风险提示] {note}")

    print("\n每周运动清单:")
    for i, s in enumerate(plan.sessions, 1):
        print(f"\n训练 {i}: {s.name}")
        print(f"  类别: {s.category} | MET: {s.met_base}")
        print(f"  时长: {s.duration_min} 分钟")
        print(f"  预计消耗: {s.estimated_kcal} kcal")
        print(f"  强度提示: {s.intensity_hint}")

    # 保存为 JSON
    output_path = os.path.join(os.path.dirname(__file__), "sample_weekly_plan.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(planner.plan_to_dict(plan), f, ensure_ascii=False, indent=2)
    print(f"\n计划已保存: {output_path}")


if __name__ == "__main__":
    interactive_demo()
