"""Skill基类模块"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict, Optional

from loguru import logger

from watchme.core.event_bus import EventBus, Event
from watchme.core.storage import Storage


class Skill(ABC):
    """Skill基类 - 所有Skill必须继承此类"""

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        event_bus: EventBus,
        storage: Storage,
    ):
        self.name = name
        self.config = config
        self.event_bus = event_bus
        self.storage = storage
        self.is_running = False
        self._started_at: Optional[datetime] = None

    @abstractmethod
    async def initialize(self):
        """初始化Skill（加载资源、初始化模型等）"""
        pass

    @abstractmethod
    async def start(self):
        """启动Skill"""
        self.is_running = True
        self._started_at = datetime.now()
        logger.info(f"Skill {self.name} started")

    @abstractmethod
    async def stop(self):
        """停止Skill"""
        self.is_running = False
        logger.info(f"Skill {self.name} stopped")

    @abstractmethod
    async def execute(self, task: Any):
        """执行任务"""
        pass

    async def on_event(self, event: Event):
        """处理事件（可选实现）"""
        pass

    async def emit_event(self, event_type: str, data: Dict[str, Any]):
        """发布事件"""
        event = Event(type=event_type, data=data, source=self.name)
        await self.event_bus.publish(event)

    def get_status(self) -> Dict[str, Any]:
        """获取Skill状态"""
        return {
            "name": self.name,
            "type": type(self).__name__,
            "is_running": self.is_running,
            "started_at": self._started_at.isoformat() if self._started_at else None,
            "config": self.config,
        }
