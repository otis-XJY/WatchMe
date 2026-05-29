# WatchMe - 智能助手架构设计

## 1. 项目概述

WatchMe是一个24/7运行的智能助手，采用Agentic Workflow架构，通过模块化的Skill系统实现各种功能。

### 核心特点
- **持续监控**: 不间断关注用户状态
- **事件驱动**: 基于事件触发响应，而非轮询
- **模块化**: 每个功能作为独立Skill，可插拔
- **低数据量**: 只记录关键异常，避免海量数据

---

## 2. 架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                      WatchMe Core                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │   Agent     │  │   Event     │  │   Skill     │        │
│  │ Orchestrator│  │    Bus      │  │  Manager    │        │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘        │
│         │                │                │                │
│  ┌──────┴────────────────┴────────────────┴──────┐        │
│  │              Core Services                     │        │
│  │  - Task Scheduler  - State Manager            │        │
│  │  - Config Manager  - Logger                   │        │
│  │  - Storage Engine  - Notification Service     │        │
│  └───────────────────────────────────────────────┘        │
└─────────────────────────────────────────────────────────────┘
                             │
          ┌──────────────────┼──────────────────┐
          │                  │                  │
   ┌──────┴──────┐   ┌──────┴──────┐   ┌──────┴──────┐
   │   Skills    │   │   Skills    │   │   Skills    │
   │  ┌───────┐  │   │  ┌───────┐  │   │  ┌───────┐  │
   │ │Skeleton│  │   │ │Input  │  │   │ │Task   │  │
   │ │Detect  │  │   │ │Monitor│  │   │ │Manager│  │
   │ └───────┘  │   │ └───────┘  │   │ └───────┘  │
   │  ┌───────┐  │   │  ┌───────┐  │   │  ┌───────┐  │
   │ │Screen │  │   │ │Notif  │  │   │ │Custom │  │
   │ │Time   │  │   │ │Service│  │   │ │Skills │  │
   │ └───────┘  │   │ └───────┘  │   │ └───────┘  │
   └─────────────┘   └─────────────┘   └─────────────┘
```

---

## 3. 核心组件设计

### 3.1 Agent Orchestrator (智能体协调器)

主程序入口，负责：
- 启动和管理所有Skill
- 协调Skill之间的通信
- 处理用户任务请求
- 管理任务队列

```python
# 概念示例
class AgentOrchestrator:
    def __init__(self):
        self.skill_manager = SkillManager()
        self.event_bus = EventBus()
        self.task_queue = TaskQueue()

    async def start(self):
        """启动所有技能"""
        await self.skill_manager.load_all_skills()
        await self.event_bus.start()

    async def process_task(self, task: Task):
        """处理用户任务"""
        # 分解任务
        subtasks = self.decompose_task(task)
        # 分配给合适的Skill
        for subtask in subtasks:
            skill = self.skill_manager.get_skill(subtask.required_skill)
            await skill.execute(subtask)
```

### 3.2 Event Bus (事件总线)

事件驱动架构的核心，实现Skill间的解耦通信。

```python
class EventBus:
    def __init__(self):
        self.subscribers: Dict[str, List[Callable]] = {}

    def subscribe(self, event_type: str, handler: Callable):
        """订阅事件"""
        pass

    def publish(self, event: Event):
        """发布事件"""
        pass
```

**事件类型示例：**
- `anomaly_detected`: 检测到异常状态
- `task_completed`: 任务完成
- `user_active`: 用户活跃
- `screen_locked`: 屏幕锁定

### 3.3 Skill Manager (技能管理器)

管理所有Skill的生命周期。

```python
class SkillManager:
    def __init__(self):
        self.skills: Dict[str, Skill] = {}

    async def load_skill(self, skill_path: str):
        """动态加载Skill"""
        pass

    async def unload_skill(self, skill_name: str):
        """卸载Skill"""
        pass

    def get_skill(self, skill_name: str) -> Skill:
        """获取Skill实例"""
        pass
