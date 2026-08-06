#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motion_detector.py
运动系统面板 —— 运动类型识别引擎

职责：
    基于三轴加速度传感器数据，通过频域与时域特征提取，
    识别当前正在进行的运动类型（覆盖 Phase 1 MVP 9 种运动）。

输入：
    原始加速度数据流 [{x, y, z, timestamp}, ...]
输出：
    识别结果 {detected_sport, confidence, features}

[待验证]：
    所有阈值、权重、频率范围均基于公开文献与合理假设设定，
    需在 Phase 3 通过真实加速度数据集训练与校准。
"""

import math
import json
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from collections import deque


@dataclass
class AccelSample:
    x: float
    y: float
    z: float
    timestamp_ms: int


class MotionFeatureExtractor:
    """加速度特征提取器"""

    def __init__(self, window_size: int = 256, sampling_rate_hz: float = 50.0):
        self.window_size = window_size          # 滑动窗口样本数 (约5.1秒 @ 50Hz)
        self.sampling_rate = sampling_rate_hz   # 采样频率
        self.buffer: deque = deque(maxlen=window_size)

    def add_sample(self, sample: AccelSample) -> bool:
        """添加一个样本，返回是否窗口已满"""
        self.buffer.append(sample)
        return len(self.buffer) >= self.window_size

    def extract_features(self) -> Optional[Dict]:
        """提取时域与频域特征"""
        if len(self.buffer) < self.window_size:
            return None

        xs = [s.x for s in self.buffer]
        ys = [s.y for s in self.buffer]
        zs = [s.z for s in self.buffer]
        magnitudes = [math.sqrt(x*x + y*y + z*z) for x, y, z in zip(xs, ys, zs)]

        # 1. 时域特征
        features = {
            'mean_x': sum(xs) / len(xs),
            'mean_y': sum(ys) / len(ys),
            'mean_z': sum(zs) / len(zs),
            'std_x': self._std(xs),
            'std_y': self._std(ys),
            'std_z': self._std(zs),
            'std_mag': self._std(magnitudes),
            'max_mag': max(magnitudes),
            'min_mag': min(magnitudes),
            'range_mag': max(magnitudes) - min(magnitudes),
        }

        # 2. 主导轴判定 (方差最大的轴)
        stds = {'x': features['std_x'], 'y': features['std_y'], 'z': features['std_z']}
        dominant_axis = max(stds, key=stds.get)
        features['dominant_axis'] = dominant_axis
        features['dominant_std'] = stds[dominant_axis]

        # 3. 过零率 (Zero Crossing Rate) —— 粗略频率估计
        features['zcr_x'] = self._zero_crossing_rate(xs)
        features['zcr_y'] = self._zero_crossing_rate(ys)
        features['zcr_z'] = self._zero_crossing_rate(zs)
        features['zcr_dominant'] = features[f'zcr_{dominant_axis}']

        # 4. 峰值数 (Peak Count) —— 动作次数估算
        features['peak_count'] = self._count_peaks(magnitudes, threshold=1.2)

        # 5. 能量 (Energy) —— 信号总强度
        features['energy'] = sum(m * m for m in magnitudes) / len(magnitudes)

        # 6. 近似频率 (基于过零率)
        features['estimated_freq'] = features['zcr_dominant'] * self.sampling_rate / (2 * self.window_size)

        return features

    @staticmethod
    def _std(data: List[float]) -> float:
        if len(data) < 2:
            return 0.0
        mean = sum(data) / len(data)
        variance = sum((x - mean) ** 2 for x in data) / len(data)
        return math.sqrt(variance)

    @staticmethod
    def _zero_crossing_rate(data: List[float]) -> int:
        """计算过零次数"""
        count = 0
        for i in range(1, len(data)):
            if (data[i-1] >= 0 and data[i] < 0) or (data[i-1] < 0 and data[i] >= 0):
                count += 1
        return count

    @staticmethod
    def _count_peaks(data: List[float], threshold: float = 1.2) -> int:
        """计算超过阈值的峰值数"""
        count = 0
        for i in range(1, len(data) - 1):
            if data[i] > threshold and data[i] > data[i-1] and data[i] > data[i+1]:
                count += 1
        return count


class MotionClassifier:
    """运动类型分类器 —— 基于规则+加权评分"""

    # [待验证]：以下特征模板基于运动生理学常识与合理假设，
    # 需在 Phase 3 通过真实数据集训练得到精确阈值。
    SPORT_SIGNATURES = {
        'pushup_standard': {
            'name': '标准俯卧撑',
            'dominant_axis': 'y',
            'freq_range': [0.3, 1.0],        # Hz [待验证]
            'std_range': [0.8, 2.5],          # g [待验证]
            'energy_range': [1.0, 4.0],       # [待验证]
            'peak_count_range': [2, 8],       # 窗口内峰值数 [待验证]
            'posture': 'periodic_up_down',
            'weight': 1.0
        },
        'pushup_clap': {
            'name': '击掌俯卧撑',
            'dominant_axis': 'y',
            'freq_range': [0.5, 1.2],
            'std_range': [1.5, 3.5],
            'energy_range': [2.5, 6.0],
            'peak_count_range': [3, 10],
            'posture': 'periodic_up_down_high_impact',
            'weight': 1.0
        },
        'situp_standard': {
            'name': '标准仰卧起坐',
            'dominant_axis': 'x',
            'freq_range': [0.2, 0.7],
            'std_range': [0.5, 2.0],
            'energy_range': [0.5, 2.5],
            'peak_count_range': [1, 5],
            'posture': 'periodic_forward_back',
            'weight': 1.0
        },
        'situp_weighted': {
            'name': '负重仰卧起坐',
            'dominant_axis': 'x',
            'freq_range': [0.2, 0.6],
            'std_range': [1.0, 2.5],
            'energy_range': [1.5, 4.0],
            'peak_count_range': [1, 5],
            'posture': 'periodic_forward_back_heavy',
            'weight': 1.0
        },
        'dumbbell_curl': {
            'name': '哑铃弯举',
            'dominant_axis': 'y',
            'freq_range': [0.2, 0.6],
            'std_range': [0.6, 2.0],
            'energy_range': [0.8, 3.0],
            'peak_count_range': [1, 4],
            'posture': 'periodic_arm_lift',
            'weight': 1.0
        },
        'squat_standard': {
            'name': '标准深蹲',
            'dominant_axis': 'y',
            'freq_range': [0.2, 0.6],
            'std_range': [1.2, 3.5],
            'energy_range': [2.0, 6.0],
            'peak_count_range': [1, 5],
            'posture': 'periodic_deep_up_down',
            'weight': 1.0
        },
        'squat_jump': {
            'name': '跳跃深蹲',
            'dominant_axis': 'y',
            'freq_range': [0.4, 0.9],
            'std_range': [2.0, 4.5],
            'energy_range': [4.0, 10.0],
            'peak_count_range': [2, 8],
            'posture': 'periodic_deep_up_down_high_impact',
            'weight': 1.0
        },
        'jumping_jack': {
            'name': '开合跳',
            'dominant_axis': 'z',
            'freq_range': [0.8, 1.5],
            'std_range': [1.5, 3.5],
            'energy_range': [2.5, 6.0],
            'peak_count_range': [4, 12],
            'posture': 'periodic_spread_close',
            'weight': 1.0
        },
        'rope_skip': {
            'name': '跳绳',
            'dominant_axis': 'z',
            'freq_range': [1.5, 3.0],
            'std_range': [1.2, 3.0],
            'energy_range': [3.0, 8.0],
            'peak_count_range': [8, 20],
            'posture': 'rapid_bounce',
            'weight': 1.0
        }
    }

    def __init__(self):
        self.extractor = MotionFeatureExtractor()

    def classify(self, accel_data: List[Dict]) -> Dict:
        """
        对一段加速度数据进行运动类型识别
        accel_data: [{x, y, z, timestamp_ms}, ...]
        """
        # 转换为 AccelSample
        samples = [AccelSample(d['x'], d['y'], d['z'], d.get('timestamp_ms', 0)) for d in accel_data]

        # 填充窗口
        for s in samples:
            self.extractor.add_sample(s)

        features = self.extractor.extract_features()
        if not features:
            return {'detected': 'unknown', 'confidence': 0.0, 'reason': '数据不足'}

        # 加权评分匹配
        best_match = None
        best_score = -1.0
        scores = {}

        for sport_id, sig in self.SPORT_SIGNATURES.items():
            score = 0.0
            details = {}

            # 1. 主导轴匹配 (权重30) [待验证]
            if sig['dominant_axis'] == features['dominant_axis']:
                score += 30.0
                details['axis_match'] = 30.0
            else:
                details['axis_match'] = 0.0

            # 2. 频率匹配 (权重25) [待验证]
            freq = features['estimated_freq']
            f_min, f_max = sig['freq_range']
            if f_min <= freq <= f_max:
                score += 25.0
                details['freq_match'] = 25.0
            else:
                dist = min(abs(freq - f_min), abs(freq - f_max))
                details['freq_match'] = max(0.0, 25.0 - dist * 15.0)
                score += details['freq_match']

            # 3. 振幅标准差匹配 (权重25) [待验证]
            std = features['dominant_std']
            s_min, s_max = sig['std_range']
            if s_min <= std <= s_max:
                score += 25.0
                details['std_match'] = 25.0
            else:
                dist = min(abs(std - s_min), abs(std - s_max))
                details['std_match'] = max(0.0, 25.0 - dist * 10.0)
                score += details['std_match']

            # 4. 能量匹配 (权重10) [待验证]
            energy = features['energy']
            e_min, e_max = sig['energy_range']
            if e_min <= energy <= e_max:
                score += 10.0
                details['energy_match'] = 10.0
            else:
                dist = min(abs(energy - e_min), abs(energy - e_max))
                details['energy_match'] = max(0.0, 10.0 - dist * 3.0)
                score += details['energy_match']

            # 5. 峰值数匹配 (权重10) [待验证]
            peaks = features['peak_count']
            p_min, p_max = sig['peak_count_range']
            if p_min <= peaks <= p_max:
                score += 10.0
                details['peak_match'] = 10.0
            else:
                dist = min(abs(peaks - p_min), abs(peaks - p_max))
                details['peak_match'] = max(0.0, 10.0 - dist * 2.0)
                score += details['peak_match']

            scores[sport_id] = {'total': score, 'details': details}

            if score > best_score:
                best_score = score
                best_match = sport_id

        confidence = min(1.0, best_score / 100.0) if best_match else 0.0

        return {
            'detected': best_match,
            'confidence': round(confidence, 2),
            'sport_name': self.SPORT_SIGNATURES.get(best_match, {}).get('name', '未知'),
            'features': features,
            'all_scores': {k: round(v['total'], 1) for k, v in scores.items()},
            'top_3': sorted(scores.items(), key=lambda x: x[1]['total'], reverse=True)[:3]
        }

    def reset(self):
        """重置窗口"""
        self.extractor = MotionFeatureExtractor()


# ============================================================
# 模拟数据生成辅助函数（用于自测）
# ============================================================
def generate_mock_accel(sport_id: str, duration_sec: float = 10.0, sampling_rate: float = 50.0) -> List[Dict]:
    """生成模拟加速度数据"""
    import random
    random.seed(42)

    sig = MotionClassifier.SPORT_SIGNATURES.get(sport_id, {})
    freq = (sig.get('freq_range', [0.5, 1.0])[0] + sig.get('freq_range', [0.5, 1.0])[1]) / 2
    amp = (sig.get('std_range', [1.0, 2.0])[0] + sig.get('std_range', [1.0, 2.0])[1]) / 2
    axis = sig.get('dominant_axis', 'y')

    samples = []
    sample_count = int(duration_sec * sampling_rate)
    for i in range(sample_count):
        t = i / sampling_rate
        noise = random.gauss(0, 0.3)
        signal = amp * math.sin(2 * math.pi * freq * t) + noise

        x = signal if axis == 'x' else random.gauss(0, 0.2)
        y = signal if axis == 'y' else random.gauss(0, 0.2)
        z = signal if axis == 'z' else random.gauss(0, 0.2)

        samples.append({
            'x': round(x, 3),
            'y': round(y, 3),
            'z': round(z, 3),
            'timestamp_ms': int(t * 1000)
        })

    return samples


if __name__ == '__main__':
    print("=== 运动类型识别引擎自测 ===\n")

    classifier = MotionClassifier()

    for sport_id in ['pushup_standard', 'situp_standard', 'squat_standard', 'jumping_jack', 'rope_skip']:
        mock_data = generate_mock_accel(sport_id, duration_sec=10.0)
        result = classifier.classify(mock_data)
        print(f"输入: {sport_id:20s} -> 识别: {result['sport_name']:10s} 置信度: {result['confidence']:.2f}")
        classifier.reset()