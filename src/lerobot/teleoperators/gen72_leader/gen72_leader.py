#!/usr/bin/env python

# Copyright 2024 The HuggingFace Inc. team. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Gen72 leader arm implementation (Dynamixel-based teleoperation arm).

This module provides a 7-DOF + gripper Dynamixel arm for teleoperating
the Realman Gen72 follower arm.
"""

import logging
import time
from functools import cached_property

from lerobot.motors import Motor, MotorCalibration, MotorNormMode
from lerobot.motors.dynamixel import (
    DriveMode,
    DynamixelMotorsBus,
    OperatingMode,
)
from lerobot.types import RobotAction
from lerobot.utils.decorators import check_if_already_connected, check_if_not_connected

from ..teleoperator import Teleoperator
from .config_gen72_leader import Gen72LeaderConfig

logger = logging.getLogger(__name__)

# Joint names matching Gen72 (7-DOF + gripper)
GEN72_LEADER_JOINT_NAMES = [
    "joint_1",
    "joint_2",
    "joint_3",
    "joint_4",
    "joint_5",
    "joint_6",
    "joint_7",
    "gripper",
]


class Gen72Leader(Teleoperator):
    """
    Gen72 leader arm for teleoperation.

    This is a 7-DOF + gripper Dynamixel-based arm that reads joint positions
    and converts them to commands for the Gen72 follower arm.

    The conversion from Dynamixel position to Gen72 joint angle follows
    the formula: angle = (position / 1024) * 90 degrees
    """

    config_class = Gen72LeaderConfig
    name = "gen72_leader"

    def __init__(self, config: Gen72LeaderConfig):
        super().__init__(config)
        self.config = config

        # Create motor configuration for 7 joints + gripper
        norm_mode = MotorNormMode.DEGREES
        self.bus = DynamixelMotorsBus(
            port=self.config.port,
            motors={
                "joint_1": Motor(1, config.motor_model, norm_mode),
                "joint_2": Motor(2, config.motor_model, norm_mode),
                "joint_3": Motor(3, config.motor_model, norm_mode),
                "joint_4": Motor(4, config.motor_model, norm_mode),
                "joint_5": Motor(5, config.motor_model, norm_mode),
                "joint_6": Motor(6, config.motor_model, norm_mode),
                "joint_7": Motor(7, config.motor_model, norm_mode),
                "gripper": Motor(8, config.motor_model, MotorNormMode.RANGE_0_100),
            },
            calibration=self.calibration,
        )

    @cached_property
    def action_features(self) -> dict[str, type]:
        """Action features produced by this teleoperator."""
        return {f"{motor}.pos": float for motor in self.bus.motors}

    @property
    def feedback_features(self) -> dict[str, type]:
        """Feedback features (empty - no force feedback implemented)."""
        return {}

    @property
    def is_connected(self) -> bool:
        """Check if Dynamixel bus is connected."""
        return self.bus.is_connected

    @check_if_already_connected
    def connect(self, calibrate: bool = True) -> None:
        """Connect to Dynamixel bus and calibrate if needed."""
        # Set baudrate before connecting (important for handshake)
        self.bus.default_baudrate = self.config.baudrate

        # Open port without handshake first
        if not self.bus.port_handler.openPort():
            raise ConnectionError(f"Failed to open port '{self.config.port}'")

        # Set the correct baudrate
        self.bus.set_baudrate(self.config.baudrate)

        # Set timeout BEFORE handshake (important for ping to work reliably)
        self.bus.set_timeout()

        # Now perform handshake (motor detection)
        self.bus._handshake()

        if not self.is_calibrated and calibrate:
            logger.info(
                "No calibration found or mismatch detected, running calibration..."
            )
            self.calibrate()

        self.configure()
        logger.info(f"{self} connected.")

    @property
    def is_calibrated(self) -> bool:
        """Check if motors are calibrated."""
        return self.bus.is_calibrated

    def calibrate(self) -> None:
        """
        Run calibration procedure for the leader arm.

        Calibration aligns the leader arm's zero position with the Gen72 follower's zero position.
        The Gen72 will first move to its zero position (all joints at 0 degrees),
        then the user should manually move the leader arm to match that pose.

        This calibration only records the homing offset (zero point), not the range of motion,
        since the leader arm is unlimited in rotation.
        """
        self.bus.disable_torque()

        # If calibration file exists, use it without asking
        if self.calibration:
            logger.info(f"Using existing calibration for {self.id}")
            self.bus.write_calibration(self.calibration)
            return

        logger.info(f"\nRunning calibration of {self}")

        # Set extended position mode for all motors
        for motor in self.bus.motors:
            self.bus.write("Operating_Mode", motor, OperatingMode.EXTENDED_POSITION.value)

        # Set drive mode for inverted joints
        drive_modes = {}
        for i, motor in enumerate(self.bus.motors):
            if i in self.config.inverted_joints:
                self.bus.write("Drive_Mode", motor, DriveMode.INVERTED.value)
                drive_modes[motor] = 1
            else:
                drive_modes[motor] = 0

        print("\n" + "=" * 60)
        print("GEN72 主臂标定流程")
        print("=" * 60)
        print("\n步骤 1: GEN72 从臂将移动到零位（所有关节 0 度）")
        print("        请确保从臂周围无障碍物！")
        input("\n按 ENTER 继续，GEN72 将移动到零位...")

        # Move Gen72 to zero position (this will be done by the robot when connected)
        # For now, we just prompt the user
        print("\n" + "-" * 60)
        print("步骤 2: 请将主臂移动到与 GEN72 相同的姿态（零位）")
        print("        主臂各关节应与从臂对齐")
        print("        夹爪应处于打开状态")
        print("-" * 60)
        input("\n主臂已对齐到零位后，按 ENTER 记录零点...")

        # Read current positions as homing offsets (raw values, no normalization)
        # The current position becomes the zero reference
        homing_offsets = {}
        print("\n读取电机位置...")
        for motor in self.bus.motors:
            # Read raw position without normalization
            raw_pos = self.bus.read("Present_Position", motor, normalize=False)
            # homing_offset = -present_position makes current position the zero point
            homing_offsets[motor] = -int(raw_pos)
            print(f"  {motor}: 原始位置={raw_pos}, 零点偏移={homing_offsets[motor]}")

        # Build calibration data
        # For unlimited rotation motors, use full range (0-4095)
        self.calibration = {}
        for motor, m in self.bus.motors.items():
            self.calibration[motor] = MotorCalibration(
                id=m.id,
                drive_mode=drive_modes[motor],
                homing_offset=homing_offsets[motor],
                range_min=0,      # Full range for unlimited rotation
                range_max=4095,   # Full range for unlimited rotation
            )

        self.bus.write_calibration(self.calibration)
        self._save_calibration()

        print("\n" + "=" * 60)
        print(f"标定完成！已保存到: {self.calibration_fpath}")
        print("=" * 60 + "\n")

    def configure(self) -> None:
        """Configure motors for teleoperation (torque disabled for manual control)."""
        self.bus.disable_torque()
        self.bus.configure_motors()

        # Set extended position mode for all motors
        for motor in self.bus.motors:
            try:
                self.bus.write("Operating_Mode", motor, OperatingMode.EXTENDED_POSITION.value)
            except Exception as e:
                logger.warning(f"Failed to configure {motor}: {e}")

    def setup_motors(self) -> None:
        """Interactive motor setup (set motor IDs)."""
        for motor in reversed(list(self.bus.motors.keys())):
            input(f"Connect the controller board to the '{motor}' motor only and press enter.")
            self.bus.setup_motor(motor)
            print(f"'{motor}' motor id set to {self.bus.motors[motor].id}")

    @check_if_not_connected
    def get_action(self) -> RobotAction:
        """
        Read current position from leader arm and convert to Gen72 action format.

        The conversion follows the original implementation:
        - Read raw Dynamixel position (with homing offset applied)
        - Convert to degrees: (pos / 1024) * 90
        - Some joints are inverted (joint_2, joint_6)
        - Gripper is converted to 0-100 range

        Uses sync_read for batch reading all motors at once (much faster than
        reading one by one).
        """
        start = time.perf_counter()

        # Batch read all motor positions at once (much faster than individual reads)
        raw_positions = self.bus.sync_read("Present_Position", normalize=False)

        # Convert positions to action dict
        action = {}
        for i, motor in enumerate(self.bus.motors):
            raw_pos = raw_positions[motor]

            if motor == "gripper":
                # Convert gripper to 0-100 range for Gen72
                # Original formula: (1 + pos / 700) * 100, clamped to [0, 100]
                gripper_value = max(0, min(100, (1 + raw_pos / 700) * 100))
                action[f"{motor}.pos"] = round(gripper_value, 2)
            else:
                # Convert position to degrees
                # Original: (pos / 1024) * 90
                angle = (raw_pos / 1024.0) * 90.0

                # Apply inversion for specific joints (joint_2 and joint_6)
                if i in self.config.inverted_joints:
                    angle = -angle

                action[f"{motor}.pos"] = round(angle, 2)

        dt_ms = (time.perf_counter() - start) * 1e3
        logger.debug(f"{self} read action: {dt_ms:.1f}ms")
        return action

    def send_feedback(self, feedback: dict[str, float]) -> None:
        """Send feedback to leader arm (not implemented)."""
        raise NotImplementedError("Force feedback not implemented for Gen72 leader")

    @check_if_not_connected
    def disconnect(self) -> None:
        """Disconnect from Dynamixel bus."""
        self.bus.disconnect()
        logger.info(f"{self} disconnected.")
