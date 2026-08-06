#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
algorithm_validation.py
运动系统面板 —— 端到端算法验证与可视化

产出：
    1. 验证图表（保存为 PNG）
    2. 数值合理性报告（控制台输出 + validation_report.json）

说明：
    本脚本使用 calorie_engine.py 中的引擎，对典型用户与运动场景进行
    批量计算，检查输出是否在合理区间，并生成可视化图表。
    所有参数均为 [待验证]，图表仅用于内部演示。
"""

import json
import os
from dataclasses import asdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# 尝试设置支持中文的字体；若不存在则使用默认字体（标签可能显示为方框）
for _cn_font in ["Microsoft YaHei", "SimHei", "SimSun"]:
    try:
        plt.rcParams["font.sans-serif"] = [_cn_font]
        plt.rcParams["axes.unicode_minus"] = False
        break
    except Exception:
        pass

from calorie_engine import CalorieEngine, ExerciseSession, UserProfile


OUTPUT_DIR = os.path.dirname(__file__)


def build_test_users() -> list[UserProfile]:
    """构造一组典型测试用户。"""
    return [
        UserProfile("male", 25, 180.0, 75.0, resting_hr=60, activity_level="moderate"),
        UserProfile("female", 30, 165.0, 58.0, resting_hr=65, activity_level="light"),
        UserProfile("male", 40, 170.0, 82.0, resting_hr=70, activity_level="sedentary"),
        UserProfile("female", 22, 160.0, 50.0, resting_hr=58, activity_level="high"),
    ]


def validate_bmr_tdee(engine: CalorieEngine, users: list[UserProfile]) -> dict:
    """验证 BMR/TDEE 计算合理性。"""
    results = []
    for u in users:
        bmr = engine.bmr_mifflin_st_jeor(u)
        tdee = engine.tdee(u)
        results.append({
            "profile": asdict(u),
            "bmr": round(bmr, 1),
            "tdee": round(tdee, 1),
            "reasonable": 1200 <= bmr <= 2500 and 1500 <= tdee <= 4000,
        })
    return {"title": "BMR/TDEE 合理性", "items": results}


def validate_hr_adjustment(engine: CalorieEngine) -> dict:
    """验证心率动态 MET 修正的边界行为。"""
    profile = UserProfile("male", 28, 175.0, 70.0)
    exercise_key = "squat_standard"
    hrs = list(range(80, 200, 5))

    mets = []
    adjustments = []
    for hr in hrs:
        met, debug = engine.hr_adjusted_met(exercise_key, profile, hr)
        mets.append(met)
        adjustments.append(debug["adjustment"])

    # 边界检查
    max_adj = max(adjustments)
    min_adj = min(adjustments)
    met_base = engine.met_db["exercises"][exercise_key]["met_base"]

    return {
        "title": "心率动态 MET 修正边界",
        "exercise": exercise_key,
        "met_base": met_base,
        "max_adjustment": max_adj,
        "min_adjustment": min_adj,
        "max_met": max(mets),
        "min_met": min(mets),
        "clamp_ok": max_adj <= 2.0 and min_adj >= -2.0,
        "hrs": hrs,
        "mets": mets,
        "adjustments": adjustments,
    }


def validate_session_calories(engine: CalorieEngine) -> dict:
    """对比不同运动的 30 分钟消耗。"""
    profile = UserProfile("male", 28, 175.0, 70.0)
    exercises = ["pushup_standard", "squat_standard", "jumping_jack", "rope_skip"]
    duration = 30
    results = []

    for key in exercises:
        # 模拟该运动下稳定在中等强度的心率
        exercise = engine.met_db["exercises"][key]
        mid_hr_pct = (exercise["expected_hr_range"]["min"] + exercise["expected_hr_range"]["max"]) / 2
        target_hr = int(engine.max_hr(profile) * mid_hr_pct)
        hr_samples = [target_hr] * duration
        session = ExerciseSession(key, duration, hr_samples)
        summary = engine.session_summary(profile, session)
        results.append({
            "exercise": exercise["name"],
            "target_hr": target_hr,
            "total_kcal": summary["total_kcal"],
            "avg_kcal_min": summary["avg_kcal_min"],
        })

    return {"title": "不同运动 30 分钟消耗对比", "items": results}


def plot_validation_charts(hr_data: dict, session_data: dict, output_dir: str):
    """生成验证图表。"""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 图1：心率-MET 修正曲线
    ax1 = axes[0]
    ax1.plot(hr_data["hrs"], hr_data["mets"], label="调整后 MET", color="#2E86AB", linewidth=2)
    ax1.axhline(
        hr_data["met_base"],
        color="gray",
        linestyle="--",
        label=f"MET 基准 {hr_data['met_base']}",
    )
    ax1.set_xlabel("心率 (bpm)")
    ax1.set_ylabel("MET")
    ax1.set_title("深蹲：心率动态 MET 修正曲线")
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # 图2：不同运动消耗对比
    ax2 = axes[1]
    names = [item["exercise"] for item in session_data["items"]]
    kcals = [item["total_kcal"] for item in session_data["items"]]
    bars = ax2.bar(range(len(names)), kcals, color=["#A23B72", "#F18F01", "#C73E1D", "#3B1F2B"])
    ax2.set_xticks(range(len(names)))
    ax2.set_xticklabels(names, rotation=15, ha="right")
    ax2.set_ylabel("30 分钟消耗 (kcal)")
    ax2.set_title("典型用户 30 分钟运动消耗对比")
    for bar, kcal in zip(bars, kcals):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                 f"{kcal:.0f}", ha="center", va="bottom", fontsize=10)

    plt.tight_layout()
    chart_path = os.path.join(output_dir, "algorithm_validation.png")
    plt.savefig(chart_path, dpi=150)
    plt.close()
    return chart_path


def generate_report(engine: CalorieEngine) -> dict:
    """生成完整验证报告。"""
    users = build_test_users()
    bmr_report = validate_bmr_tdee(engine, users)
    hr_report = validate_hr_adjustment(engine)
    session_report = validate_session_calories(engine)

    return {
        "report_version": "1.0",
        "disclaimer": "本报告所有参数均为[待验证]，仅用于内部算法自洽性检查，不构成医学或运动处方建议。",
        "sections": [bmr_report, {"summary": hr_report}, session_report],
    }


def main():
    engine = CalorieEngine()
    report = generate_report(engine)

    # 提取绘图数据
    hr_data = report["sections"][1]["summary"]
    session_data = report["sections"][2]

    chart_path = plot_validation_charts(hr_data, session_data, OUTPUT_DIR)
    print(f"图表已保存: {chart_path}")

    # 保存 JSON 报告
    report_path = os.path.join(OUTPUT_DIR, "validation_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"报告已保存: {report_path}")

    # 控制台摘要
    print("\n=== 验证摘要 ===")
    print(f"BMR/TDEE 全部合理: {all(x['reasonable'] for x in report['sections'][0]['items'])}")
    print(f"MET 修正钳位正常: {hr_data['clamp_ok']}")
    print("\n不同运动 30 分钟消耗:")
    for item in session_data["items"]:
        print(f"  {item['exercise']}: {item['total_kcal']:.1f} kcal")


if __name__ == "__main__":
    main()
