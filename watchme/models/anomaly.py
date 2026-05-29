"""异常数据模型"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Anomaly:
    """异常记录"""

    id: Optional[int] = None
    start_time: datetime = None
    end_time: Optional[datetime] = None
    status: str = ""
    snapshot_path: Optional[str] = None
    duration: int = 0
    metadata: Optional[str] = None
    created_at: datetime = None

    def __post_init__(self):
        if self.start_time is None:
            self.start_time = datetime.now()
        if self.created_at is None:
            self.created_at = datetime.now()

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "status": self.status,
            "snapshot_path": self.snapshot_path,
            "duration": self.duration,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
