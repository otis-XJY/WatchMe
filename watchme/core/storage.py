"""存储引擎模块"""

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite
from loguru import logger


class Storage:
    """存储引擎 - 使用SQLite存储数据"""

    def __init__(self, base_path: str = "data/"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._connections: Dict[str, aiosqlite.Connection] = {}

    async def get_connection(self, db_name: str) -> aiosqlite.Connection:
        """获取数据库连接"""
        if db_name not in self._connections:
            db_path = self.base_path / f"{db_name}.db"
            conn = await aiosqlite.connect(str(db_path))
            conn.row_factory = aiosqlite.Row
            self._connections[db_name] = conn
        return self._connections[db_name]

    async def initialize(self):
        """初始化数据库表"""
        # 异常记录表
        conn = await self.get_connection("anomalies")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                status VARCHAR(50) NOT NULL,
                snapshot_path VARCHAR(500),
                duration INTEGER,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_anomalies_date ON anomalies(start_time)"
        )
        await conn.commit()

        # 使用统计表
        conn = await self.get_connection("usage")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS window_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_name VARCHAR(200),
                window_title VARCHAR(500),
                duration INTEGER,
                timestamp TIMESTAMP
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS activity_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE NOT NULL,
                total_screen_time INTEGER DEFAULT 0,
                total_keystrokes INTEGER DEFAULT 0,
                total_mouse_clicks INTEGER DEFAULT 0,
                UNIQUE(date)
            )
        """)
        await conn.commit()

        # 任务表
        conn = await self.get_connection("tasks")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title VARCHAR(500) NOT NULL,
                description TEXT,
                status VARCHAR(50) DEFAULT 'pending',
                priority INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                result TEXT,
                metadata TEXT
            )
        """)
        await conn.commit()

        logger.info("Storage initialized")

    async def save_anomaly(self, anomaly: Dict[str, Any]) -> int:
        """保存异常记录"""
        conn = await self.get_connection("anomalies")
        cursor = await conn.execute(
            """
            INSERT INTO anomalies (start_time, end_time, status, snapshot_path, duration, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                anomaly.get("start_time"),
                anomaly.get("end_time"),
                anomaly.get("status"),
                anomaly.get("snapshot_path"),
                anomaly.get("duration"),
                anomaly.get("metadata"),
            ),
        )
        await conn.commit()
        return cursor.lastrowid

    async def get_anomalies(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """获取异常记录"""
        conn = await self.get_connection("anomalies")
        query = "SELECT * FROM anomalies WHERE 1=1"
        params = []

        if start_date:
            query += " AND start_time >= ?"
            params.append(start_date)
        if end_date:
            query += " AND start_time <= ?"
            params.append(end_date)

        query += " ORDER BY start_time DESC LIMIT ?"
        params.append(limit)

        cursor = await conn.execute(query, params)
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]

    async def save_window_usage(self, usage: Dict[str, Any]):
        """保存窗口使用记录"""
        conn = await self.get_connection("usage")
        await conn.execute(
            """
            INSERT INTO window_usage (app_name, window_title, duration, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            (
                usage.get("app_name"),
                usage.get("window_title"),
                usage.get("duration"),
                usage.get("timestamp"),
            ),
        )
        await conn.commit()

    async def update_activity_stats(self, date: datetime, stats: Dict[str, int]):
        """更新活动统计"""
        conn = await self.get_connection("usage")
        date_str = date.strftime("%Y-%m-%d")
        await conn.execute(
            """
            INSERT INTO activity_stats (date, total_screen_time, total_keystrokes, total_mouse_clicks)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                total_screen_time = activity_stats.total_screen_time + excluded.total_screen_time,
                total_keystrokes = activity_stats.total_keystrokes + excluded.total_keystrokes,
                total_mouse_clicks = activity_stats.total_mouse_clicks + excluded.total_mouse_clicks
            """,
            (
                date_str,
                stats.get("total_screen_time", 0),
                stats.get("total_keystrokes", 0),
                stats.get("total_mouse_clicks", 0),
            ),
        )
        await conn.commit()

    async def save_task(self, task: Dict[str, Any]) -> int:
        """保存任务"""
        conn = await self.get_connection("tasks")
        cursor = await conn.execute(
            """
            INSERT INTO tasks (title, description, status, priority, metadata)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                task.get("title"),
                task.get("description"),
                task.get("status", "pending"),
                task.get("priority", 0),
                task.get("metadata"),
            ),
        )
        await conn.commit()
        return cursor.lastrowid

    async def update_task(self, task_id: int, updates: Dict[str, Any]):
        """更新任务"""
        conn = await self.get_connection("tasks")
        set_clauses = []
        params = []

        for key, value in updates.items():
            set_clauses.append(f"{key} = ?")
            params.append(value)

        params.append(task_id)
        query = f"UPDATE tasks SET {', '.join(set_clauses)} WHERE id = ?"
        await conn.execute(query, params)
        await conn.commit()

    async def cleanup_old_data(self, retention_days: int = 30):
        """清理旧数据"""
        cutoff_date = datetime.now() - timedelta(days=retention_days)

        for db_name in ["anomalies", "usage", "tasks"]:
            conn = await self.get_connection(db_name)
            if db_name == "anomalies":
                await conn.execute(
                    "DELETE FROM anomalies WHERE start_time < ?", (cutoff_date,)
                )
            elif db_name == "usage":
                await conn.execute(
                    "DELETE FROM window_usage WHERE timestamp < ?", (cutoff_date,)
                )
            await conn.commit()

        logger.info(f"Cleaned up data older than {retention_days} days")

    async def close(self):
        """关闭所有连接"""
        for conn in self._connections.values():
            await conn.close()
        self._connections.clear()