```

---

## 4. Skill设计规范

### 4.1 Skill基类

所有Skill必须继承此基类：

```python
from abc import ABC, abstractmethod
from typing import Any, Dict

class Skill(ABC):
    """Skill基类"""

    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.is_running = False

    @abstractmethod
    async def initialize(self):
        """初始化Skill"""
        pass

    @abstractmethod
    async def start(self):
        """启动Skill"""
        self.is_running = True

    @abstractmethod
    async def stop(self):
        """停止Skill"""
        self.is_running = False

    @abstractmethod
    async def execute(self, task: Any):
        """执行任务"""
        pass

    async def on_event(self, event: Event):
        """处理事件（可选）"""
        pass
```

### 4.2 Skill配置文件

每个Skill目录下应包含`skill.yaml`:

```yaml
name: skeleton_detector
version: 1.0.0
description: 基于骨架检测的学习状态监控
author: WatchMe

dependencies:
  - mediapipe>=0.10.0
  - opencv-python>=4.8.0
  - numpy>=1.24.0

config:
  camera_index: 0
  detection_confidence: 0.7
  anomaly_threshold_seconds: 30

events:
  publishes:
    - anomaly_detected
    - user_status_changed
  subscribes:
    - start_monitoring
    - stop_monitoring
```

---

## 5. 核心Skill实现

### 5.1 Skeleton Detection Skill (骨架检测)

**推荐开源项目**: [MediaPipe Pose](https://github.com/google/mediapipe)

**选型理由**:
- Google维护，稳定可靠
- 轻量级，适合实时检测
- 支持CPU和GPU
- 跨平台支持

**功能设计**:

```python
class SkeletonDetectionSkill(Skill):
    """骨架检测Skill"""

    async def initialize(self):
        # 初始化MediaPipe
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=0.7,
            min_tracking_confidence=0.7
        )
        self.camera = cv2.VideoCapture(self.config['camera_index'])

    async def start(self):
        await super().start()
        # 启动检测循环
        asyncio.create_task(self._detection_loop())

    async def _detection_loop(self):
        """主检测循环"""
        while self.is_running:
            ret, frame = self.camera.read()
            if not ret:
                continue

            # 姿态检测
            results = self.pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            if results.pose_landmarks:
                # 分析姿态
                status = self._analyze_pose(results.pose_landmarks)

                # 检测异常
                if self._is_anomaly(status):
                    await self._handle_anomaly(frame, status)

            await asyncio.sleep(0.1)  # 控制帧率

    def _analyze_pose(self, landmarks) -> UserStatus:
        """分析姿态，返回用户状态"""
        # 获取关键点
        nose = landmarks.landmark[self.mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks.landmark[self.mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks.landmark[self.mp_pose.PoseLandmark.RIGHT_SHOULDER]

        # 计算头部倾斜角度
        head_tilt = self._calculate_head_tilt(nose, left_shoulder, right_shoulder)

        # 判断状态
        if head_tilt > self.config['head_tilt_threshold']:
            return UserStatus.LOOKING_DOWN
        elif not self._is_at_desk(landmarks):
            return UserStatus.AWAY_FROM_DESK
        else:
            return UserStatus.STUDYING

    async def _handle_anomaly(self, frame, status: UserStatus):
        """处理异常状态"""
        # 记录异常开始时间
        if not self.current_anomaly:
            self.current_anomaly = AnomalyRecord(
                start_time=datetime.now(),
                status=status,
                snapshot=self._save_snapshot(frame)
            )

        # 检查异常持续时间
        duration = (datetime.now() - self.current_anomaly.start_time).seconds
        if duration >= self.config['anomaly_threshold_seconds']:
            # 发布异常事件
            await self.event_bus.publish(Event(
                type='anomaly_detected',
                data={
                    'status': status,
                    'duration': duration,
                    'snapshot_path': self.current_anomaly.snapshot,
                    'start_time': self.current_anomaly.start_time,
                    'end_time': datetime.now()
                }
            ))
            # 重置
            self.current_anomaly = None
```

**异常状态定义**:
- `LOOKING_DOWN`: 低头（可能玩手机）
- `AWAY_FROM_DESK`: 离开座位
- `SLEEPING`: 趴在桌上
- `DISTRACTED`: 分心状态

**数据存储策略**:
```python
class AnomalyRecord:
    """异常记录"""
    start_time: datetime
    end_time: datetime
    status: UserStatus
    snapshot_path: str  # 异常时刻的照片路径
    duration: int  # 持续时间（秒）
```

**存储优化**:
- 只在异常持续超过阈值（如30秒）时才记录
- 照片压缩后存储
- 定期清理旧数据（如保留30天）

### 5.2 Input Monitor Skill (输入监控)

**推荐开源项目**:
- 键盘监控: [pynput](https://github.com/moses-palmer/pynput)
- 屏幕时间: [psutil](https://github.com/giampaolo/psutil) + 自定义实现

**功能设计**:

```python
class InputMonitorSkill(Skill):
    """输入监控Skill"""

    async def initialize(self):
        from pynput import keyboard, mouse
        self.keyboard_listener = None
        self.mouse_listener = None
        self.active_window_tracker = ActiveWindowTracker()

    async def start(self):
        await super().start()
        # 启动监听器
        self.keyboard_listener = keyboard.Listener(
            on_press=self._on_key_press,
            on_release=self._on_key_release
        )
        self.mouse_listener = mouse.Listener(
            on_click=self._on_click,
            on_scroll=self._on_scroll
        )

        self.keyboard_listener.start()
        self.mouse_listener.start()

        # 启动活动窗口追踪
        asyncio.create_task(self._track_active_window())

    def _on_key_press(self, key):
        """按键事件"""
        self.stats.keystrokes += 1
        self.stats.last_activity_time = datetime.now()

        # 记录特殊按键（可选）
        if key == keyboard.Key.enter:
            self.stats.enter_count += 1

    async def _track_active_window(self):
        """追踪活动窗口"""
        while self.is_running:
            window_info = self.active_window_tracker.get_active_window()

            if window_info != self.current_window:
                # 窗口切换
                if self.current_window:
                    # 记录前一个窗口的使用时长
                    duration = (datetime.now() - self.window_start_time).seconds
                    await self._record_window_usage(self.current_window, duration)

                self.current_window = window_info
                self.window_start_time = datetime.now()

            await asyncio.sleep(1)

    async def _record_window_usage(self, window_info, duration):
        """记录窗口使用"""
        await self.event_bus.publish(Event(
            type='window_usage',
            data={
                'app_name': window_info.app_name,
                'window_title': window_info.title,
                'duration': duration,
                'timestamp': datetime.now()
            }
        ))
```

**监控指标**:
- 按键次数/频率
- 鼠标活动
- 活动窗口切换
- 各应用使用时长
- 总屏幕使用时间

---

## 6. 数据存储设计

### 6.1 存储结构

```
data/
├── anomalies/           # 异常记录
│   ├── 2024-01-15/     # 按日期分目录
│   │   ├── anomalies.db
│   │   └── snapshots/
├── usage/              # 使用统计
│   └── usage.db
├── tasks/              # 任务数据
│   └── tasks.db
└── logs/               # 日志
    └── watchme.log
```

### 6.2 数据库设计

**anomalies.db**:
```sql
CREATE TABLE anomalies (
    id INTEGER PRIMARY KEY,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP,
    status VARCHAR(50) NOT NULL,
    snapshot_path VARCHAR(500),
    duration INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_anomalies_date ON anomalies(start_time);
```

**usage.db**:
```sql
CREATE TABLE window_usage (
    id INTEGER PRIMARY KEY,
    app_name VARCHAR(200),
    window_title VARCHAR(500),
    duration INTEGER,
    timestamp TIMESTAMP
);

CREATE TABLE activity_stats (
    id INTEGER PRIMARY KEY,
    date DATE NOT NULL,
    total_screen_time INTEGER,
    total_keystrokes INTEGER,
    total_mouse_clicks INTEGER,
    UNIQUE(date)
);
```

---

## 7. 配置管理

### 7.1 主配置文件

```yaml
# config.yaml
watchme:
  name: "WatchMe"
  version: "1.0.0"

  # 日志配置
  logging:
    level: INFO
    file: logs/watchme.log
    max_size: 10MB
    backup_count: 5

  # 数据存储
  storage:
    base_path: data/
    retention_days: 30

  # 通知配置
  notifications:
    enabled: true
    methods:
      - desktop  # 桌面通知
      - sound    # 声音提醒
    channels:
      anomaly:
        enabled: true
        threshold: 30  # 异常持续30秒后通知
      task:
        enabled: true

  # Skill配置
  skills:
    skeleton_detection:
      enabled: true
      config:
        camera_index: 0
        detection_confidence: 0.7
        anomaly_threshold_seconds: 30
        head_tilt_threshold: 30

    input_monitor:
      enabled: true
      config:
        track_keystrokes: true
        track_mouse: true
        track_windows: true
        idle_threshold_seconds: 300

    task_manager:
      enabled: true
      config:
        max_concurrent_tasks: 5
```

---

## 8. 技术栈选择

### 8.1 核心技术

| 组件 | 技术选择 | 理由 |
|------|---------|------|
| 主语言 | Python 3.10+ | 生态丰富，ML支持好 |
| 异步框架 | asyncio + aiohttp | 高性能异步支持 |
| 骨架检测 | MediaPipe | 轻量、稳定、跨平台 |
| 键盘监控 | pynput | 跨平台输入监控 |
| 数据库 | SQLite | 轻量级，无需额外服务 |
| 配置管理 | PyYAML | 简洁的配置格式 |
| 日志 | loguru | 更好的日志体验 |
| 任务调度 | APScheduler | 灵活的任务调度 |

### 8.2 依赖列表

```txt
# requirements.txt
mediapipe>=0.10.0
opencv-python>=4.8.0
numpy>=1.24.0
pynput>=1.7.6
psutil>=5.9.0
pyyaml>=6.0
loguru>=0.7.0
apscheduler>=3.10.0
aiosqlite>=0.19.0
aiohttp>=3.9.0
```

---

## 9. 可行性分析

### 9.1 技术可行性 ✅

**骨架检测**:
- MediaPipe Pose已经非常成熟
- 可以准确检测人体关键点
- 支持实时处理（30fps+）
- CPU即可运行，无需GPU

**输入监控**:
- pynput库稳定可靠
- 跨平台支持好
- 权限问题可以通过提权解决

**持续运行**:
- Python可以稳定长期运行
- 可以注册为系统服务
- 内存泄漏可以通过定期重启解决

### 9.2 潜在挑战与解决方案

| 挑战 | 解决方案 |
|------|---------|
| 摄像头隐私 | 提供物理遮挡提示，软件开关 |
| CPU占用 | 控制检测帧率，使用轻量模型 |
| 数据量 | 只记录异常，定期清理 |
| 权限问题 | 提供权限配置指南 |
| 误检测 | 可调阈值，机器学习优化 |

### 9.3 性能预估

**内存占用**:
- MediaPipe: ~200MB
- 主程序: ~50MB
- 其他Skill: ~50MB
- 总计: ~300MB

**CPU占用**:
- 骨架检测（10fps）: ~15-20%
- 输入监控: ~1-2%
- 其他: ~5%
- 总计: ~25%（现代CPU）

---

## 10. 开发路线图

### Phase 1: 基础框架 (1-2周)

- [ ] 项目结构搭建
- [ ] 核心框架实现
  - Agent Orchestrator
  - Event Bus
  - Skill Manager
- [ ] 配置管理系统
- [ ] 日志系统

### Phase 2: 核心Skill (2-3周)

- [ ] 骨架检测Skill
  - MediaPipe集成
  - 姿态分析
  - 异常检测
  - 快照保存
- [ ] 输入监控Skill
  - 键盘监控
  - 鼠标监控
  - 窗口追踪

### Phase 3: 数据与通知 (1-2周)

- [ ] 数据存储层
- [ ] 统计分析
- [ ] 通知系统
- [ ] 数据可视化

### Phase 4: 任务系统 (2-3周)

- [ ] 任务管理器
- [ ] 任务分解引擎
- [ ] Skill调度
- [ ] 结果聚合

### Phase 5: 优化与扩展 (持续)

- [ ] 性能优化
- [ ] 新Skill开发
- [ ] 用户界面
- [ ] 机器学习优化

---

## 11. 快速开始

### 11.1 安装

```bash
# 克隆项目
git clone <repo-url>
cd WatchMe

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 11.2 配置

```bash
# 复制默认配置
cp config.example.yaml config.yaml

# 编辑配置
vim config.yaml
```

### 11.3 运行

```bash
# 启动WatchMe
python -m watchme

# 或使用指定配置
python -m watchme --config config.yaml
```

---

## 12. 项目结构

```
WatchMe/
├── README.md
├── ARCHITECTURE.md
├── requirements.txt
├── config.yaml
├── setup.py
│
├── watchme/                    # 主程序包
│   ├── __init__.py
│   ├── __main__.py            # 入口点
│   ├── core/                  # 核心模块
│   │   ├── __init__.py
│   │   ├── orchestrator.py    # Agent协调器
│   │   ├── event_bus.py       # 事件总线
│   │   ├── skill_manager.py   # Skill管理器
│   │   ├── config.py          # 配置管理
│   │   ├── storage.py         # 存储引擎
│   │   └── scheduler.py       # 任务调度器
│   │
│   ├── skills/                # Skill实现
│   │   ├── __init__.py
│   │   ├── base.py            # Skill基类
│   │   ├── skeleton/          # 骨架检测
│   │   │   ├── __init__.py
│   │   │   ├── detector.py
│   │   │   ├── analyzer.py
│   │   │   └── skill.yaml
│   │   ├── input_monitor/     # 输入监控
│   │   │   ├── __init__.py
│   │   │   ├── keyboard.py
│   │   │   ├── mouse.py
│   │   │   ├── window.py
│   │   │   └── skill.yaml
│   │   └── task_manager/      # 任务管理
│   │       ├── __init__.py
│   │       ├── manager.py
│   │       ├── executor.py
│   │       └── skill.yaml
│   │
│   ├── models/                # 数据模型
│   │   ├── __init__.py
│   │   ├── anomaly.py
│   │   ├── task.py
│   │   └── usage.py
│   │
│   ├── utils/                 # 工具函数
│   │   ├── __init__.py
│   │   ├── image.py
│   │   └── time.py
│   │
│   └── api/                   # API接口（可选）
│       ├── __init__.py
│       └── server.py
│
├── data/                      # 数据目录
│   ├── anomalies/
│   ├── usage/
│   └── tasks/
│
├── logs/                      # 日志目录
│
└── tests/                     # 测试
    ├── __init__.py
    ├── test_core/
    └── test_skills/
```

---

## 13. 扩展性设计

### 13.1 添加新Skill

1. 在`watchme/skills/`下创建新目录
2. 实现Skill基类
3. 创建`skill.yaml`配置
4. 重启WatchMe自动加载

### 13.2 自定义事件

```python
# 在EventBus中注册新事件类型
event_bus.register_event_type('custom_event', {
    'description': '自定义事件',
    'schema': {
        'field1': str,
        'field2': int
    }
})
```

### 13.3 插件市场（未来）

可以设计插件市场，让用户分享和安装社区开发的Skill。

---

## 14. 总结

WatchMe采用事件驱动的Agentic架构，具有良好的：

- **可扩展性**: 模块化Skill设计
- **可维护性**: 清晰的代码结构
- **性能**: 异步处理，资源占用合理
- **实用性**: 解决真实需求

该架构设计是**完全可行**的，核心技术栈成熟稳定，可以按路线图逐步实现。
