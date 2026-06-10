#!/usr/bin/env python3
"""读取主臂原始值并计算转换后的角度（应用标定）"""

import json
from dynamixel_sdk import PortHandler, PacketHandler, COMM_SUCCESS

port = "/dev/ttyUSB0"
baudrate = 2000000

# 读取标定文件
calib_path = "/home/dora/.cache/huggingface/lerobot/calibration/teleoperators/gen72_leader/gen72_leader.json"
with open(calib_path, "r") as f:
    calibration = json.load(f)

print("标定数据 (homing_offset):")
for motor, data in calibration.items():
    print(f"  {motor}: offset={data['homing_offset']}, drive_mode={data['drive_mode']}")
print()

port_handler = PortHandler(port)
packet_handler = PacketHandler(2.0)

port_handler.openPort()
port_handler.setBaudRate(baudrate)

ADDR_PRESENT_POSITION = 132

print("=" * 80)
print("主臂原始值 → 应用标定 → 从臂角度转换")
print("=" * 80)
print()

# 读取8个舵机的位置
raw_positions = []
for motor_id in range(1, 9):
    pos, comm, error = packet_handler.read4ByteTxRx(port_handler, motor_id, ADDR_PRESENT_POSITION)
    if comm == COMM_SUCCESS:
        # 转换为有符号数
        if pos > 2147483647:
            pos = pos - 4294967296
        raw_positions.append(pos)
    else:
        raw_positions.append(None)
        print(f"舵机 {motor_id} 读取失败")

port_handler.closePort()

motor_names = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "joint_6", "joint_7", "gripper"]

print(f"{'舵机':<10} {'原始值':<10} {'offset':<10} {'校准后':<10} {'角度(度)':<10}")
print("-" * 80)

# 应用标定并转换
converted = []
for i in range(7):
    motor = motor_names[i]
    raw = raw_positions[i]
    offset = calibration[motor]["homing_offset"]

    if raw is not None:
        # 应用 homing_offset
        calibrated = raw + offset

        # 公式: (calibrated / 1024) * 90
        angle = (calibrated / 1024.0) * 90.0

        # joint_2 (i=1) 和 joint_6 (i=5) 需要反转
        if i == 1 or i == 5:
            angle = -angle

        converted.append(round(angle, 2))
        print(f"{motor:<10} {raw:<10} {offset:<10} {calibrated:<10} {angle:<10.2f}")
    else:
        converted.append(None)
        print(f"{motor:<10} {'N/A':<10}")

# 夹爪
raw = raw_positions[7]
offset = calibration["gripper"]["homing_offset"]
if raw is not None:
    calibrated = raw + offset
    gripper = max(0, min(100, (1 + calibrated / 700.0) * 100))
    converted.append(round(gripper, 2))
    print(f"{'gripper':<10} {raw:<10} {offset:<10} {calibrated:<10} {gripper:<10.2f}")
else:
    converted.append(None)

print()
print("=" * 80)
print("从臂应接收的关节角度:")
print("=" * 80)
print(f"  joint_1 ~ joint_7: {converted[:7]}")
print(f"  gripper: {converted[7]}")
