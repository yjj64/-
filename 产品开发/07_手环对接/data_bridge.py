#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
data_bridge.py
运动系统面板 —— 真实数据 ↔ 算法引擎桥接器

职责：
    把 BLE 采集的心率 CSV 转换为 calorie_engine.py 能直接使用的 ExerciseSession。

输入：
    1. BLE 心率 CSV（由 ble_heart_rate_scanner.py 生成）
    2. 用户基本信息

输出：
    调用 calorie_engine.py 计算实时消耗、心率区间等

用法：
    python data_bridge.py --csv heart_rate.csv --exercise squat_standard --weight 70

    也可以在代码中 import 使用：
    from data_bridge import csv_to_session, run_analysis
"""

import argparse
import csv
import json
import os
import sys
from typing import List, Optional

# 确保能 import 算法引擎
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(SCRIPT_DIR, "..", "01_算法引擎")
sys.path.insert(0, os.path.abspath(ENGINE_DIR))

from calorie_engine import CalorieEngine, UserProfile, ExerciseSession


def csv_to_session(
    csv_path: str,
    exercise_key: str,
    weight_kg: float,
    bin_seconds: int = 5
) -> ExerciseSession:
    """
    将 BLE 心率 CSV 转换为 ExerciseSession。

    参数:
        csv_path: 心率 CSV 文件路径（格式: elapsed_sec, heart_rate_bpm）
        exercise_key: 运动类型 key（如 squat_standard, rope_skip）
        weight_kg: 用户体重
        bin_seconds: 聚合粒度（秒），默认每 5 秒取一个心率均值

    返回:
        ExerciseSession 对象，可直接传入 CalorieEngine
    """
    records = []
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            records.append({
                "elapsed": float(row["elapsed_sec"]),
                "hr": int(row["heart_rate_bpm"])
            })

    if not records:
        raise ValueError("CSV 文件为空")

    # 按 bin_seconds 分桶取均值
    binned_hr = []
    bucket = []
    bucket_start = 0.0

    for r in records:
        if not bucket:
            bucket_start = r["elapsed"]
        if r["elapsed"] - bucket_start < bin_seconds:
            bucket.append(r["hr"])
        else:
            if bucket:
                binned_hr.append(round(sum(bucket) / len(bucket)))
            bucket = [r["hr"]]
            bucket_start = r["elapsed"]
    if bucket:
        binned_hr.append(round(sum(bucket) / len(bucket)))

    total_minutes = records[-1]["elapsed"] / 60.0

    return ExerciseSession(
        exercise_key=exercise_key,
        duration_minutes=round(total_minutes, 2),
        heart_rate_samples=binned_hr,
        weight_kg=weight_kg
    )


def run_analysis(
    csv_path: str,
    exercise_key: str,
    weight_kg: float,
    profile: UserProfile,
    bin_seconds: int = 5
) -> dict:
    """
    完整分析流程：CSV → Session → 算法引擎 → 结果字典。

    返回字典包含：
        - total_kcal: 总消耗
        - avg_hr: 平均心率
        - max_hr: 最大心率
        - hr_zone: 心率区间
        - intensity_level: 强度等级
        - kcal_per_min: 每分钟消耗
        - equivalent: 等效运动换算
    """
    engine = CalorieEngine()
    session = csv_to_session(csv_path, exercise_key, weight_kg, bin_seconds)
    result = engine.calculate_session(session, profile)

    return {
        "exercise": exercise_key,
        "duration_min": session.duration_minutes,
        "total_kcal": round(result.total_kcal, 1),
        "avg_hr": round(result.avg_heart_rate, 1),
        "max_hr": result.max_heart_rate,
        "hr_zone": result.hr_zone_label,
        "intensity_level": result.intensity_level,
        "kcal_per_min": round(result.total_kcal / max(session.duration_minutes, 0.1), 2),
        "equivalent": result.equivalents if hasattr(result, 'equivalents') else None
    }


def main():
    parser = argparse.ArgumentParser(description="心率 CSV → 算法引擎 数据桥接器")
    parser.add_argument("--csv", type=str, required=True, help="心率 CSV 文件路径")
    parser.add_argument("--exercise", type=str, default="squat_standard", help="运动类型 key")
    parser.add_argument("--weight", type=float, default=70.0, help="体重（kg）")
    parser.add_argument("--gender", type=str, default="male", choices=["male", "female"])
    parser.add_argument("--age", type=int, default=28, help="年龄")
    parser.add_argument("--height", type=float, default=175.0, help="身高（cm）")
    parser.add_argument("--activity", type=str, default="moderate",
                        choices=["sedentary", "light", "moderate", "high", "very_high"])
    parser.add_argument("--bin", type=int, default=5, help="心率聚合粒度（秒），默认 5")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式")
    args = parser.parse_args()

    profile = UserProfile(
        gender=args.gender,
        age=args.age,
        height_cm=args.height,
        weight_kg=args.weight,
        activity_level=args.activity
    )

    result = run_analysis(
        csv_path=args.csv,
        exercise_key=args.exercise,
        weight_kg=args.weight,
        profile=profile,
        bin_seconds=args.bin
    )

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print()
        print("=" * 50)
        print("  运动数据分析结果")
        print("=" * 50)
        print(f"  运动类型:   {result['exercise']}")
        print(f"  运动时长:   {result['duration_min']} 分钟")
        print(f"  总消耗:     {result['total_kcal']} kcal")
        print(f"  每分钟消耗: {result['kcal_per_min']} kcal/min")
        print(f"  平均心率:   {result['avg_hr']} bpm")
        print(f"  最大心率:   {result['max_hr']} bpm")
        print(f"  心率区间:   {result['hr_zone']}")
        print(f"  强度等级:   {result['intensity_level']}")
        print("=" * 50)

        if result['equivalent']:
            print()
            print("  等效运动换算：")
            for eq in result['equivalent']:
                print(f"    ≈ {eq['name']} {eq['minutes']} 分钟")
        print()


if __name__ == "__main__":
    main()
