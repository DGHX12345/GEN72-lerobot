#!/usr/bin/env python
"""测试各个组件的耗时，找出瓶颈"""

import time
import sys
sys.path.insert(0, '/home/dora/Desktop/lerobot/src')

# 测试1: Gen72 API
print("=" * 50)
print("测试1: Gen72 API 耗时")
print("=" * 50)

from Robotic_Arm.rm_robot_interface import RoboticArm, rm_thread_mode_e

robot = RoboticArm(rm_thread_mode_e.RM_TRIPLE_MODE_E)
handle = robot.rm_create_robot_arm("192.168.1.18", 8080)
print(f"连接 Gen72, handle ID: {handle.id}")

# 测试 rm_movej_canfd
joint_targets = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
times = []
for i in range(30):
    start = time.perf_counter()
    robot.rm_movej_canfd(joint_targets, True, 0, 2, 100)
    elapsed = time.perf_counter() - start
    times.append(elapsed)

avg_time = sum(times) / len(times)
print(f"rm_movej_canfd (高跟随) 平均耗时: {avg_time*1000:.1f}ms ({1/avg_time:.1f} Hz)")

# 测试 rm_get_joint_degree
times = []
for i in range(30):
    start = time.perf_counter()
    result = robot.rm_get_joint_degree()
    elapsed = time.perf_counter() - start
    times.append(elapsed)

avg_time = sum(times) / len(times)
print(f"rm_get_joint_degree 平均耗时: {avg_time*1000:.1f}ms ({1/avg_time:.1f} Hz)")

robot.rm_delete_robot_arm()

# 测试2: 主臂读取
print("\n" + "=" * 50)
print("测试2: 主臂 (Dynamixel) 读取耗时")
print("=" * 50)

from lerobot.motors import Motor, MotorNormMode
from lerobot.motors.dynamixel import DynamixelMotorsBus

bus = DynamixelMotorsBus(
    port="/dev/ttyUSB0",
    motors={
        "joint_1": Motor(1, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_2": Motor(2, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_3": Motor(3, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_4": Motor(4, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_5": Motor(5, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_6": Motor(6, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "joint_7": Motor(7, "xl330-m288", MotorNormMode.RANGE_M100_100),
        "gripper": Motor(8, "xl330-m288", MotorNormMode.RANGE_0_100),
    },
)
bus.connect()

# 设置波特率
bus.set_baudrate(2000000)

times = []
for i in range(30):
    start = time.perf_counter()
    positions = bus.sync_read("Present_Position")
    elapsed = time.perf_counter() - start
    times.append(elapsed)

avg_time = sum(times) / len(times)
print(f"主臂 sync_read 平均耗时: {avg_time*1000:.1f}ms ({1/avg_time:.1f} Hz)")

bus.disconnect()

# 总结
print("\n" + "=" * 50)
print("总结")
print("=" * 50)
print("record_loop 每次循环需要:")
print("  1. robot.get_observation() - 相机读取 + 状态")
print("  2. teleop.get_action() - 主臂读取")
print("  3. robot.send_action() - rm_movej_canfd")
print("如果总耗时 > 33ms (30Hz)，就会出现警告")
