#!/usr/bin/env python3
"""
GEN72 机械臂关节数据读取脚本

使用 Realman Robotic-Arm SDK 连接 GEN72 机械臂并读取关节数据。

Usage:
    uv run python examples/gen72/read_joint_data.py
    uv run python examples/gen72/read_joint_data.py --ip 192.168.1.18 --port 8080
    uv run python examples/gen72/read_joint_data.py --loop --interval 0.1
"""

import argparse
import time
import sys

from Robotic_Arm.rm_robot_interface import RoboticArm, rm_thread_mode_e


def connect_robot(ip: str, port: int) -> RoboticArm:
    """连接机械臂"""
    arm = RoboticArm(rm_thread_mode_e.RM_TRIPLE_MODE_E)
    handle = arm.rm_create_robot_arm(ip, port, level=3)

    if handle.id == -1:
        raise ConnectionError(f"无法连接到机械臂 {ip}:{port}")

    print(f"成功连接到机械臂，ID: {handle.id}")
    return arm


def read_joint_degree(arm: RoboticArm) -> list[float] | None:
    """读取关节角度"""
    ret, joints = arm.rm_get_joint_degree()
    if ret != 0:
        print(f"读取关节角度失败，错误码: {ret}")
        return None
    return joints


def read_arm_state(arm: RoboticArm) -> dict | None:
    """读取机械臂完整状态"""
    ret, state = arm.rm_get_current_arm_state()
    if ret != 0:
        print(f"读取机械臂状态失败，错误码: {ret}")
        return None
    return state


def print_joint_data(joints: list[float], arm_dof: int = 7) -> None:
    """格式化打印关节数据"""
    print("-" * 50)
    print("关节角度 (单位: 度)")
    print("-" * 50)
    for i, angle in enumerate(joints[:arm_dof]):
        print(f"  关节 {i+1}: {angle:>10.4f}°")
    print("-" * 50)


def print_arm_state(state: dict) -> None:
    """格式化打印机械臂完整状态"""
    print("=" * 50)
    print("机械臂当前状态")
    print("=" * 50)

    if "joint" in state:
        print("\n关节角度 (度):")
        for i, angle in enumerate(state["joint"]):
            print(f"  关节 {i+1}: {angle:>10.4f}°")

    if "pose" in state:
        pose = state["pose"]
        print("\n末端位姿:")
        print(f"  位置 X: {pose.get('position', [0,0,0])[0]:>10.4f} m")
        print(f"  位置 Y: {pose.get('position', [0,0,0])[1]:>10.4f} m")
        print(f"  位置 Z: {pose.get('position', [0,0,0])[2]:>10.4f} m")

    if "arm_err" in state:
        print(f"\n机械臂错误码: {state['arm_err']}")

    if "sys_err" in state:
        print(f"系统错误码: {state['sys_err']}")

    print("=" * 50)


def main():
    parser = argparse.ArgumentParser(description="读取 GEN72 机械臂关节数据")
    parser.add_argument("--ip", type=str, default="192.168.1.18", help="机械臂 IP 地址")
    parser.add_argument("--port", type=int, default=8080, help="机械臂端口号")
    parser.add_argument("--loop", action="store_true", help="循环读取模式")
    parser.add_argument("--interval", type=float, default=1.0, help="循环读取间隔 (秒)")
    parser.add_argument("--full", action="store_true", help="显示完整状态信息")
    args = parser.parse_args()

    arm = None
    try:
        arm = connect_robot(args.ip, args.port)
        print(f"机械臂自由度: {arm.arm_dof}")

        if args.loop:
            print(f"\n循环读取模式，间隔 {args.interval} 秒，按 Ctrl+C 退出\n")
            while True:
                if args.full:
                    state = read_arm_state(arm)
                    if state:
                        print_arm_state(state)
                else:
                    joints = read_joint_degree(arm)
                    if joints:
                        print_joint_data(joints, arm.arm_dof)
                time.sleep(args.interval)
        else:
            if args.full:
                state = read_arm_state(arm)
                if state:
                    print_arm_state(state)
            else:
                joints = read_joint_degree(arm)
                if joints:
                    print_joint_data(joints, arm.arm_dof)

    except ConnectionError as e:
        print(f"连接错误: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n用户中断")
    finally:
        if arm:
            arm.rm_delete_robot_arm()
            RoboticArm.rm_destroy()
            print("已断开机械臂连接")


if __name__ == "__main__":
    main()
