#!/bin/bash
# GEN72 数据采集脚本
# 使用 Dynamixel 主臂遥操作 GEN72 从臂并采集数据
#
# 使用方法:
#   bash record.sh                              # 使用默认配置采集
#   DATASET_NAME=my_task bash record.sh         # 指定数据集名称
#   NUM_EPISODES=10 bash record.sh              # 指定采集轮数
#   FPS=20 bash record.sh                       # 指定帧率
#   REPO_ID=user/dataset bash record.sh         # 上传到 HuggingFace Hub

set -e

# ==================== 配置参数 ====================

# GEN72 从臂 IP 地址
GEN72_IP="${GEN72_IP:-192.168.1.18}"

# GEN72 从臂端口号
GEN72_PORT="${GEN72_PORT:-8080}"

# 主臂 Dynamixel 串口
LEADER_PORT="${LEADER_PORT:-/dev/ttyUSB0}"

# 主臂 ID（用于标定文件匹配）
LEADER_ID="${LEADER_ID:-gen72_leader}"

# 数据采集帧率 (fps)
FPS="${FPS:-30}"

# HuggingFace 仓库 ID（留空则只保存本地）
REPO_ID="${REPO_ID:-}"

# 本地数据集名称
DATASET_NAME="${DATASET_NAME:-gen72_dataset}"

# 数据存放目录
DATA_ROOT="${DATA_ROOT:-/home/dora/Desktop/lerobot/data}"

# 采集轮数（每轮为一个 episode）
NUM_EPISODES="${NUM_EPISODES:-40}"

# 每轮录制时长（秒）
EPISODE_TIME="${EPISODE_TIME:-60}"

# 环境复位时长（秒），两轮之间的等待时间
RESET_TIME="${RESET_TIME:-15}"

# 是否续采（继续之前的数据集）
RESUME="${RESUME:-false}"

# 相机配置（奥比中光 Gemini 335）
# 使用 by-path 路径，避免 USB 重新枚举后设备号变化
# 相机1：usb-0:2.2 接口1.4（对应 /dev/video10）
CAMERA1_INDEX="${CAMERA1_INDEX:-/dev/v4l/by-path/pci-0000:80:14.0-usb-0:2.2:1.4-video-index0}"
# 相机2：usb-0:2.4.2 接口1.4（对应 /dev/video18）
CAMERA2_INDEX="${CAMERA2_INDEX:-/dev/v4l/by-path/pci-0000:80:14.0-usb-0:2.4.2:1.4-video-index0}"
# 相机分辨率
CAMERA_WIDTH="${CAMERA_WIDTH:-640}"
CAMERA_HEIGHT="${CAMERA_HEIGHT:-480}"
# 相机帧率
CAMERA_FPS="${CAMERA_FPS:-30}"

# ==================== 脚本开始 ====================

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 数据采集${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

echo -e "${YELLOW}配置:${NC}"
echo "  GEN72 IP:     $GEN72_IP"
echo "  GEN72 端口:   $GEN72_PORT"
echo "  主臂串口:     $LEADER_PORT"
echo "  主臂 ID:      $LEADER_ID"
echo "  帧率:         $FPS fps"
echo "  数据集名称:   $DATASET_NAME"
echo "  数据存放目录: $DATA_ROOT"
echo "  采集轮数:     $NUM_EPISODES"
echo "  每轮时长:     $EPISODE_TIME 秒"
echo "  复位时长:     $RESET_TIME 秒"
echo "  续采模式:     $RESUME"
echo "  相机1:        $CAMERA1_INDEX"
echo "  相机2:        $CAMERA2_INDEX"
echo "  相机分辨率:   ${CAMERA_WIDTH}x${CAMERA_HEIGHT}"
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

# 禁用 USB autosuspend，防止相机在 CPU 负载高时被系统挂起导致断开
# 参考: dmesg 中 "Failed to suspend device, error -71" (EPROTO)
echo -e "${YELLOW}禁用 USB autosuspend...${NC}"
for dev in /sys/bus/usb/devices/4-*/power/control /sys/bus/usb/devices/4-*.*/power/control; do
    if [ -f "$dev" ]; then
        echo "on" | sudo tee "$dev" > /dev/null
    fi
done
# 验证
USB_STATUS=$(cat /sys/bus/usb/devices/4-2/power/control 2>/dev/null)
if [ "$USB_STATUS" = "on" ]; then
    echo -e "${GREEN}✓ USB 电源管理已禁用${NC}"
else
    echo -e "${RED}✗ USB 电源管理禁用失败，请手动运行: echo on | sudo tee /sys/bus/usb/devices/4-2*/power/control${NC}"
fi

echo ""
echo -e "${GREEN}启动数据采集...${NC}"
echo "按 Ctrl+C 停止当前轮次"
echo ""

# 构建命令
CMD="uv run lerobot-record"
CMD="$CMD --robot.type=gen72_follower"
CMD="$CMD --robot.id=gen72_follower"
CMD="$CMD --robot.ip=$GEN72_IP"
CMD="$CMD --robot.port=$GEN72_PORT"
CMD="$CMD --teleop.type=gen72_leader"
CMD="$CMD --teleop.id=$LEADER_ID"
CMD="$CMD --teleop.port=$LEADER_PORT"
CMD="$CMD --dataset.fps=$FPS"
CMD="$CMD --dataset.num_episodes=$NUM_EPISODES"
CMD="$CMD --dataset.episode_time_s=$EPISODE_TIME"
CMD="$CMD --dataset.reset_time_s=$RESET_TIME"
CMD="$CMD --dataset.repo_id=$DATASET_NAME"
CMD="$CMD --dataset.root=$DATA_ROOT"

# 添加相机配置（JSON 格式，使用 MJPG 压缩格式降低 USB 带宽占用）
CMD="$CMD --robot.cameras=\"{ cam_high: {type: opencv, index_or_path: $CAMERA1_INDEX, width: $CAMERA_WIDTH, height: $CAMERA_HEIGHT, fps: $CAMERA_FPS, fourcc: MJPG}, cam_low: {type: opencv, index_or_path: $CAMERA2_INDEX, width: $CAMERA_WIDTH, height: $CAMERA_HEIGHT, fps: $CAMERA_FPS, fourcc: MJPG} }\""

# 默认不上传到 HuggingFace Hub（避免代理问题）
CMD="$CMD --dataset.push_to_hub=false"

# 续采模式
if [ "$RESUME" = "true" ]; then
    CMD="$CMD --resume=true"
fi

# 如果指定了 HuggingFace repo_id，添加上传配置
if [ -n "$REPO_ID" ]; then
    CMD="$CMD --dataset.repo_id=$REPO_ID"
    CMD="$CMD --dataset.push_to_hub=true"
fi

# 添加额外参数
CMD="$CMD $@"

echo -e "${YELLOW}执行命令:${NC}"
echo "$CMD"
echo ""

eval $CMD

echo ""
echo -e "${GREEN}数据采集完成${NC}"
