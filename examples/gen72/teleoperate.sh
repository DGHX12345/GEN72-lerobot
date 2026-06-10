#!/bin/bash
# GEN72 遥操作启动脚本
# 使用 Dynamixel 主臂控制 Realman GEN72 从臂

set -e

# 默认配置
GEN72_IP="${GEN72_IP:-192.168.1.18}"
GEN72_PORT="${GEN72_PORT:-8080}"
LEADER_PORT="${LEADER_PORT:-/dev/ttyUSB0}"
FPS="${FPS:-30}"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 遥操作启动脚本${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# 显示配置
echo -e "${YELLOW}当前配置:${NC}"
echo "  GEN72 IP:     $GEN72_IP"
echo "  GEN72 端口:   $GEN72_PORT"
echo "  主臂串口:     $LEADER_PORT"
echo "  帧率:         $FPS fps"
echo ""

# 检查网络连接
echo -e "${YELLOW}检查 GEN72 网络连接...${NC}"
if ping -c 1 -W 2 "$GEN72_IP" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ GEN72 网络连接正常${NC}"
else
    echo -e "${RED}✗ 无法连接到 GEN72 ($GEN72_IP)${NC}"
    echo "  请检查:"
    echo "  1. 机械臂是否已上电"
    echo "  2. 网络连接是否正确"
    echo "  3. IP 地址是否正确"
    exit 1
fi

# 检查串口
echo -e "${YELLOW}检查主臂串口...${NC}"
if [ -e "$LEADER_PORT" ]; then
    echo -e "${GREEN}✓ 主臂串口存在 ($LEADER_PORT)${NC}"
else
    echo -e "${RED}✗ 主臂串口不存在 ($LEADER_PORT)${NC}"
    echo "  可用串口:"
    ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo "  (无可用串口)"
    exit 1
fi

echo ""
echo -e "${GREEN}启动遥操作...${NC}"
echo "按 Ctrl+C 停止"
echo ""

# 启动遥操作
uv run lerobot-teleoperate \
    --robot.type=gen72_follower \
    --robot.id=gen72_arm \
    --robot.ip="$GEN72_IP" \
    --robot.port="$GEN72_PORT" \
    --teleop.type=gen72_leader \
    --teleop.id=gen72_leader \
    --teleop.port="$LEADER_PORT" \
    --fps="$FPS" \
    "$@"
