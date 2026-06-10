#!/bin/bash
# GEN72 ACT 策略推理脚本
# 使用训练好的 ACT 策略控制 GEN72 机械臂执行 Pick and Place 任务
#
# 使用方法:
#   bash infer.sh                                    # 使用默认模型路径推理
#   MODEL_PATH=/path/to/model bash infer.sh          # 指定模型路径
#   DURATION=120 bash infer.sh                       # 运行 120 秒
#   STRATEGY=episodic bash infer.sh                  # 录制推理过程
#   DISPLAY=true bash infer.sh                       # 可视化推理过程

set -e

# ==================== 配置参数 ====================

# 模型路径（训练输出的 pretrained_model 目录）
MODEL_PATH="${MODEL_PATH:-/home/dora/Desktop/lerobot/act_gen72_data/checkpoints/040000/pretrained_model}"

# GEN72 从臂配置
GEN72_IP="${GEN72_IP:-192.168.1.18}"
GEN72_PORT="${GEN72_PORT:-8080}"

# 推理策略: base(不录制) / episodic(按episode录制) / dagger(人机协作)
STRATEGY="${STRATEGY:-base}"

# 推理时长（秒），0 表示无限
DURATION="${DURATION:-60}"

# 控制帧率
FPS="${FPS:-30}"

# 推理设备
DEVICE="${DEVICE:-cuda}"

# 是否可视化
DISPLAY="${DISPLAY:-false}"

# 相机配置
CAMERA1_INDEX="${CAMERA1_INDEX:-/dev/v4l/by-path/pci-0000:80:14.0-usb-0:2.2:1.4-video-index0}"
CAMERA2_INDEX="${CAMERA2_INDEX:-/dev/v4l/by-path/pci-0000:80:14.0-usb-0:2.4.2:1.4-video-index0}"
CAMERA_WIDTH="${CAMERA_WIDTH:-640}"
CAMERA_HEIGHT="${CAMERA_HEIGHT:-480}"

# episodic 模式配置
NUM_EPISODES="${NUM_EPISODES:-10}"
EVAL_DATASET="${EVAL_DATASET:-gen72_eval}"
EVAL_DATA_ROOT="${EVAL_DATA_ROOT:-/home/dora/Desktop/lerobot/data_eval}"

# dagger 模式配置（人机协作需要主臂）
LEADER_PORT="${LEADER_PORT:-/dev/ttyUSB0}"

# ==================== 脚本开始 ====================

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 ACT 策略推理${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

echo -e "${YELLOW}配置:${NC}"
echo "  模型路径:     $MODEL_PATH"
echo "  推理策略:     $STRATEGY"
echo "  推理时长:     ${DURATION}s"
echo "  控制帧率:     $FPS fps"
echo "  推理设备:     $DEVICE"
echo "  GEN72 IP:     $GEN72_IP"
echo "  GEN72 端口:   $GEN72_PORT"
echo "  可视化:       $DISPLAY"
echo "  相机1:        $CAMERA1_INDEX"
echo "  相机2:        $CAMERA2_INDEX"
if [ "$STRATEGY" = "episodic" ]; then
    echo "  录制轮数:     $NUM_EPISODES"
    echo "  评估数据集:   $EVAL_DATASET"
fi
echo ""

# 检查模型路径
echo -e "${YELLOW}检查推理环境...${NC}"
if [ -d "$MODEL_PATH" ]; then
    echo -e "${GREEN}✓ 模型路径存在${NC}"
else
    echo -e "${RED}✗ 模型路径不存在: $MODEL_PATH${NC}"
    echo ""
    echo "可用的 checkpoints:"
    find /home/dora/Desktop/lerobot/outputs/train -name "pretrained_model" -type d 2>/dev/null | head -5
    exit 1
fi

# 检查 GEN72 网络
if ping -c 1 -W 2 "$GEN72_IP" > /dev/null 2>&1; then
    echo -e "${GREEN}✓ GEN72 网络正常${NC}"
else
    echo -e "${RED}✗ 无法连接 GEN72 ($GEN72_IP)${NC}"
    exit 1
fi

# 检查 GPU
if [ "$DEVICE" = "cuda" ]; then
    if command -v nvidia-smi &> /dev/null; then
        GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
        echo -e "${GREEN}✓ GPU: $GPU_NAME${NC}"
    else
        echo -e "${YELLOW}⚠ 未检测到 GPU，切换到 CPU${NC}"
        DEVICE="cpu"
    fi
fi

# 禁用 USB autosuspend
echo -e "${YELLOW}禁用 USB autosuspend...${NC}"
for dev in /sys/bus/usb/devices/4-*/power/control /sys/bus/usb/devices/4-*.*/power/control; do
    if [ -f "$dev" ]; then
        echo "on" | sudo tee "$dev" > /dev/null
    fi
done
USB_STATUS=$(cat /sys/bus/usb/devices/4-2/power/control 2>/dev/null)
if [ "$USB_STATUS" = "on" ]; then
    echo -e "${GREEN}✓ USB 电源管理已禁用${NC}"
else
    echo -e "${YELLOW}⚠ USB 电源管理禁用失败，相机可能不稳定${NC}"
fi

echo ""

# 构建命令
CMD="uv run lerobot-rollout"
CMD="$CMD --policy.path=$MODEL_PATH"
CMD="$CMD --policy.device=$DEVICE"
CMD="$CMD --robot.type=gen72_follower"
CMD="$CMD --robot.id=gen72_follower"
CMD="$CMD --robot.ip=$GEN72_IP"
CMD="$CMD --robot.port=$GEN72_PORT"
CMD="$CMD --fps=$FPS"
CMD="$CMD --strategy.type=$STRATEGY"

# 相机配置
CMD="$CMD --robot.cameras=\"{ cam_high: {type: opencv, index_or_path: $CAMERA1_INDEX, width: $CAMERA_WIDTH, height: $CAMERA_HEIGHT, fps: 30, fourcc: MJPG}, cam_low: {type: opencv, index_or_path: $CAMERA2_INDEX, width: $CAMERA_WIDTH, height: $CAMERA_HEIGHT, fps: 30, fourcc: MJPG} }\""

# 时长
if [ "$DURATION" != "0" ]; then
    CMD="$CMD --duration=$DURATION"
fi

# 可视化
if [ "$DISPLAY" = "true" ]; then
    CMD="$CMD --display_data=true"
fi

# 策略特定参数
case "$STRATEGY" in
    episodic)
        CMD="$CMD --dataset.repo_id=$EVAL_DATASET"
        CMD="$CMD --dataset.root=$EVAL_DATA_ROOT"
        CMD="$CMD --dataset.num_episodes=$NUM_EPISODES"
        CMD="$CMD --dataset.push_to_hub=false"
        ;;
    dagger)
        CMD="$CMD --teleop.type=gen72_leader"
        CMD="$CMD --teleop.id=gen72_leader"
        CMD="$CMD --teleop.port=$LEADER_PORT"
        CMD="$CMD --dataset.repo_id=$EVAL_DATASET"
        CMD="$CMD --dataset.root=$EVAL_DATA_ROOT"
        CMD="$CMD --dataset.push_to_hub=false"
        ;;
esac

# 添加额外参数
CMD="$CMD $@"

echo -e "${GREEN}启动推理...${NC}"
echo -e "${YELLOW}执行命令:${NC}"
echo "$CMD"
echo ""
echo "提示: 按 Escape 停止推理"
echo ""

eval $CMD

echo ""
echo -e "${GREEN}推理完成${NC}"
