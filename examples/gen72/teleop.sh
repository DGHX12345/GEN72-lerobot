#!/bin/bash
# GEN72 遥操作脚本
# 使用 Dynamixel 主臂控制 Realman GEN72 从臂

set -e

# 默认配置
GEN72_IP="${GEN72_IP:-192.168.1.18}"
GEN72_PORT="${GEN72_PORT:-8080}"
LEADER_PORT="${LEADER_PORT:-/dev/ttyUSB0}"
LEADER_ID="${LEADER_ID:-gen72_leader}"
FPS="${FPS:-30}"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 遥操作${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}配置:${NC}"
echo "  GEN72 IP:     $GEN72_IP"
echo "  GEN72 端口:   $GEN72_PORT"
echo "  主臂串口:     $LEADER_PORT"
echo "  主臂 ID:      $LEADER_ID"
echo "  帧率:         $FPS fps"
echo ""

# 检查网络
echo -e "${YELLOW}检查 GEN72 连接...${NC}"
if ping -c 1 -W 2 "$GEN72_IP" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ GEN72 网络正常${NC}"
else
    echo -e "${RED}✗ 无法连接 GEN72 ($GEN72_IP)${NC}"
    exit 1
fi

# 检查串口
if [ -e "$LEADER_PORT" ]; then
    echo -e "${GREEN}✓ 主臂串口正常${NC}"
else
    echo -e "${RED}✗ 主臂串口不存在 ($LEADER_PORT)${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}启动遥操作...${NC}"
echo "按 Ctrl+C 停止"
echo ""

# 启动遥操作
uv run python -c "
import time
import signal
import sys

# 信号处理
running = True
def signal_handler(sig, frame):
    global running
    print('\n正在停止...')
    running = False

signal.signal(signal.SIGINT, signal_handler)

# 导入模块
from lerobot.robots.gen72_follower import Gen72Follower, Gen72FollowerConfig
from lerobot.teleoperators.gen72_leader import Gen72Leader, Gen72LeaderConfig

# 配置
follower_config = Gen72FollowerConfig(
    id='gen72_follower',
    ip='$GEN72_IP',
    port=$GEN72_PORT,
)

leader_config = Gen72LeaderConfig(
    id='$LEADER_ID',
    port='$LEADER_PORT',
    baudrate=2000000,
)

# 先连接主臂
print('连接主臂...')
leader = Gen72Leader(leader_config)
leader.connect()
print('主臂已连接')

# 再连接从臂
print('连接 GEN72 从臂...')
follower = Gen72Follower(follower_config)
follower.connect()
print('GEN72 从臂已连接')

print()
print('=' * 50)
print('遥操作运行中，按 Ctrl+C 停止')
print('=' * 50)
print()

# 遥操作循环
fps = $FPS
interval = 1.0 / fps
loop_count = 0

try:
    while running:
        start = time.perf_counter()

        # 读取主臂位置
        action = leader.get_action()

        # 发送到从臂
        follower.send_action(action)

        # 控制帧率
        elapsed = time.perf_counter() - start
        sleep_time = interval - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)

        # 每秒打印状态
        loop_count += 1
        if loop_count % fps == 0:
            actual_fps = 1.0 / (time.perf_counter() - start + sleep_time if sleep_time > 0 else elapsed)
            joints = [f'{v:.1f}' for k, v in action.items() if 'joint' in k]
            gripper = action.get('gripper.pos', 0)
            print(f'FPS: {actual_fps:.1f} | 关节: [{', '.join(joints)}] | 夹爪: {gripper:.0f}')

except Exception as e:
    print(f'错误: {e}')

finally:
    print()
    print('断开连接...')
    leader.disconnect()
    follower.disconnect()
    print('已断开')
"

echo ""
echo -e "${GREEN}遥操作结束${NC}"
