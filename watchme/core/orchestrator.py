"""Agent协调器模块"""

import asyncio
from typing import Dict, Any, Optional

from loguru import logger

from watchme.core.config import Config
from watchme.core.event_bus import EventBus, Event
from watchme.core.skill_manager import SkillManager
from watchme.core.storage import Storage
from watchme.core.workflow_engine import WorkflowEngineLite, LangGraphWorkflowBridge


class AgentOrchestrator:
    """Agent协调器 - 主程序入口，负责协调所有组件"""

    def __init__(self, config: Config):
        self.config = config
        self.event_bus = EventBus()
        self.storage = Storage(config.data_path)
        self.skill_manager = SkillManager(self.event_bus, self.storage)
        workflow_config = self.config.get("watchme.workflow", {})
        self.workflow_engine = WorkflowEngineLite(
            retry_count=workflow_config.get("retry_count", 1)
        )
        self.workflow_engine.register_handler("default", self._default_task_workflow)
        framework_config = workflow_config.get("framework", {})
        self.workflow_bridge = LangGraphWorkflowBridge(
            enabled=framework_config.get("enabled", False)
        )
        self._running = False
        self._cleanup_task: Optional[asyncio.Task] = None

    async def start(self):
        """启动协调器"""
        logger.info("Starting Agent Orchestrator...")

        # 初始化存储
        await self.storage.initialize()

        # 发现并加载Skills
        await self.skill_manager.discover_skills()

        # 根据配置加载启用的Skills
        skills_config = self.config.get("watchme.skills", {})
        for skill_name, skill_config in skills_config.items():
            if isinstance(skill_config, dict) and skill_config.get("enabled", False):
                await self.skill_manager.load_skill(
                    skill_name, skill_config.get("config", {})
                )

        # 注册事件处理器
        self._register_event_handlers()

        # 启动所有Skills
        await self.skill_manager.start_all()

        # 启动定期清理任务
        self._running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

        logger.info("Agent Orchestrator started")

    async def stop(self):
        """停止协调器"""
        logger.info("Stopping Agent Orchestrator...")

        self._running = False

        # 停止清理任务
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        # 停止所有Skills
        await self.skill_manager.stop_all()

        # 关闭存储
        await self.storage.close()

        logger.info("Agent Orchestrator stopped")

    def _register_event_handlers(self):
        """注册事件处理器"""
        # 异常事件处理
        self.event_bus.subscribe("anomaly_detected", self._handle_anomaly)

        # 任务事件处理
        self.event_bus.subscribe("task_created", self._handle_task_created)
        self.event_bus.subscribe("task_completed", self._handle_task_completed)
        self.event_bus.subscribe("window_changed", self._handle_window_changed)

    async def _handle_anomaly(self, event: Event):
        """处理异常事件"""
        anomaly_data = event.data
        logger.warning(f"Anomaly detected: {anomaly_data.get('status')}")

        # 保存到存储
        await self.storage.save_anomaly(anomaly_data)

        # 发送通知（如果启用）
        notifications_config = self.config.get("watchme.notifications", {})
        if notifications_config.get("enabled", False):
            await self._send_notification(
                "anomaly",
                f"检测到异常: {anomaly_data.get('status')}",
                anomaly_data,
            )

    async def _handle_task_created(self, event: Event):
        """处理任务创建事件"""
        task_data = event.data
        logger.info(f"Task created: {task_data.get('title')}")

        # 保存任务
        await self.storage.save_task(task_data)

    async def _handle_task_completed(self, event: Event):
        """处理任务完成事件"""
        task_data = event.data
        logger.info(f"Task completed: {task_data.get('title')}")

        # 更新任务状态
        task_id = task_data.get("id")
        if task_id:
            await self.storage.update_task(
                task_id,
                {"status": "completed", "result": task_data.get("result")},
            )

    async def _handle_window_changed(self, event: Event):
        """处理窗口切换事件并入库"""
        usage_data = {
            "app_name": event.data.get("app_name"),
            "window_title": event.data.get("window_title"),
            "duration": event.data.get("duration"),
            "timestamp": event.data.get("timestamp") or event.timestamp.isoformat(),
        }
        await self.storage.save_window_usage(usage_data)

    async def _send_notification(
        self, channel: str, title: str, data: Dict[str, Any]
    ):
        """发送通知"""
        # TODO: 实现具体通知逻辑（桌面通知、声音等）
        logger.info(f"Notification [{channel}]: {title}")

    async def _cleanup_loop(self):
        """定期清理旧数据"""
        retention_days = self.config.get("watchme.storage.retention_days", 30)

        while self._running:
            try:
                # 每天清理一次
                await asyncio.sleep(86400)
                await self.storage.cleanup_old_data(retention_days)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cleanup error: {e}")
                await asyncio.sleep(60)

    async def process_user_task(self, task_description: str) -> Dict[str, Any]:
        """处理用户任务"""
        logger.info(f"Processing user task: {task_description}")

        # 创建任务事件
        task_data = {
            "title": task_description,
            "status": "pending",
            "description": task_description,
        }

        await self.event_bus.publish(
            Event(type="task_created", data=task_data, source="user")
        )

        workflow_result = await self.workflow_bridge.execute(
            task_description,
            context={"source": "user"},
        )
        if workflow_result is None:
            lite_result = await self.workflow_engine.execute(
                task_description,
                context={"source": "user"},
            )
            workflow_result = lite_result.to_dict()

        task_data["workflow"] = workflow_result
        return {"status": "created", "task": task_data, "workflow": workflow_result}

    async def _default_task_workflow(
        self, task_description: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """默认工作流：先记录，再交给TaskManager处理"""
        await self.event_bus.publish(
            Event(
                type="workflow_task_received",
                data={"description": task_description, "context": context},
                source="orchestrator",
            )
        )
        return {
            "status": "created",
            "summary": "Task routed to TaskManager",
            "steps": [
                {"name": "receive_task", "status": "done"},
                {"name": "route_task_manager", "status": "done"},
            ],
            "metadata": {"engine": "lite"},
        }

    def get_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            "running": self._running,
            "skills": self.skill_manager.get_skill_status(),
            "event_subscriptions": self.event_bus.get_subscription_count(),
            "workflow": {
                "bridge_enabled": self.workflow_bridge.enabled,
                "bridge_available": self.workflow_bridge.available,
                "engine": "workflow_engine_lite",
            },
        }
