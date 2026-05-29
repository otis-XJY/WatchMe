"""使用统计数据模型"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class WindowUsage:
    """窗口使用记录"""

    id: Optional[int] = None
    app_name: str = ""
    window_title: str = ""
    duration: int = 0
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "app_name": self.app_name,
            "window_title": self.window_title,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class ActivityStats:
    """活动统计"""

    id: Optional[int] = None
    date: datetime = None
    total_screen_time: int = 0
    total_keystrokes: int = 0
    total_mouse_clicks: int = 0

    def __post_init__(self):
        if self.date is None:
            self.date = datetime.now()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date.isoformat() if self.date else None,
            "total_screen_time": self.total_screen_time,
            "total_keystrokes": self.total_keystrokes,
            "total_mouse_clicks": self.total_mouse_clicks,
        }
