"""WatchMe deployment healthcheck."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import List

# Ensure `python scripts/healthcheck.py` works from repo root without installing package.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from watchme.core.config import Config
from watchme.core.event_bus import EventBus
from watchme.core.skill_manager import SkillManager
from watchme.core.storage import Storage


REQUIRED_SKILLS = {"skeleton", "input_monitor", "activitywatch", "task_manager"}


async def run_healthcheck(config_path: str) -> int:
    errors: List[str] = []

    try:
        config = Config(config_path=config_path)
        print(f"[OK] Config loaded: {config_path}")
    except Exception as exc:
        print(f"[FAIL] Config load failed: {exc}")
        return 1

    storage = Storage(str(config.data_path))
    try:
        await storage.initialize()
        print(f"[OK] SQLite initialized: {config.data_path}")
    except Exception as exc:
        errors.append(f"SQLite initialize failed: {exc}")
    finally:
        await storage.close()

    skill_manager = SkillManager(EventBus(), storage)
    try:
        await skill_manager.discover_skills()
        discovered = set(skill_manager._skill_classes.keys())  # healthcheck visibility
        missing = sorted(REQUIRED_SKILLS - discovered)
        if missing:
            errors.append(f"Missing skills: {', '.join(missing)}")
        else:
            print("[OK] Required skills discovered")
    except Exception as exc:
        errors.append(f"Skill discovery failed: {exc}")

    if errors:
        for message in errors:
            print(f"[FAIL] {message}")
        return 1

    print("[OK] Healthcheck passed")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="WatchMe deployment healthcheck")
    parser.add_argument(
        "--config",
        default=Config.DEFAULT_CONFIG_PATH,
        help="Config file path (default: config.yaml)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return asyncio.run(run_healthcheck(args.config))


if __name__ == "__main__":
    sys.exit(main())
