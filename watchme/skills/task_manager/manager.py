"""任务管理Skill - 管理和调度用户任务"""

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Coroutine, Dict, List, Optional

from loguru import logger

from watchme.skills.base import Skill
from watchme.core.event_bus import EventBus, Event
from watchme.core.storage import Storage


class TaskStatus(str, Enum):
    """任务状态"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(int, Enum):
    """任务优先级"""

    LOW = 0
    NORMAL = 1
    HIGH = 2
    URGENT = 3


@dataclass
class Task:
    """任务数据类"""

    id: str = ""
    title: str = ""
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[str] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())


# 任务处理器类型
TaskHandler = Callable[[Task], Coroutine[Any, Any, str]]


class TaskManagerSkill(Skill):
    """任务管理Skill - 管理和调度用户任务"""

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        event_bus: EventBus,
        storage: Storage,
    ):
        super().__init__(name, config, event_bus, storage)

        # 配置
        self.max_concurrent_tasks = config.get("max_concurrent_tasks", 5)
        self.task_timeout = config.get("task_timeout", 3600)
        self.retry_count = config.get("retry_count", 3)

        # 任务存储
        self._tasks: Dict[str, Task] = {}
        self._task_handlers: Dict[str, TaskHandler] = {}

        # 并发控制
        self._semaphore = asyncio.Semaphore(self.max_concurrent_tasks)
        self._running_tasks: Dict[str, asyncio.Task] = {}

        # 事件订阅
        self._cleanup_task: Optional[asyncio.Task] = None

    async def initialize(self):
        """初始化任务管理器"""
        logger.info("Initializing Task Manager Skill...")

        # 从存储加载未完成任务
        # TODO: 实现从数据库加载任务

    async def start(self):
        """启动任务管理器"""
        await super().start()

        # 订阅任务事件
        self.event_bus.subscribe("task_created", self._on_task_created)

        # 启动清理任务
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())

        logger.info("Task Manager started")

    async def stop(self):
        """停止任务管理器"""
        # 取消所有运行中的任务
        for task_id, task in self._running_tasks.items():
            task.cancel()
            logger.info(f"Cancelled task: {task_id}")

        # 停止清理任务
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass

        await super().stop()

    async def execute(self, task: Any):
        """执行任务"""
        if isinstance(task, Task):
            await self.submit_task(task)

    def register_handler(self, task_type: str, handler: TaskHandler):
        """注册任务处理器"""
        self._task_handlers[task_type] = handler
        logger.info(f"Registered handler for task type: {task_type}")

    async def submit_task(self, task: Task) -> str:
        """
        提交任务

        Args:
            task: 任务对象

        Returns:
            任务ID
        """
        # 保存任务
        self._tasks[task.id] = task

        # 保存到存储
        await self.storage.save_task(
            {
                "title": task.title,
                "description": task.description,
                "status": task.status.value,
                "priority": task.priority.value,
                "metadata": str(task.metadata),
            }
        )

        # 发布任务创建事件
        await self.emit_event(
            "task_created",
            {
                "id": task.id,
                "title": task.title,
                "status": task.status.value,
            },
        )

        # 启动任务执行
        asyncio.create_task(self._execute_task(task))

        logger.info(f"Task submitted: {task.id} - {task.title}")
        return task.id

    async def _execute_task(self, task: Task):
        """执行任务"""
        async with self._semaphore:
            task.status = TaskStatus.RUNNING
            task.started_at = datetime.now()

            # 发布任务开始事件
            await self.emit_event(
                "task_started",
                {"id": task.id, "title": task.title},
            )

            try:
                # 获取任务处理器
                handler = self._task_handlers.get(task.metadata.get("type"))

                if handler:
                    # 执行处理器
                    result = await asyncio.wait_for(
                        handler(task),
                        timeout=self.task_timeout,
                    )
                    task.result = result
                else:
                    # 默认处理：简单等待
                    await asyncio.sleep(1)
                    task.result = "Task completed (no handler)"

                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.now()

                # 发布任务完成事件
                await self.emit_event(
                    "task_completed",
                    {
                        "id": task.id,
                        "title": task.title,
                        "result": task.result,
                    },
                )

                logger.info(f"Task completed: {task.id}")

            except asyncio.TimeoutError:
                task.status = TaskStatus.FAILED
                task.error = "Task timeout"
                logger.error(f"Task timeout: {task.id}")

            except asyncio.CancelledError:
                task.status = TaskStatus.CANCELLED
                logger.info(f"Task cancelled: {task.id}")

            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                logger.error(f"Task failed: {task.id} - {e}")

            finally:
                # 从运行任务中移除
                self._running_tasks.pop(task.id, None)

    async def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task = self._tasks.get(task_id)
        if not task:
            return False

        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            return False

        # 取消运行中的任务
        running_task = self._running_tasks.get(task_id)
        if running_task:
            running_task.cancel()

        task.status = TaskStatus.CANCELLED

        # 发布任务取消事件
        await self.emit_event("task_failed", {"id": task_id, "reason": "cancelled"})

        return True

    async def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        return self._tasks.get(task_id)

    async def get_tasks(
        self,
        status: Optional[TaskStatus] = None,
        limit: int = 100,
    ) -> List[Task]:
        """获取任务列表"""
        tasks = list(self._tasks.values())

        if status:
            tasks = [t for t in tasks if t.status == status]

        # 按创建时间排序
        tasks.sort(key=lambda t: t.created_at, reverse=True)

        return tasks[:limit]

    async def _on_task_created(self, event: Event):
        """处理任务创建事件"""
        # 可以在这里添加任务创建后的逻辑
        pass

    async def _cleanup_loop(self):
        """定期清理已完成的任务"""
        while self.is_running:
            try:
                await asyncio.sleep(3600)  # 每小时清理一次

                # 清理超过24小时的已完成任务
                cutoff = datetime.now().timestamp() - 86400
                tasks_to_remove = [
                    task_id
                    for task_id, task in self._tasks.items()
                    if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED]
                    and task.completed_at
                    and task.completed_at.timestamp() < cutoff
                ]

                for task_id in tasks_to_remove:
                    del self._tasks[task_id]

                if tasks_to_remove:
                    logger.info(f"Cleaned up {len(tasks_to_remove)} old tasks")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cleanup error: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """获取任务统计"""
        status_counts = {}
        for status in TaskStatus:
            status_counts[status.value] = sum(
                1 for t in self._tasks.values() if t.status == status
            )

        return {
            "total": len(self._tasks),
            "by_status": status_counts,
            "running_count": len(self._running_tasks),
        }
