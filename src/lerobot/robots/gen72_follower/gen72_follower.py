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
Realman Gen72 follower arm implementation.

This module provides control for the Realman Gen72 7-DOF robot arm
using the official Robotic-Arm SDK.
"""

import logging
import time
from functools import cached_property

from lerobot.cameras import make_cameras_from_configs
from lerobot.types import RobotAction, RobotObservation
from lerobot.utils.decorators import check_if_already_connected, check_if_not_connected

from ..robot import Robot
from .config_gen72_follower import Gen72FollowerConfig

logger = logging.getLogger(__name__)

# Joint names for Gen72 (7-DOF + gripper)
GEN72_JOINT_NAMES = [
    "joint_1",
    "joint_2",
    "joint_3",
    "joint_4",
    "joint_5",
    "joint_6",
    "joint_7",
    "gripper",
]

class Gen72Follower(Robot):
    """
    Realman Gen72 7-DOF robot arm follower.

    This class provides control interface for the Gen72 arm using the
    Realman Robotic-Arm SDK. It supports:
    - 7 DOF joint position control
    - Modbus-based gripper control
    - Camera integration for visual observations
    """

    config_class = Gen72FollowerConfig
    name = "gen72_follower"

    def __init__(self, config: Gen72FollowerConfig):
        super().__init__(config)
        self.config = config

        # Lazy import to avoid dependency issues
        self._robot = None
        self._write_params = None

        # Joint state arrays (cached from last action sent for fast observation)
        self._joint_positions = [0.0] * 7
        self._gripper_state = 1  # 1 = open, 0 = closed
        self._last_action_sent = None  # Cache last action for observation

        # Cameras
        self.cameras = make_cameras_from_configs(config.cameras)

    def _init_robot_arm(self):
        """Initialize connection to Gen72 arm using Robotic-Arm SDK."""
        from Robotic_Arm.rm_robot_interface import (
            RoboticArm,
            rm_peripheral_read_write_params_t,
            rm_thread_mode_e,
        )

        # Create robot arm connection
        self._robot = RoboticArm(rm_thread_mode_e.RM_TRIPLE_MODE_E)
        handle = self._robot.rm_create_robot_arm(self.config.ip, self.config.port)

        if handle.id == -1:
            raise ConnectionError(
                f"Failed to connect to Gen72 at {self.config.ip}:{self.config.port}"
            )

        logger.info(f"Connected to Gen72, handle ID: {handle.id}")

        # Configure arm
        self._robot.rm_set_arm_run_mode(2)  # Set run mode
        self._robot.rm_set_tool_voltage(3)  # Set tool voltage

        # Configure Modbus for gripper
        self._robot.rm_set_modbus_mode(
            self.config.gripper_modbus_port,
            self.config.gripper_modbus_baudrate,
            self.config.gripper_modbus_data_bits,
        )

        # Initialize gripper write parameters
        self._write_params = rm_peripheral_read_write_params_t(
            self.config.gripper_modbus_port,
            self.config.gripper_register_address,
            1,
        )

        # Open gripper initially
        self._robot.rm_write_single_register(
            self._write_params, self.config.gripper_open_value
        )
        self._gripper_state = 1

        # Set tool frame
        if self.config.tool_frame:
            self._robot.rm_change_tool_frame(self.config.tool_frame)

        # Move to initial position (all joints at 0)
        initial_pos = [0.0] * 7
        self._robot.rm_movej(initial_pos, self.config.move_speed, 0, 0, 1)

    @property
    def _motors_ft(self) -> dict[str, type]:
        """Feature types for motors (joints + gripper)."""
        return {f"{name}.pos": float for name in GEN72_JOINT_NAMES}

    @property
    def _cameras_ft(self) -> dict[str, tuple]:
        """Feature types for cameras."""
        return {
            cam: (self.config.cameras[cam].height, self.config.cameras[cam].width, 3)
            for cam in self.cameras
        }

    @cached_property
    def observation_features(self) -> dict[str, type | tuple]:
        """Observation features: joint positions + gripper + camera images."""
        return {**self._motors_ft, **self._cameras_ft}

    @cached_property
    def action_features(self) -> dict[str, type]:
        """Action features: joint positions + gripper."""
        return self._motors_ft

    @property
    def is_connected(self) -> bool:
        """Check if robot and cameras are connected."""
        robot_connected = self._robot is not None
        cameras_connected = all(cam.is_connected for cam in self.cameras.values())
        return robot_connected and cameras_connected

    @check_if_already_connected
    def connect(self, calibrate: bool = True) -> None:
        """Connect to Gen72 arm and cameras."""
        logger.info(f"Connecting to Gen72 at {self.config.ip}:{self.config.port}...")
        self._init_robot_arm()

        # Connect cameras
        for cam in self.cameras.values():
            cam.connect()

        self.configure()
        logger.info(f"{self} connected.")

    @property
    def is_calibrated(self) -> bool:
        """Gen72 uses absolute encoders, always calibrated."""
        return True

    def calibrate(self) -> None:
        """Gen72 has absolute encoders, no calibration needed."""
        logger.info("Gen72 uses absolute encoders, no calibration required.")

    def configure(self) -> None:
        """Configure the robot arm (no-op for Gen72)."""
        pass

    @check_if_not_connected
    def get_observation(self) -> RobotObservation:
        """Get current observation from robot arm and cameras.

        For performance optimization (following the reference implementation),
        this uses cached joint positions from send_action() instead of calling
        rm_get_joint_degree() every time, which is slow over network.
        Only reads from robot API on first call before any action is sent.
        """
        start = time.perf_counter()

        # Use cached joint positions for fast observation
        # Only read from robot API if no action has been sent yet (first call)
        if self._last_action_sent is None:
            result = self._robot.rm_get_joint_degree()
            if result[0] == 0:
                self._joint_positions = list(result[1])
            else:
                logger.warning(f"Failed to read joint positions, error code: {result[0]}")

        # Build observation dict with joint positions (from cache)
        obs_dict = {}
        for i, name in enumerate(GEN72_JOINT_NAMES[:-1]):  # joints 1-7
            obs_dict[f"{name}.pos"] = round(self._joint_positions[i], 2)

        # Add gripper state (100 = open, 10 = closed)
        gripper_value = 100.0 if self._gripper_state == 1 else 10.0
        obs_dict["gripper.pos"] = gripper_value

        dt_ms = (time.perf_counter() - start) * 1e3
        logger.debug(f"{self} read state: {dt_ms:.1f}ms")

        # Capture images from cameras (use async_read for better performance)
        for cam_key, cam in self.cameras.items():
            start = time.perf_counter()
            obs_dict[cam_key] = cam.async_read()
            dt_ms = (time.perf_counter() - start) * 1e3
            logger.debug(f"{self} read {cam_key}: {dt_ms:.1f}ms")

        return obs_dict

    @check_if_not_connected
    def send_action(self, action: RobotAction) -> RobotAction:
        """
        Send action command to Gen72 arm.

        Uses high-follow mode (rm_movej_canfd with follow=True) for better
        responsiveness, matching the reference implementation.

        Args:
            action: Dictionary with joint positions and gripper command.
                    Keys should be "{joint_name}.pos" format.

        Returns:
            The action actually sent (may be clipped for safety).
        """
        # Extract joint positions from action dict
        joint_targets = [0.0] * 7
        for i, name in enumerate(GEN72_JOINT_NAMES[:-1]):
            key = f"{name}.pos"
            if key in action:
                joint_targets[i] = float(action[key])

        # Extract gripper command
        gripper_key = "gripper.pos"
        gripper_target = action.get(gripper_key, 100.0)

        # Send joint positions using CAN FD transparent transmission
        # Use high-follow mode: rm_movej_canfd(joint, follow=True, expand=0, block_time=2, loop=100)
        # This matches the reference implementation for better responsiveness
        self._robot.rm_movej_canfd(joint_targets, True, 0, 2, 100)

        # Cache the sent joint positions for get_observation()
        self._joint_positions = joint_targets.copy()
        self._last_action_sent = joint_targets

        # Control gripper based on threshold (same logic as reference)
        # < 21 means close, > 79 means open
        if gripper_target < 21 and self._gripper_state == 1:
            self._robot.rm_write_single_register(
                self._write_params, self.config.gripper_close_value
            )
            self._gripper_state = 0
        elif gripper_target > 79 and self._gripper_state == 0:
            self._robot.rm_write_single_register(
                self._write_params, self.config.gripper_open_value
            )
            self._gripper_state = 1

        # Return the action actually sent
        sent_action = {f"{name}.pos": joint_targets[i] for i, name in enumerate(GEN72_JOINT_NAMES[:-1])}
        sent_action["gripper.pos"] = 100.0 if self._gripper_state == 1 else 10.0
        return sent_action

    @check_if_not_connected
    def disconnect(self) -> None:
        """Disconnect from Gen72 arm and cameras."""
        # Disconnect cameras
        for cam in self.cameras.values():
            cam.disconnect()

        # Delete robot arm connection
        if self._robot is not None:
            self._robot.rm_delete_robot_arm()
            self._robot = None

        logger.info(f"{self} disconnected.")
