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
Configuration for Realman Gen72 follower arm.
"""

from dataclasses import dataclass, field

from lerobot.cameras import CameraConfig

from ..config import RobotConfig


@RobotConfig.register_subclass("gen72_follower")
@dataclass
class Gen72FollowerConfig(RobotConfig):
    """Configuration for Realman Gen72 robot arm (follower)."""

    # Network configuration
    ip: str = "192.168.1.18"
    port: int = 8080

    # Gripper configuration via Modbus
    gripper_modbus_port: int = 1
    gripper_modbus_baudrate: int = 115200
    gripper_modbus_data_bits: int = 2
    gripper_register_address: int = 40000
    gripper_open_value: int = 100
    gripper_close_value: int = 10

    # Tool frame name (configured in Realman controller)
    tool_frame: str = "lebai2"

    # Motion parameters
    move_speed: int = 20  # Joint move speed (deg/s)

    # Safety limits
    max_relative_target: float | None = None

    # Cameras
    cameras: dict[str, CameraConfig] = field(default_factory=dict)
