"""配置管理模块"""

from pathlib import Path
from typing import Any, Dict, Optional

import yaml


class Config:
    """配置管理器"""

    DEFAULT_CONFIG_PATH = "config.yaml"
    EXAMPLE_CONFIG_PATH = "config.example.yaml"

    def __init__(self, config_path: Optional[str] = None):
        self._config: Dict[str, Any] = {}
        self._config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._load_config()

    def _load_config(self):
        """加载配置文件"""
        config_path = Path(self._config_path)

        if not config_path.exists():
            example_path = Path(self.EXAMPLE_CONFIG_PATH)
            if example_path.exists():
                import shutil
                shutil.copy(example_path, config_path)
            else:
                self._config = {}
                return

        with open(config_path, "r", encoding="utf-8") as f:
            self._config = yaml.safe_load(f) or {}

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值，支持点号分隔路径"""
        keys = key.split(".")
        value = self._config

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default

        return value

    def set(self, key: str, value: Any):
        """设置配置值"""
        keys = key.split(".")
        config = self._config

        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        config[keys[-1]] = value

    def save(self):
        """保存配置到文件"""
        with open(self._config_path, "w", encoding="utf-8") as f:
            yaml.dump(self._config, f, default_flow_style=False, allow_unicode=True)

    def get_skill_config(self, skill_name: str) -> Dict[str, Any]:
        """获取Skill配置"""
        return self.get(f"watchme.skills.{skill_name}.config", {})

    def is_skill_enabled(self, skill_name: str) -> bool:
        """检查Skill是否启用"""
        return self.get(f"watchme.skills.{skill_name}.enabled", False)

    @property
    def data_path(self) -> Path:
        """获取数据存储路径"""
        return Path(self.get("watchme.storage.base_path", "data/"))

    @property
    def log_path(self) -> Path:
        """获取日志路径"""
        return Path(self.get("watchme.logging.file", "logs/watchme.log"))
