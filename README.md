# WatchMe

一个24/7运行的智能助手，采用 Agentic Workflow 架构，通过模块化 Skill 系统组合开源能力实现持续监控与任务执行。

## 特性

- **持续监控**: 不间断关注用户学习状态
- **事件驱动**: 基于事件触发响应，高效且解耦
- **模块化设计**: 每个功能作为独立Skill，可插拔扩展
- **开源优先**: 优先复用成熟项目（MediaPipe、ActivityWatch、LangGraph）
- **低数据量**: 只记录关键异常，避免海量数据

## 核心功能

### 1. 学习状态监控
- 基于MediaPipe的骨架检测
- 自动识别异常状态（低头玩手机、离开座位等）
- 异常时自动截图记录

### 2. 输入监控
- ActivityWatch（推荐）窗口/应用使用统计
- pynput 输入监控（可作为兜底方案）
- 屏幕使用时长与应用会话分析

### 3. 任务管理
- 自研 WorkflowEngineLite（默认）
- LangGraph bridge（可选，复杂任务按需开启）
- 任务调度与执行
- 结果聚合

## 快速部署（Conda优先）

### Linux / macOS

```bash
git clone <repo-url>
cd WatchMe
bash scripts/bootstrap.sh
conda activate watchme
python scripts/healthcheck.py
python -m watchme
```

### Windows (PowerShell)

```powershell
git clone <repo-url>
cd WatchMe
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap.ps1
conda activate watchme
python scripts/healthcheck.py
python -m watchme
```

### 一键运行（Linux / macOS）

```bash
bash scripts/run_watchme.sh
```

> `bootstrap` 会自动完成：conda 环境创建/更新、依赖安装、`config.yaml` 初始化。

## 配置与工作流开关

- 默认配置文件：`config.yaml`（不存在时会从 `config.example.yaml` 初始化）
- LangGraph bridge 开关：`watchme.workflow.framework.enabled`
  - `false`：使用内置 `WorkflowEngineLite`（默认，推荐常驻）
  - `true`：启用 `LangGraphWorkflowBridge`（需 `langgraph` 可用）

## 测试与自检

```bash
# 语法快速检查
python3 -m compileall watchme scripts tests

# 单元测试
python -m pytest -q

# 部署后健康检查（配置 + SQLite + skill发现）
python scripts/healthcheck.py
```

健康检查会验证：
- 配置文件可加载
- SQLite 表结构可初始化
- 关键 skill 可发现（`skeleton`、`input_monitor`、`activitywatch`、`task_manager`）

## ActivityWatch 前置条件

- 安装并启动 ActivityWatch（建议安装官方桌面版，含 `aw-server` + watcher）
- 确认本机可访问 `http://127.0.0.1:5600`
- `config.yaml` 中保持 `watchme.skills.activitywatch.enabled: true`
- 如果主机名特殊，可在 `watchme.skills.activitywatch.config.hostname` 显式配置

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
│   │   ├── activitywatch/     # 使用监控 (ActivityWatch)
│   │   ├── input_monitor/     # 输入监控 (pynput)
│   │   └── task_manager/      # 任务管理
│   ├── models/                # 数据模型
│   └── utils/                 # 工具函数
├── scripts/                  # 部署/启动/健康检查脚本
├── tests/                    # 最小可运行测试
├── config.example.yaml       # 配置示例
├── requirements.txt           # 依赖列表
└── setup.py                   # 安装配置
```

## 文档

- [架构设计](ARCHITECTURE.md) - 详细的架构设计文档

## 跨平台注意事项（部署前必读）

- `macOS`: 需要授予摄像头权限；`input_monitor` 需要“辅助功能”权限。
- `Windows`: 前台窗口追踪依赖 `pywin32`；部分环境需管理员权限。
- `Linux`: 原生窗口追踪受桌面环境影响较大，建议优先启用 ActivityWatch watcher。
- 所有平台建议优先确保 `activitywatch` 可用；`input_monitor` 作为兜底能力。
- 7/24 运行建议使用守护工具（systemd / launchd / NSSM）托管进程并设置重启策略。

## 环境与包管理策略（参考优秀开源Agent）

- **核心守护进程（必须）**：使用 Python 运行（当前主仓库），优先 `conda` 管理环境，降低跨平台依赖冲突。
- **开源能力集成（优先）**：MediaPipe、ActivityWatch、LangGraph 均通过适配层接入，不重写其核心能力。
- **前端/控制台（可选）**：如果后续需要 Dashboard，可单独建 `web/` 子项目使用 npm（React/Next.js）。
- **边界约束**：不要把核心采集与监控链路迁移到 npm；Node 仅承担 UI 与可视化层。

## 技术栈

- Python 3.10+
- MediaPipe (骨架检测)
- pynput (输入监控)
- SQLite (数据存储)
- asyncio (异步框架)
- ActivityWatch API (使用行为采集)
- LangGraph (可选任务编排桥接)

## 许可证

MIT License