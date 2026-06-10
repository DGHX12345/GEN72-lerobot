#!/bin/bash
# GEN72 ACT 策略训练脚本
# 使用采集的 Pick and Place 数据训练 ACT (Action Chunking with Transformers) 策略
#
# 使用方法:
#   bash train.sh                              # 使用默认配置训练
#   BATCH_SIZE=16 bash train.sh                # 增大 batch size (需要更多显存)
#   STEPS=100000 bash train.sh                 # 增加训练步数
#   RESUME=true bash train.sh                  # 从上次中断处继续训练
#   WANDB=true bash train.sh                   # 启用 WandB 日志

set -e

# ==================== 配置参数 ====================

# 数据集配置
DATASET_NAME="${DATASET_NAME:-gen72_dataset}"
DATA_ROOT="${DATA_ROOT:-/home/dora/Desktop/lerobot/data}"

# 策略配置
POLICY_TYPE="${POLICY_TYPE:-act}"

# 训练设备
DEVICE="${DEVICE:-cuda}"

# 训练超参数
BATCH_SIZE="${BATCH_SIZE:-8}"
STEPS="${STEPS:-50000}"
SAVE_FREQ="${SAVE_FREQ:-5000}"
EVAL_FREQ="${EVAL_FREQ:-5000}"
LOG_FREQ="${LOG_FREQ:-200}"

# 输出目录
OUTPUT_DIR="${OUTPUT_DIR:-/home/dora/Desktop/lerobot/outputs/train/act_gen72}"
JOB_NAME="${JOB_NAME:-act_gen72_pick_place}"

# 是否从 checkpoint 继续训练
RESUME="${RESUME:-false}"

# WandB 日志
WANDB="${WANDB:-false}"

# 学习率 (ACT 默认 1e-5)
LR="${LR:-1e-5}"

# ==================== 脚本开始 ====================

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  GEN72 ACT 策略训练${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

echo -e "${YELLOW}配置:${NC}"
echo "  策略类型:     $POLICY_TYPE"
echo "  数据集:       $DATASET_NAME"
echo "  数据目录:     $DATA_ROOT"
echo "  训练设备:     $DEVICE"
echo "  Batch Size:   $BATCH_SIZE"
echo "  训练步数:     $STEPS"
echo "  保存间隔:     $SAVE_FREQ 步"
echo "  评估间隔:     $EVAL_FREQ 步"
echo "  输出目录:     $OUTPUT_DIR"
echo "  继续训练:     $RESUME"
echo "  WandB:        $WANDB"
echo ""

# 检查 GPU
echo -e "${YELLOW}检查训练环境...${NC}"
if [ "$DEVICE" = "cuda" ]; then
    if command -v nvidia-smi &> /dev/null; then
        GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)
        GPU_MEM=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader | head -1)
        echo -e "${GREEN}✓ GPU: $GPU_NAME ($GPU_MEM)${NC}"
    else
        echo -e "${RED}✗ 未检测到 NVIDIA GPU，将使用 CPU (非常慢)${NC}"
        DEVICE="cpu"
    fi
fi

# 检查数据集
if [ -f "$DATA_ROOT/meta/info.json" ]; then
    TOTAL_EPS=$(python3 -c "import json; print(json.load(open('$DATA_ROOT/meta/info.json'))['total_episodes'])")
    TOTAL_FRAMES=$(python3 -c "import json; print(json.load(open('$DATA_ROOT/meta/info.json'))['total_frames'])")
    echo -e "${GREEN}✓ 数据集: $TOTAL_EPS episodes, $TOTAL_FRAMES frames${NC}"
else
    echo -e "${RED}✗ 数据集不存在: $DATA_ROOT${NC}"
    exit 1
fi

echo ""

# 估算训练时间
STEPS_PER_EPOCH=$((TOTAL_FRAMES / BATCH_SIZE))
EPOCHS=$((STEPS / STEPS_PER_EPOCH))
echo -e "${YELLOW}训练估算:${NC}"
echo "  每个 epoch: ~$STEPS_PER_EPOCH 步"
echo "  总共约: ~$EPOCHS 个 epochs"
echo ""

# 构建命令
CMD="uv run lerobot-train"
CMD="$CMD --dataset.repo_id=$DATASET_NAME"
CMD="$CMD --dataset.root=$DATA_ROOT"
CMD="$CMD --policy.type=$POLICY_TYPE"
CMD="$CMD --policy.device=$DEVICE"
CMD="$CMD --output_dir=$OUTPUT_DIR"
CMD="$CMD --job_name=$JOB_NAME"
CMD="$CMD --batch_size=$BATCH_SIZE"
CMD="$CMD --steps=$STEPS"
CMD="$CMD --save_freq=$SAVE_FREQ"
CMD="$CMD --eval_freq=$EVAL_FREQ"
CMD="$CMD --log_freq=$LOG_FREQ"

# 继续训练
if [ "$RESUME" = "true" ]; then
    CMD="$CMD --resume=true"
fi

# WandB
if [ "$WANDB" = "true" ]; then
    CMD="$CMD --wandb.enable=true"
else
    CMD="$CMD --wandb.enable=false"
fi

# 添加额外参数
CMD="$CMD $@"

echo -e "${GREEN}启动训练...${NC}"
echo -e "${YELLOW}执行命令:${NC}"
echo "$CMD"
echo ""

eval $CMD

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  训练完成${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "模型保存在: $OUTPUT_DIR"
echo ""
echo "评估模型:"
echo "  uv run lerobot-eval --policy.path=$OUTPUT_DIR/checkpoints/last/pretrained_model"
echo ""
echo "部署到机器人:"
echo "  uv run lerobot-record --policy.path=$OUTPUT_DIR/checkpoints/last/pretrained_model --robot.type=gen72_follower ..."
