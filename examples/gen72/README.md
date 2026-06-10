# GEN72 机械臂使用指南

本文档介绍如何在 LeRobot 项目中安装和使用睿尔曼（Realman）GEN72 机械臂。

## 安装依赖

GEN72 支持已集成到 LeRobot，可以通过以下方式安装：

```bash
# 安装 gen72 相关依赖（包括 Robotic-Arm SDK 和 Dynamixel SDK）
uv sync --extra gen72
```

或者单独安装 SDK：

```bash
uv add Robotic-Arm
```

安装完成后，可以通过以下方式验证：

```bash
uv run python -c "from Robotic_Arm.rm_robot_interface import RoboticArm; print('SDK 安装成功')"
```

### SDK 信息

- **PyPI 包名**: [Robotic-Arm](https://pypi.org/project/Robotic-Arm/)
- **GitHub**: [RealManRobot/RM_API2](https://github.com/RealManRobot/RM_API2)
- **Python 版本要求**: >= 3.9
- **官方文档**: [睿尔曼开发者中心](https://develop.realman-robotics.com/)

## 硬件配置

### GEN72 从臂（Follower）

GEN72 机械臂默认通过以太网连接：

- 默认 IP: `192.168.1.18`
- 默认端口: `8080`
- 确保电脑与机械臂在同一网段

```bash
ping 192.168.1.18
```

### Dynamixel 主臂（Leader）

主臂使用 Dynamixel 舵机（推荐 XL330-M288），通过 USB 串口连接：

- 默认端口: `/dev/ttyUSB0`
- 8 个电机：7 个关节 + 1 个夹爪
- 电机 ID: 1-8

## LeRobot 集成使用

### 配置示例

```python
from lerobot.robots.gen72_follower import Gen72FollowerConfig
from lerobot.teleoperators.gen72_leader import Gen72LeaderConfig

# 从臂配置
follower_config = Gen72FollowerConfig(
    id="gen72_arm",
    ip="192.168.1.18",
    port=8080,
)

# 主臂配置
leader_config = Gen72LeaderConfig(
    id="gen72_leader",
    port="/dev/ttyUSB0",
    motor_model="xl330-m288",
)
```

### 遥操作

```bash
# 使用 lerobot-teleoperate 进行遥操作
lerobot-teleoperate \
    --robot.type=gen72_follower \
    --robot.ip=192.168.1.18 \
    --teleop.type=gen72_leader \
    --teleop.port=/dev/ttyUSB0
```

### 数据录制

```bash
# 录制数据集
lerobot-record \
    --robot.type=gen72_follower \
    --robot.ip=192.168.1.18 \
    --teleop.type=gen72_leader \
    --teleop.port=/dev/ttyUSB0 \
    --repo-id=your-username/gen72-dataset \
    --num-episodes=50
```

## 脚本使用

### read_joint_data.py - 读取关节数据

读取 GEN72 机械臂的关节角度和状态信息。

#### 基本用法

```bash
# 读取一次关节角度（默认连接 192.168.1.18:8080）
uv run python examples/gen72/read_joint_data.py
```

#### 命令行参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--ip` | str | 192.168.1.18 | 机械臂 IP 地址 |
| `--port` | int | 8080 | 机械臂端口号 |
| `--loop` | flag | - | 启用循环读取模式 |
| `--interval` | float | 1.0 | 循环读取间隔（秒） |
| `--full` | flag | - | 显示完整状态信息 |

#### 使用示例

```bash
# 指定 IP 和端口
uv run python examples/gen72/read_joint_data.py --ip 192.168.1.18 --port 8080

# 循环读取，每秒一次
uv run python examples/gen72/read_joint_data.py --loop

# 高频循环读取（100ms 间隔）
uv run python examples/gen72/read_joint_data.py --loop --interval 0.1

# 显示完整状态（含末端位姿、错误码）
uv run python examples/gen72/read_joint_data.py --full

# 组合使用
uv run python examples/gen72/read_joint_data.py --loop --interval 0.5 --full
```

#### 输出示例

基本模式：
```
成功连接到机械臂，ID: 1
机械臂自由度: 7
--------------------------------------------------
关节角度 (单位: 度)
--------------------------------------------------
  关节 1:    10.5234°
  关节 2:   -45.1234°
  关节 3:    30.0000°
  关节 4:   -90.0000°
  关节 5:     0.0000°
  关节 6:    45.0000°
  关节 7:     0.0000°
--------------------------------------------------
已断开机械臂连接
```

完整状态模式 (`--full`)：
```
==================================================
机械臂当前状态
==================================================

关节角度 (度):
  关节 1:    10.5234°
  关节 2:   -45.1234°
  ...

末端位姿:
  位置 X:     0.3500 m
  位置 Y:     0.0000 m
  位置 Z:     0.4200 m

机械臂错误码: 0
系统错误码: 0
==================================================
```

## 常见问题

### 相机断开 (USB disconnect)

**症状**: 数据采集过程中两个相机同时断开，报错 `read failed (status=False)` 和 `exceeded maximum consecutive read failures`，dmesg 中出现 `USB disconnect`。

**根因**: 两个 Orbbec Gemini 335 相机连接在同一个 USB 3.1 Hub 下，问题由两个因素叠加导致：

1. **USB autosuspend**: Hub 的 autosuspend_delay=0ms，相机的 autosuspend_delay=2000ms。当 CPU 负载高（SVT-AV1 视频编码期间）导致相机读取间隔变长时，Linux USB 子系统误判设备"空闲"并触发 suspend。Orbbec Gemini 335 不支持 USB suspend/resume，返回 `EPROTO -71`，导致整个 Hub 断开重连。
2. **USB 带宽**: 默认 YUYV 格式下每路 ~18MB/s，两路共 ~37MB/s，加大了 Hub 不稳定的概率。

**解决方案（已在 record.sh 中实现）**:
1. 在采集前禁用 USB autosuspend: `echo "on" > /sys/bus/usb/devices/4-2*/power/control`
2. 使用 MJPG 压缩格式: 在相机配置中设置 `fourcc: MJPG`，带宽降至每路 ~3-4MB/s

**USB 拓扑**:
```
Bus 04 (xHCI, USB 3.2 20Gbps)
└── Port 2: Generic 4-Port USB 3.1 Hub
    ├── Port 2: Orbbec Gemini 335 #1 (5Gbps, 6个UVC接口)
    └── Port 4: Hub
        └── Port 2: Orbbec Gemini 335 #2 (5Gbps, 6个UVC接口)
```

**解决方案**: 在相机配置中设置 `fourcc: MJPG`，使用 MJPEG 压缩格式传输，带宽降至每路 ~3-4MB/s（总共 ~6-8MB/s）。同时禁用 USB autosuspend 防止设备被系统挂起。已在 `record.sh` 中修复。

**诊断命令**:
```bash
# 查看 USB 断开日志
sudo dmesg | grep -i "usb.*disconnect"

# 查看 USB suspend 错误（关键线索）
sudo dmesg | grep -i "Failed to suspend"

# 查看 USB autosuspend 设置
cat /sys/bus/usb/devices/4-2/power/autosuspend_delay_ms
cat /sys/bus/usb/devices/4-2/power/control

# 手动禁用 autosuspend
for dev in /sys/bus/usb/devices/4-2*/power/control; do
    echo "on" | sudo tee "$dev" > /dev/null
done

# 查看 USB 拓扑和设备速度
lsusb -t

# 查看相机支持的格式
v4l2-ctl -d /dev/v4l/by-path/pci-0000:80:14.0-usb-0:2.2:1.4-video-index0 --list-formats-ext
```

**注意**: 新版 LeRobot 的相机代码（`camera_opencv.py`）有严格的失败机制——连续读取失败 10 次后会主动终止采集。旧版（如 `lerobot_Gen72` 项目）没有这个机制，即使偶发丢帧也会静默继续。这不是 bug，而是更严格的错误处理策略。详细对比见下方。

#### 新旧版本相机代码行为对比

旧版 `lerobot_Gen72` 的相机不是"不断开"，而是**断开了也不报错，静默返回旧帧**：

| | 旧版 (lerobot_Gen72) | 新版 (当前 lerobot) |
|---|---|---|
| 后台读取线程 | 简单 while 循环，失败时 daemon 线程静默死亡 | 连续失败 11 次后主动 raise RuntimeError |
| `async_read()` | 只要成功读过一帧，永远返回 `self.color_image`（可能是过时的旧帧） | 等待新帧，200ms 超时报错；线程死亡也报错 |
| USB 断开时 | 程序继续运行，用重复帧凑数，用户无感知 | 立刻报错退出，拒绝录入无效数据 |
| 数据质量 | 可能有大量重复/过时帧混入数据集 | 保证每帧都是实时有效的 |

**旧版代码关键片段** (`lerobot_Gen72/lerobot/common/robot_devices/cameras/opencv.py`):
```python
def read_loop(self):
    while self.stop_event is None or not self.stop_event.is_set():
        self.color_image = self.read()  # 失败抛异常，daemon线程静默死亡

def async_read(self):
    # 只检查 color_image 是否为 None，不检查是否是新帧
    return self.color_image  # 可能是几秒前的旧帧
```

**新版代码** (`src/lerobot/cameras/opencv/camera_opencv.py`):
```python
def _read_loop(self):
    failure_count = 0
    while not self.stop_event.is_set():
        try:
            raw_frame = self._read_from_hardware()
            failure_count = 0
        except Exception as e:
            if failure_count <= 10:
                failure_count += 1
            else:
                raise RuntimeError("exceeded maximum consecutive read failures.")

def async_read(self):
    if not self.thread.is_alive():
        raise RuntimeError("read thread is not running.")
    # 等待 new_frame_event，200ms 超时
```

**结论**: 新版行为是正确的设计——宁可中断采集也不录入无效数据。解决方向应该是从硬件/系统层面阻止 USB 断开（MJPG + 禁用 autosuspend），或加入优雅的重连机制（等待设备回来后重新初始化 VideoCapture）。

#### 综合分析：问题全貌

**根本原因**: 廉价 Generic USB 3.1 Hub 硬件不稳定。两个 Orbbec Gemini 335（各有 6 个 UVC 接口）共享同一个 Hub，长时间高频数据传输下 Hub 会偶发 reset。

**问题链**:
```
廉价 Hub + CPU 高负载 → USB 中断处理延迟 (IRQ miss) → Hub 协议超时 → Hub reset → 所有设备断开
```

**触发条件（多个叠加）**:

| 因素 | 说明 | 状态 |
|------|------|------|
| USB autosuspend | 系统误判设备空闲触发 suspend → EPROTO -71 → Hub reset | 已禁用，减少触发频率 |
| USB 带宽 | YUYV 两路 ~37MB/s 加重 Hub 负担 | 已改 MJPG ~6-8MB/s |
| CPU 高负载 | SVT-AV1 编码(12线程) / 策略推理 → USB IRQ 处理延迟 | 无法消除 |
| Hub 硬件质量 | Generic 4-Port Hub，长时间运行不稳定 | 硬件固定，无法更换 |
| 两相机同一 Hub | 一个断全断 | 硬件固定，无法改变 |

**CPU 高负载来源**:
- 采集时：SVT-AV1 视频编码（两路同时，各 6 线程，共 12 线程）
- 推理时：MJPG 解码 + 策略推理（cuDNN 禁用后用原生 CUDA kernel）

**已实施的修复效果**:
- MJPG：从 episode 0 断开 → 延长到 ~15 组
- MJPG + 禁用 autosuspend：延长到 ~20 组
- 但无法彻底消除，因为 Hub 硬件本身不稳定

**为什么旧版"没有问题"**: 旧版也断开，但 daemon 线程静默死亡后 `async_read()` 返回旧帧缓存，Hub 自动恢复后 OpenCV VideoCapture 底层可能继续工作。用户无感知，数据中可能混入少量重复帧。

**待实现**: 相机自动重连机制——检测到断开后等待 USB 设备重新枚举（约 2-3 秒），重新打开 VideoCapture 恢复工作。推理时重连期间用最后一帧继续推理；采集时暂停录制，恢复后继续。

### 连接失败

1. 检查网络连接和 IP 配置
2. 确认机械臂已上电且控制器启动完成
3. 检查防火墙设置

### 读取超时

- SDK 默认超时 500ms，可能需要检查网络延迟
- 确保没有其他程序占用机械臂连接

## 标定流程

首次使用前需要进行标定，将主臂零位与 GEN72 从臂零位对齐。

### 为什么需要标定

- GEN72 从臂使用绝对编码器，**不需要标定**
- Dynamixel 主臂需要标定，记录**零点偏移**
- 主臂是无限位的，**不需要记录运动范围**

### 运行标定

```bash
./examples/gen72/calibrate.sh
```

或自定义配置：

```bash
GEN72_IP=192.168.1.20 LEADER_PORT=/dev/ttyUSB1 ./examples/gen72/calibrate.sh
```

### 标定步骤

1. **GEN72 移动到零位**：脚本会自动将 GEN72 所有关节移动到 0 度
2. **对齐主臂**：手动将主臂移动到与 GEN72 相同的姿态（零位）
3. **记录零点**：按回车，记录主臂当前电机值作为零点偏移
4. **保存**：标定数据保存到 `~/.cache/huggingface/lerobot/calibration/teleoperators/gen72_leader/`

### 标定环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `GEN72_IP` | 192.168.1.18 | GEN72 IP 地址 |
| `GEN72_PORT` | 8080 | GEN72 端口 |
| `LEADER_PORT` | /dev/ttyUSB0 | 主臂串口 |
| `LEADER_ID` | gen72_leader | 标定文件 ID |

### 重新标定

如果需要重新标定，运行标定脚本后选择 'c' 进行新标定，或删除标定文件：

```bash
rm ~/.cache/huggingface/lerobot/calibration/teleoperators/gen72_leader/gen72_leader.json
```

### 波特率配置

Dynamixel 主臂默认使用 **2000000 (2M)** 波特率。如果你的舵机使用其他波特率，可以在配置中修改：

```python
leader_config = Gen72LeaderConfig(
    id="gen72_leader",
    port="/dev/ttyUSB0",
    baudrate=1000000,  # 修改波特率
)
```

常见波特率：
- 57600
- 115200
- 1000000 (1M)
- 2000000 (2M) - 默认值

## 相关链接

- [睿尔曼官网](https://www.realman-robotics.com/)
- [开发者文档](https://develop.realman-robotics.com/)
- [GitHub - RM_API2](https://github.com/RealManRobot/RM_API2)

## 数据采集

### 使用 record.sh 脚本

```bash
cd /home/dora/Desktop/lerobot/examples/gen72

# 使用默认配置采集
bash record.sh

# 自定义配置
DATASET_NAME=pick_place NUM_EPISODES=10 bash record.sh
```

### 配置参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| GEN72_IP | 192.168.1.18 | Gen72 IP 地址 |
| GEN72_PORT | 8080 | Gen72 端口 |
| LEADER_PORT | /dev/ttyUSB0 | 主臂串口 |
| FPS | 30 | 采集帧率 |
| DATASET_NAME | gen72_dataset | 数据集名称 |
| DATA_ROOT | /home/dora/Desktop/lerobot/data | 数据存放目录 |
| NUM_EPISODES | 1 | 采集轮数 |
| EPISODE_TIME | 60 | 每轮录制时长(秒) |
| RESET_TIME | 15 | 环境复位时长(秒) |
| CAMERA1_INDEX | /dev/video10 | 相机1设备号 |
| CAMERA2_INDEX | /dev/video18 | 相机2设备号 |
| CAMERA_WIDTH | 640 | 相机宽度 |
| CAMERA_HEIGHT | 480 | 相机高度 |

### 使用示例

```bash
# 采集 10 轮，每轮 30 秒
NUM_EPISODES=10 EPISODE_TIME=30 bash record.sh

# 使用 15fps 采集
FPS=15 bash record.sh

# 指定数据存放目录
DATA_ROOT=/path/to/data DATASET_NAME=my_task bash record.sh
```

### 数据格式

采集的数据符合 LeRobot v3.0 格式：

```
data/
├── data/chunk-000/file-000.parquet    # 关节数据
├── videos/
│   ├── observation.images.cam_high/   # 高位相机视频 (AV1)
│   └── observation.images.cam_low/    # 低位相机视频 (AV1)
└── meta/
    ├── info.json                      # 数据集信息
    ├── stats.json                     # 统计信息
    └── episodes/                      # Episode 元数据
```

### 数据特征

| 特征 | 维度 | 类型 | 说明 |
|------|------|------|------|
| action | [8] | float32 | 7关节 + 夹爪目标位置 |
| observation.state | [8] | float32 | 7关节 + 夹爪当前位置 |
| observation.images.cam_high | [480, 640, 3] | video | 高位相机 |
| observation.images.cam_low | [480, 640, 3] | video | 低位相机 |

## 角度转换公式

主臂 Dynamixel 位置到 Gen72 关节角度的转换：

```python
# 关节角度 (度)
angle = (raw_position / 1024) * 90

# 关节 2 和关节 6 需要取反（如果配置了 inverted_joints）
# 默认 inverted_joints = []

# 夹爪 (0-100)
gripper = max(0, min(100, (1 + raw_position / 700) * 100))
```

## 训练

### 使用 train.sh 脚本

使用采集的数据训练 ACT (Action Chunking with Transformers) 策略。

```bash
cd /home/dora/Desktop/lerobot/examples/gen72

# 默认训练 (50000 步, batch_size=8, CUDA)
bash train.sh

# 显存不够时降低 batch size
BATCH_SIZE=4 bash train.sh

# 增加训练步数
STEPS=100000 bash train.sh

# 中断后继续训练
RESUME=true bash train.sh

# 启用 WandB 日志
WANDB=true bash train.sh
```

### 训练参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| DATASET_NAME | gen72_dataset | 数据集名称 |
| DATA_ROOT | /home/dora/Desktop/lerobot/data | 数据目录 |
| POLICY_TYPE | act | 策略类型 |
| DEVICE | cuda | 训练设备 (cuda/cpu) |
| BATCH_SIZE | 8 | 批大小 (显存不够可降为 4) |
| STEPS | 50000 | 训练总步数 |
| SAVE_FREQ | 5000 | 保存 checkpoint 间隔 |
| EVAL_FREQ | 5000 | 评估间隔 |
| OUTPUT_DIR | outputs/train/act_gen72 | 模型输出目录 |
| RESUME | false | 是否从上次中断处继续 |
| WANDB | false | 是否启用 WandB 日志 |

### 训练时间参考

- 60 episodes, batch_size=8: 每个 epoch 约 11,000 步
- 50000 步约 4-5 个 epoch
- GPU 显存占用约 1GB (ResNet18 backbone)
- 单卡 RTX 3090 约 1-2 小时完成 50000 步

## 推理

### 使用 infer.sh 脚本

使用训练好的模型控制机械臂执行任务。

```bash
cd /home/dora/Desktop/lerobot/examples/gen72

# 基本推理（跑 60 秒，不录制）
bash infer.sh

# 指定模型路径
MODEL_PATH=outputs/train/act_gen72/checkpoints/050000/pretrained_model bash infer.sh

# 跑更久
DURATION=120 bash infer.sh

# 录制推理过程（评估成功率）
STRATEGY=episodic NUM_EPISODES=10 bash infer.sh

# 可视化推理过程
DISPLAY=true bash infer.sh

# DAgger 人机协作（主臂可随时介入纠正）
STRATEGY=dagger bash infer.sh
```

### 推理参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| MODEL_PATH | outputs/train/act_gen72/checkpoints/last/pretrained_model | 模型路径 |
| STRATEGY | base | 推理策略 (base/episodic/dagger) |
| DURATION | 60 | 推理时长(秒)，0=无限 |
| FPS | 30 | 控制帧率 |
| DEVICE | cuda | 推理设备 |
| DISPLAY | false | 是否可视化 |
| NUM_EPISODES | 10 | episodic 模式录制轮数 |

### 推理策略说明

| 策略 | 用途 | 说明 |
|------|------|------|
| base | 快速测试 | 纯推理，不录制，按 Escape 停止 |
| episodic | 评估成功率 | 按 episode 录制推理过程 |
| dagger | 人机协作 | 主臂可随时接管纠正，纠正数据可用于微调 |

## 性能优化

为达到 30 fps 的采集帧率，做了以下优化：

### 1. 主臂批量读取

使用 `sync_read` 一次读取所有电机位置，而非逐个读取：

```python
# 优化前：8次串口通信
for motor in motors:
    pos = bus.read("Present_Position", motor)

# 优化后：1次串口通信
positions = bus.sync_read("Present_Position")
```

### 2. 从臂状态缓存

使用发送的目标位置作为观测状态，避免每帧都调用 `rm_get_joint_degree()`：

```python
# get_observation() 只在首次调用时读取 API
if self._last_action_sent is None:
    result = self._robot.rm_get_joint_degree()
# 之后使用缓存的 _joint_positions
```

### 3. 高跟随模式

使用 `rm_movej_canfd` 的高跟随模式提高响应速度：

```python
# 高跟随模式参数
self._robot.rm_movej_canfd(joint_targets, True, 0, 2, 100)
#                          follow=True, expand=0, block_time=2, loop=100
```

### 4. 异步相机读取

使用 `async_read()` 非阻塞读取相机帧：

```python
obs_dict[cam_key] = cam.async_read()  # 不阻塞
```

### 性能对比

| 优化项 | 优化前 | 优化后 |
|--------|--------|--------|
| 实际帧率 | 7.8 Hz | 15-30 Hz |
| 主臂读取 | 8次串口通信 | 1次通信 |
| 从臂状态 | 每帧调用API | 缓存 |
| 跟随模式 | 低跟随 | 高跟随 |

## 断点续采

支持中断后继续采集，新数据会自动接到原数据后面。

### 使用方法

```bash
# 第一次采集 20 组
NUM_EPISODES=20 bash record.sh

# 中断后，继续采集 10 组（会从 episode 21 开始编号）
RESUME=true NUM_EPISODES=10 bash record.sh
```

### 查看已采集数量

```bash
cat /home/dora/Desktop/lerobot/data/meta/info.json | python3 -m json.tool | grep total_episodes
```

## 选择部分数据训练

采集的数据可以在训练时选择使用哪些 episode。

### 使用方法

```bash
# 采集了 100 组，只用前 80 组训练
uv run lerobot-train \
    --dataset.repo_id=gen72_dataset \
    --dataset.root=/home/dora/Desktop/lerobot/data \
    --dataset.episodes="[0:80]"

# 用第 10-90 组
--dataset.episodes="[10:90]"

# 跳过质量差的，用指定的几组
--dataset.episodes="[0,1,5,10,20,30,40,50]"

# 排除某些组（比如排除第 5、10、15 组）
# 需要手动列出要用的组
```

### episode 选择语法

| 语法 | 说明 | 示例 |
|------|------|------|
| `[start:end]` | 范围选择（不含 end） | `[0:80]` 选择 0-79 |
| `[a,b,c]` | 指定选择 | `[0,5,10]` 选择第 0、5、10 组 |
| `[start:]` | 从某组开始到结束 | `[50:]` 选择 50 到最后 |
| `[:end]` | 从开始到某组 | `[:30]` 选择 0-29 |
