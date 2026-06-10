#!/bin/bash
# GEN72 主臂标定脚本
# 将主臂零位与 GEN72 从臂零位对齐

set -e

# 默认配置
GEN72_IP="${GEN72_IP:-192.168.1.18}"
GEN72_PORT="${GEN72_PORT:-8080}"
LEADER_PORT="${LEADER_PORT:-/dev/ttyUSB0}"
LEADER_ID="${LEADER_ID:-gen72_leader}"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 主臂标定脚本${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

echo -e "${YELLOW}配置:${NC}"
echo "  GEN72 IP:     $GEN72_IP"
echo "  GEN72 端口:   $GEN72_PORT"
echo "  主臂串口:     $LEADER_PORT"
echo "  主臂 ID:      $LEADER_ID"
echo ""

# 检查串口
if [ ! -e "$LEADER_PORT" ]; then
    echo -e "${RED}错误: 串口 $LEADER_PORT 不存在${NC}"
    echo "可用串口:"
    ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  (无)"
    exit 1
fi

echo -e "${YELLOW}标定流程说明:${NC}"
echo "1. GEN72 从臂会移动到零位（所有关节 0 度）"
echo "2. 你需要手动将主臂移动到与从臂相同的姿态"
echo "3. 按下回车后，记录主臂当前位置作为零点"
echo ""
echo -e "${RED}警告: GEN72 将会移动，请确保周围无障碍物！${NC}"
echo ""

read -p "准备好后按 ENTER 开始标定..."

# 先让 GEN72 回零位
echo ""
echo -e "${YELLOW}正在将 GEN72 移动到零位...${NC}"

uv run python -c "
from Robotic_Arm.rm_robot_interface import RoboticArm, rm_thread_mode_e

# 连接 GEN72
robot = RoboticArm(rm_thread_mode_e.RM_TRIPLE_MODE_E)
handle = robot.rm_create_robot_arm('$GEN72_IP', $GEN72_PORT)

if handle.id == -1:
    print('错误: 无法连接到 GEN72')
    exit(1)

print('已连接到 GEN72')

# 移动到零位
print('移动到零位中...')
zero_pos = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
ret = robot.rm_movej(zero_pos, 20, 0, 0, 1)

if ret == 0:
    print('GEN72 已到达零位')
else:
    print(f'移动失败，错误码: {ret}')

robot.rm_delete_robot_arm()
"

if [ $? -ne 0 ]; then
    echo -e "${RED}GEN72 移动失败${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}GEN72 已到达零位${NC}"
echo ""

# 运行主臂标定
echo -e "${YELLOW}开始主臂标定...${NC}"
echo ""

uv run python -c "
from lerobot.teleoperators.gen72_leader import Gen72Leader, Gen72LeaderConfig

config = Gen72LeaderConfig(
    id='$LEADER_ID',
    port='$LEADER_PORT',
    baudrate=2000000,  # 2M baudrate
)

leader = Gen72Leader(config)

# Open port and set baudrate
leader.bus.port_handler.openPort()
leader.bus.set_baudrate(config.baudrate)

# Run calibration
leader.calibrate()

leader.bus.port_handler.closePort()
print('标定完成!')
"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  标定完成！${NC}"
echo -e "${GREEN}========================================${NC}"
