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
        self._skill_aliases: Dict[str, str] = {}

    async def discover_skills(self, skills_path: str = "watchme/skills"):
        """发现可用的Skill"""
        if skills_path == "watchme/skills":
            # 默认使用包内绝对路径，避免安装后从任意工作目录启动时找不到 skills
            skills_dir = Path(__file__).resolve().parents[1] / "skills"
        else:
            skills_dir = Path(skills_path)

        if not skills_dir.exists():
            logger.warning(f"Skills directory not found: {skills_dir}")
            return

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
                                self._register_aliases(skill_dir.name)
                                logger.info(f"Discovered skill: {skill_dir.name}")
                    except Exception as e:
                        logger.error(f"Failed to discover skill {skill_dir.name}: {e}")

    async def load_skill(
        self, skill_name: str, config: Dict[str, Any]
    ) -> Optional[Skill]:
        """加载Skill"""
        canonical_name = self.resolve_skill_name(skill_name)

        if canonical_name != skill_name:
            logger.info(f"Resolved skill alias {skill_name} -> {canonical_name}")

        if canonical_name in self._skills:
            logger.warning(f"Skill {canonical_name} already loaded")
            return self._skills[canonical_name]

        skill_class = self._skill_classes.get(canonical_name)
        if not skill_class:
            logger.error(f"Skill class not found: {skill_name}")
            return None

        try:
            # 创建Skill实例
            skill = skill_class(
                name=canonical_name,
                config=config,
                event_bus=self.event_bus,
                storage=self.storage,
            )

            # 初始化
            await skill.initialize()

            self._skills[canonical_name] = skill
            logger.info(f"Loaded skill: {canonical_name}")
            return skill

        except Exception as e:
            logger.error(f"Failed to load skill {canonical_name}: {e}")
            return None

    async def unload_skill(self, skill_name: str):
        """卸载Skill"""
        canonical_name = self.resolve_skill_name(skill_name)
        skill = self._skills.get(canonical_name)
        if not skill:
            logger.warning(f"Skill {skill_name} not found")
            return

        try:
            await skill.stop()
            del self._skills[canonical_name]
            logger.info(f"Unloaded skill: {canonical_name}")
        except Exception as e:
            logger.error(f"Failed to unload skill {skill_name}: {e}")

    async def start_skill(self, skill_name: str):
        """启动Skill"""
        canonical_name = self.resolve_skill_name(skill_name)
        skill = self._skills.get(canonical_name)
        if not skill:
            logger.error(f"Skill {skill_name} not found")
            return

        try:
            await skill.start()
            logger.info(f"Started skill: {canonical_name}")
        except Exception as e:
            logger.error(f"Failed to start skill {skill_name}: {e}")

    async def stop_skill(self, skill_name: str):
        """停止Skill"""
        canonical_name = self.resolve_skill_name(skill_name)
        skill = self._skills.get(canonical_name)
        if not skill:
            return

        try:
            await skill.stop()
            logger.info(f"Stopped skill: {canonical_name}")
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
        return self._skills.get(self.resolve_skill_name(skill_name))

    def resolve_skill_name(self, skill_name: str) -> str:
        """解析Skill名称（支持历史配置别名）"""
        return self._skill_aliases.get(skill_name, skill_name)

    def _register_aliases(self, canonical_name: str):
        """注册常用别名，避免配置键改名导致加载失败"""
        aliases = {
            "skeleton": ["skeleton_detection", "posture_monitor"],
            "input_monitor": ["input_tracking", "screen_monitoring"],
            "task_manager": ["task_workflow", "task_scheduler"],
            "activitywatch": ["activity_watch", "aw_monitor"],
        }

        for alias in aliases.get(canonical_name, []):
            self._skill_aliases[alias] = canonical_name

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
