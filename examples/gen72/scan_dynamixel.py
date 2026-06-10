#!/usr/bin/env python3
"""
Dynamixel 主臂舵机扫描脚本
扫描并读取所有检测到的舵机 ID 和位置值
"""

import sys

def main():
    port = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
    baudrate = int(sys.argv[2]) if len(sys.argv) > 2 else 2000000

    print("=" * 50)
    print("Dynamixel 舵机扫描")
    print("=" * 50)
    print(f"串口: {port}")
    print(f"波特率: {baudrate}")
    print()

    try:
        from dynamixel_sdk import PortHandler, PacketHandler, COMM_SUCCESS
    except ImportError:
        print("错误: dynamixel_sdk 未安装")
        print("运行: uv add dynamixel-sdk")
        return

    # 打开串口
    port_handler = PortHandler(port)
    packet_handler = PacketHandler(2.0)  # Protocol 2.0

    if not port_handler.openPort():
        print(f"错误: 无法打开串口 {port}")
        return

    if not port_handler.setBaudRate(baudrate):
        print(f"错误: 无法设置波特率 {baudrate}")
        port_handler.closePort()
        return

    print("扫描舵机 ID 1-20...")
    print("-" * 50)

    found_motors = []

    for motor_id in range(1, 21):
        # Ping 电机
        model_number, comm_result, error = packet_handler.ping(port_handler, motor_id)
        if comm_result == COMM_SUCCESS:
            found_motors.append((motor_id, model_number))

    if not found_motors:
        print("未发现任何舵机!")
        port_handler.closePort()
        return

    print(f"发现 {len(found_motors)} 个舵机:\n")

    # 读取每个舵机的位置
    # Present_Position 地址: 132, 长度: 4 字节
    ADDR_PRESENT_POSITION = 132

    print(f"{'ID':<6} {'型号':<10} {'位置(原始)':<15} {'位置(度)':<15}")
    print("-" * 50)

    for motor_id, model_number in found_motors:
        # 读取位置
        position, comm_result, error = packet_handler.read4ByteTxRx(
            port_handler, motor_id, ADDR_PRESENT_POSITION
        )

        if comm_result == COMM_SUCCESS:
            # 处理有符号数
            if position > 2147483647:
                position = position - 4294967296

            # 转换为度数 (按同事的公式: pos/1024*90)
            degrees = (position / 1024.0) * 90.0

            print(f"{motor_id:<6} {model_number:<10} {position:<15} {degrees:<15.2f}")
        else:
            print(f"{motor_id:<6} {model_number:<10} {'读取失败':<15}")

    port_handler.closePort()

    print()
    print("=" * 50)
    print(f"共发现 {len(found_motors)} 个舵机")
    print("舵机 ID 列表:", [m[0] for m in found_motors])


if __name__ == "__main__":
    main()
