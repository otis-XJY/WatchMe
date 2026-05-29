import pytest

from watchme.core.event_bus import EventBus
from watchme.core.skill_manager import SkillManager
from watchme.skills.base import Skill


class DummyStorage:
    pass


class DummySkill(Skill):
    def __init__(self, name, config, event_bus, storage):
        super().__init__(name, config, event_bus, storage)
        self.initialized = False

    async def initialize(self):
        self.initialized = True

    async def start(self):
        await super().start()

    async def stop(self):
        await super().stop()

    async def execute(self, task):
        return {"ok": True, "task": task}


@pytest.mark.asyncio
async def test_skill_manager_resolve_alias_and_load():
    manager = SkillManager(EventBus(), DummyStorage())
    manager._register_aliases("activitywatch")
    manager._skill_classes["activitywatch"] = DummySkill

    loaded = await manager.load_skill("activity_watch", {"poll_interval_seconds": 15})

    assert manager.resolve_skill_name("activity_watch") == "activitywatch"
    assert loaded is not None
    assert loaded.initialized is True
    assert manager.get_skill("activity_watch") is loaded
