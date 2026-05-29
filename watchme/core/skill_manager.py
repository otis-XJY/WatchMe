"""Skill管理器模块"""

import importlib
import inspect
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

from watchme.skills.base import Skill
from watchme.core.event_bus import EventBus
from watchme.core.storage import Storage


class SkillManager:
    """Skill管理器 - 负责加载、管理和执行Skill"""

    def __init__(self, event_bus: EventBus, storage: Storage):
        self.event_bus = event_bus
        self.storage = storage
        self._skills: Dict[str, Skill] = {}
        self._skill_classes: Dict[str, type] = {}

    async def discover_skills(self, skills_path: str = "watchme/skills"):
        """发现可用的Skill"""
        skills_dir = Path(skills_path)

        for skill_dir in skills_dir.iterdir():
            if skill_dir.is_dir() and not skill_dir.name.startswith("_"):
                skill_module_path = skill_dir / "__init__.py"
                if skill_module_path.exists():
                    try:
                        # 动态导入Skill模块
                        module_name = f"watchme.skills.{skill_dir.name}"
                        module = importlib.import_module(module_name)

                        # 查找Skill类
                        for name, obj in inspect.getmembers(module, inspect.isclass):
                            if (
                                issubclass(obj, Skill)
                                and obj is not Skill
                                and not inspect.isabstract(obj)
                            ):
                                self._skill_classes[skill_dir.name] = obj
                                logger.info(f"Discovered skill: {skill_dir.name}")
                    except Exception as e:
                        logger.error(f"Failed to discover skill {skill_dir.name}: {e}")

    async def load_skill(
        self, skill_name: str, config: Dict[str, Any]
    ) -> Optional[Skill]:
        """加载Skill"""
        if skill_name in self._skills:
            logger.warning(f"Skill {skill_name} already loaded")
            return self._skills[skill_name]

        skill_class = self._skill_classes.get(skill_name)
        if not skill_class:
            logger.error(f"Skill class not found: {skill_name}")
            return None

        try:
            # 创建Skill实例
            skill = skill_class(
                name=skill_name,
                config=config,
                event_bus=self.event_bus,
                storage=self.storage,
            )

            # 初始化
            await skill.initialize()

            self._skills[skill_name] = skill
            logger.info(f"Loaded skill: {skill_name}")
            return skill

        except Exception as e:
            logger.error(f"Failed to load skill {skill_name}: {e}")
            return None

    async def unload_skill(self, skill_name: str):
        """卸载Skill"""
        skill = self._skills.get(skill_name)
        if not skill:
            logger.warning(f"Skill {skill_name} not found")
            return

        try:
            await skill.stop()
            del self._skills[skill_name]
            logger.info(f"Unloaded skill: {skill_name}")
        except Exception as e:
            logger.error(f"Failed to unload skill {skill_name}: {e}")

    async def start_skill(self, skill_name: str):
        """启动Skill"""
        skill = self._skills.get(skill_name)
        if not skill:
            logger.error(f"Skill {skill_name} not found")
            return

        try:
            await skill.start()
            logger.info(f"Started skill: {skill_name}")
        except Exception as e:
            logger.error(f"Failed to start skill {skill_name}: {e}")

    async def stop_skill(self, skill_name: str):
        """停止Skill"""
        skill = self._skills.get(skill_name)
        if not skill:
            return

        try:
            await skill.stop()
            logger.info(f"Stopped skill: {skill_name}")
        except Exception as e:
            logger.error(f"Failed to stop skill {skill_name}: {e}")

    async def start_all(self):
        """启动所有已加载的Skill"""
        for name in self._skills:
            await self.start_skill(name)

    async def stop_all(self):
        """停止所有Skill"""
        for name in list(self._skills.keys()):
            await self.stop_skill(name)

    def get_skill(self, skill_name: str) -> Optional[Skill]:
        """获取Skill实例"""
        return self._skills.get(skill_name)

    def get_all_skills(self) -> Dict[str, Skill]:
        """获取所有已加载的Skill"""
        return self._skills.copy()

    def get_skill_status(self) -> List[Dict[str, Any]]:
        """获取所有Skill的状态"""
        return [
            {
                "name": name,
                "status": "running" if skill.is_running else "stopped",
                "type": type(skill).__name__,
            }
            for name, skill in self._skills.items()
        ]
