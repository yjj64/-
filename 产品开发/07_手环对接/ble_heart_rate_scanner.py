#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ble_heart_rate_scanner.py
运动系统面板 —— 小米手环 BLE 心率扫描与记录工具

用途：
    1. 扫描附近的小米手环 BLE 设备
    2. 连接手环并实时读取心率数据
    3. 将心率序列保存为 CSV，供 calorie_engine.py 直接使用

依赖：
    pip install bleak

使用方法：
    # 第一步：扫描手环
    python ble_heart_rate_scanner.py --scan

    # 第二步：读取心率（替换为实际 MAC 地址）
    python ble_heart_rate_scanner.py --connect XX:XX:XX:XX:XX:XX --duration 120

    # 第三步：用采集到的心率数据调用算法引擎
    python calorie_engine.py --csv heart_rate_20260804.csv
"""

import asyncio
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from typing import Optional

try:
    from bleak import BleakScanner, BleakClient
except ImportError:
    print("请先安装 bleak: pip install bleak")
    sys.exit(1)

# BLE 标准 UUID
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"
BATTERY_SERVICE_UUID = "0000180f-0000-1000-8000-00805f9b34fb"
BATTERY_LEVEL_UUID = "00002a19-0000-1000-8000-00805f9b34fb"
DEVICE_NAME_UUID = "00002a00-0000-1000-8000-00805f9b34fb"

# 小米常见设备名称关键词
MI_KEYWORDS = ["Mi", "Xiaomi", "Amazfit", "Band", "Smart Band", "手环"]


def parse_heart_rate(data: bytes) -> int:
    """
    解析 BLE Heart Rate Measurement 特征值。
    参考 Bluetooth SIG HRS 规范。
    """
    flags = data[0]
    is_uint16 = flags & 0x01  # bit 0: 0=UINT8, 1=UINT16
    has_contact = flags & 0x06  # bit 1-2: sensor contact status
    has_energy = flags & 0x08  # bit 3: energy expended present
    has_rr = flags & 0x10  # bit 4: RR-Interval present

    offset = 1
    if is_uint16:
        hr = int.from_bytes(data[offset:offset + 2], byteorder='little')
        offset += 2
    else:
        hr = data[offset]
        offset += 1

    return hr


async def scan_devices(timeout: float = 10.0) -> list:
    """扫描附近的 BLE 设备，筛选小米手环。"""
    print(f"正在扫描 BLE 设备（{timeout} 秒）...")
    print()

    devices = await BleakScanner.discover(timeout=timeout)
    found = []

    for d in devices:
        if not d.name:
            continue
        name = d.name.strip()
        is_mi = any(kw.lower() in name.lower() for kw in MI_KEYWORDS)
        marker = "📱 ✅ 小米手环" if is_mi else "   "
        print(f"  {marker}  {name:<30s}  {d.address}  RSSI:{d.rssi}")
        if is_mi:
            found.append(d)

    if not found:
        print()
        print("⚠️ 未发现小米手环。请确认：")
        print("  1. 手环已开机且在蓝牙范围内")
        print("  2. 手环未与其他设备连接（先断开手机蓝牙或关闭小米运动 APP）")
        print("  3. 如果还是找不到，请在手环上手动开启「广播」或「被发现」模式")
    else:
        print()
        print(f"共发现 {len(found)} 个小米手环，选择地址填入下一步命令。")
    return found


async def connect_and_read(address: str, duration: int = 60, output: Optional[str] = None):
    """连接手环并读取心率数据。"""
    if output is None:
        output = f"heart_rate_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    hr_records = []
    start_time = None

    def hr_callback(sender, data):
        nonlocal start_time
        try:
            hr = parse_heart_rate(data)
            if start_time is None:
                start_time = time.time()
            elapsed = round(time.time() - start_time, 1)
            hr_records.append({"elapsed_sec": elapsed, "heart_rate_bpm": hr})
            # 实时打印
            bar = "█" * (hr // 5)
            print(f"\r  ⏱ {elapsed:6.1f}s  ❤️ {hr:3d} bpm  {bar}", end="", flush=True)
        except Exception as e:
            print(f"\n⚠️ 数据解析错误: {e}")

    print(f"正在连接 {address} ...")
    try:
        async with BleakClient(address, timeout=30.0) as client:
            print(f"已连接！设备: {address}")
            # 尝试读取设备名
            try:
                name_bytes = await client.read_gatt_char(DEVICE_NAME_UUID)
                print(f"设备名称: {name_bytes.decode('utf-8', errors='ignore')}")
            except Exception:
                pass
            # 尝试读取电量
            try:
                battery = await client.read_gatt_char(BATTERY_LEVEL_UUID)
                print(f"手环电量: {battery[0]}%")
            except Exception:
                pass

            print(f"开始记录心率（{duration} 秒）...")
            print()
            await client.start_notify(HEART_RATE_MEASUREMENT_UUID, hr_callback)
            await asyncio.sleep(duration)
            await client.stop_notify(HEART_RATE_MEASUREMENT_UUID)

    except Exception as e:
        print(f"\n❌ 连接失败: {e}")
        print()
        print("常见原因：")
        print("  1. 手环已被手机连接 → 先关闭手机蓝牙或小米运动 APP")
        print("  2. MAC 地址错误 → 重新运行 --scan 确认")
        print("  3. 手环超出蓝牙范围 → 靠近电脑")
        return

    # 保存 CSV
    if hr_records:
        os.makedirs(os.path.dirname(output) or '.', exist_ok=True)
        with open(output, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=["elapsed_sec", "heart_rate_bpm"])
            writer.writeheader()
            writer.writerows(hr_records)
        print(f"\n\n✅ 已保存 {len(hr_records)} 条心率数据到: {output}")
        print(f"   采集时长: {hr_records[-1]['elapsed_sec']:.0f} 秒")
        if hr_records:
            hrs = [r['heart_rate_bpm'] for r in hr_records]
            print(f"   心率范围: {min(hrs)}–{max(hrs)} bpm, 平均: {sum(hrs)/len(hrs):.0f} bpm")
        print()
        print(f"下一步：将 CSV 文件放入 01_算法引擎/ 目录，修改 calorie_engine.py 读取真实数据。")
    else:
        print("\n⚠️ 未收到心率数据。请确认手环正在佩戴且处于运动状态。")


async def main():
    parser = argparse.ArgumentParser(description="小米手环 BLE 心率读取工具")
    parser.add_argument("--scan", action="store_true", help="扫描附近蓝牙设备")
    parser.add_argument("--connect", type=str, metavar="ADDRESS", help="连接手环 MAC 地址")
    parser.add_argument("--duration", type=int, default=60, help="采集时长（秒），默认 60")
    parser.add_argument("--output", type=str, default=None, help="输出 CSV 文件路径")
    args = parser.parse_args()

    if args.scan:
        await scan_devices()
    elif args.connect:
        await connect_and_read(args.connect, args.duration, args.output)
    else:
        parser.print_help()
        print()
        print("示例：")
        print("  python ble_heart_rate_scanner.py --scan")
        print("  python ble_heart_rate_scanner.py --connect A1:B2:C3:D4:E5:F6 --duration 120")


if __name__ == "__main__":
    asyncio.run(main())
