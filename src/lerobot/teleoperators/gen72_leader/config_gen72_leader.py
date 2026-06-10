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
Configuration for Gen72 leader arm (Dynamixel-based teleoperation arm).
"""

from dataclasses import dataclass

from ..config import TeleoperatorConfig


@TeleoperatorConfig.register_subclass("gen72_leader")
@dataclass
class Gen72LeaderConfig(TeleoperatorConfig):
    """
    Configuration for Gen72 leader arm.

    This is a 7-DOF + gripper Dynamixel-based arm used to teleoperate
    the Realman Gen72 follower arm.
    """

    # Serial port for Dynamixel bus
    port: str = "/dev/ttyUSB0"

    # Baudrate for Dynamixel communication (2M based on original implementation)
    baudrate: int = 2_000_000

    # Motor model (xl330-m288 is commonly used)
    motor_model: str = "xl330-m288"

    # Gripper configuration
    gripper_open_pos: float = 50.0

    # Conversion factor: Dynamixel position units to degrees
    # Default: 1024 units = 90 degrees (from original implementation)
    position_to_degree_factor: float = 90.0 / 1024.0

    # Joints that need to be inverted (based on original implementation)
    inverted_joints: list[int] | None = None

    def __post_init__(self):
        # Default inverted joints: none (based on testing)
        if self.inverted_joints is None:
            self.inverted_joints = []
