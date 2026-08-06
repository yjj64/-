#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_data_generator.py
运动系统面板 —— 模拟测试数据集生成器

用途：
    生成 100 个虚拟用户及若干运动会话数据，用于：
    1. 算法自测与边界验证
    2. Web 原型演示数据
    3. 向技术合伙人展示数据格式

说明：
    所有 MET 值与修正系数均为 [待验证]，模拟数据不代表真实用户表现。
"""

import json
import os
import random
import uuid
from datetime import datetime, timedelta
from typing import List

from calorie_engine import CalorieEngine, ExerciseSession, UserProfile


OUTPUT_DIR = os.path.dirname(__file__)
MOCK_USER_COUNT = 100


def _random_choice(weights: dict):
    """按权重随机选择 key。"""
    keys = list(weights.keys())
    vals = list(weights.values())
    return random.choices(keys, weights=vals, k=1)[0]


def generate_user(idx: int) -> UserProfile:
    """生成一个随机用户档案。"""
    gender = random.choice(["male", "female"])
    age = random.randint(18, 40)
    height_cm = random.gauss(170 if gender == "male" else 160, 7)
    weight_kg = random.gauss(70 if gender == "male" else 55, 10)
    resting_hr = random.randint(55, 75)
    activity_level = _random_choice({
        "sedentary": 0.25,
        "light": 0.30,
        "moderate": 0.30,
        "high": 0.12,
        "very_high": 0.03,
    })
    return UserProfile(
        gender=gender,
        age=age,
        height_cm=round(height_cm, 1),
        weight_kg=round(weight_kg, 1),
        resting_hr=resting_hr,
        activity_level=activity_level,
    )


def generate_session(
    engine: CalorieEngine,
    user: UserProfile,
    exercise_key: str,
    base_date: datetime,
) -> dict:
    """生成一次随机运动会话。"""
    exercise = engine.met_db["exercises"][exercise_key]
    duration_min = random.randint(10, 45)

    # 在心率预期区间内随机生成一个稳定心率，加入小幅波动
    mid = (exercise["expected_hr_range"]["min"] + exercise["expected_hr_range"]["max"]) / 2
    max_hr = engine.max_hr(user)
    base_hr = int(max_hr * mid)

    hr_samples = []
    for i in range(duration_min):
        # 模拟轻微上升再平稳
        trend = int(5 * (i / duration_min))
        noise = random.randint(-5, 5)
        hr = max(80, min(195, base_hr + trend + noise))
        hr_samples.append(hr)

    session = ExerciseSession(
        exercise_key=exercise_key,
        duration_minutes=duration_min,
        heart_rate_samples=hr_samples,
    )
    summary = engine.session_summary(user, session)

    started_at = base_date + timedelta(minutes=random.randint(0, 120))
    return {
        "id": str(uuid.uuid4()),
        "user_id": None,  # 外层填充
        "exercise_key": exercise_key,
        "exercise_name": exercise["name"],
        "started_at": started_at.isoformat(),
        "ended_at": (started_at + timedelta(minutes=duration_min)).isoformat(),
        "duration_minutes": duration_min,
        "total_kcal": summary["total_kcal"],
        "avg_hr": summary["avg_hr"],
        "max_hr": summary["max_hr"],
        "min_hr": summary["min_hr"],
        "met_avg": summary["avg_kcal_min"] * 200 / (3.5 * user.weight_kg),
    }


def generate_dataset(user_count: int = MOCK_USER_COUNT, sessions_per_user: int = 5) -> dict:
    """生成完整模拟数据集。"""
    engine = CalorieEngine()
    exercise_keys = list(engine.met_db["exercises"].keys())

    users = []
    sessions = []

    for i in range(user_count):
        user = generate_user(i)
        user_id = str(uuid.uuid4())

        # 目标：减脂 2–5 kg，周期 30–90 天
        target_kg = random.uniform(2.0, 5.0)
        period_days = random.randint(30, 90)
        total_target = engine.target_total_calories(user, "fat_loss", target_value=target_kg)
        daily_target = engine.daily_target(user, total_target, period_days)

        user_record = {
            "id": user_id,
            "gender": user.gender,
            "age": user.age,
            "height_cm": user.height_cm,
            "weight_kg": user.weight_kg,
            "resting_hr": user.resting_hr,
            "activity_level": user.activity_level,
            "bmr": round(engine.bmr_mifflin_st_jeor(user), 1),
            "tdee": round(engine.tdee(user), 1),
            "goal": {
                "type": "fat_loss",
                "target_kg": round(target_kg, 1),
                "period_days": period_days,
                "total_target_kcal": round(total_target, 1),
                "daily_target_kcal": round(daily_target, 1),
            },
        }
        users.append(user_record)

        # 为每个用户生成若干次运动会话
        base_date = datetime.now() - timedelta(days=random.randint(1, 30))
        for _ in range(sessions_per_user):
            ex_key = random.choice(exercise_keys)
            sess = generate_session(engine, user, ex_key, base_date)
            sess["user_id"] = user_id
            sessions.append(sess)
            base_date = base_date + timedelta(days=random.randint(1, 3))

    return {
        "meta": {
            "generated_at": datetime.now().isoformat(),
            "user_count": user_count,
            "session_count": len(sessions),
            "disclaimer": "本数据集为模拟数据，所有参数均为[待验证]，仅用于开发与演示。",
        },
        "users": users,
        "sessions": sessions,
    }


def save_dataset(dataset: dict, output_dir: str):
    """保存数据集为 JSON 与 CSV（摘要）。"""
    json_path = os.path.join(output_dir, "mock_dataset.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    # 生成运动会话 CSV 摘要
    import csv
    csv_path = os.path.join(output_dir, "mock_sessions_summary.csv")
    if dataset["sessions"]:
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=dataset["sessions"][0].keys())
            writer.writeheader()
            writer.writerows(dataset["sessions"])

    print(f"已生成 {dataset['meta']['user_count']} 个用户，{dataset['meta']['session_count']} 条运动会话")
    print(f"JSON: {json_path}")
    print(f"CSV:  {csv_path}")


def main():
    random.seed(42)  # 可复现
    dataset = generate_dataset()
    save_dataset(dataset, OUTPUT_DIR)


if __name__ == "__main__":
    main()
