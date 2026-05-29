# WatchMe

一个24/7运行的智能助手，采用Agentic Workflow架构，通过模块化的Skill系统实现各种功能。

## 特性

- **持续监控**: 不间断关注用户学习状态
- **事件驱动**: 基于事件触发响应，高效且解耦
- **模块化设计**: 每个功能作为独立Skill，可插拔扩展
- **低数据量**: 只记录关键异常，避免海量数据

## 核心功能

### 1. 学习状态监控
- 基于MediaPipe的骨架检测
- 自动识别异常状态（低头玩手机、离开座位等）
- 异常时自动截图记录

### 2. 输入监控
- 键盘输入统计
- 屏幕使用时长
- 应用使用分析

### 3. 任务管理
- 智能任务分解
- 任务调度与执行
- 结果聚合

## 快速开始

```bash
# 克隆项目
git clone <repo-url>
cd WatchMe

# 创建虚拟环境
python -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 运行
python -m watchme
```

## 项目结构

```
WatchMe/
├── watchme/                    # 主程序包
│   ├── core/                  # 核心模块
│   │   ├── orchestrator.py    # Agent协调器
│   │   ├── event_bus.py       # 事件总线
│   │   ├── skill_manager.py   # Skill管理器
│   │   ├── config.py          # 配置管理
│   │   └── storage.py         # 存储引擎
│   ├── skills/                # Skill实现
│   │   ├── skeleton/          # 骨架检测 (MediaPipe)
│   │   ├── input_monitor/     # 输入监控 (pynput)
│   │   └── task_manager/      # 任务管理
│   ├── models/                # 数据模型
│   └── utils/                 # 工具函数
├── config.example.yaml        # 配置示例
├── requirements.txt           # 依赖列表
└── setup.py                   # 安装配置
```

## 文档

- [架构设计](ARCHITECTURE.md) - 详细的架构设计文档

## 技术栈

- Python 3.10+
- MediaPipe (骨架检测)
- pynput (输入监控)
- SQLite (数据存储)
- asyncio (异步框架)

## 许可证

MIT License