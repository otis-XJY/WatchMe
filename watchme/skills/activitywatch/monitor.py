"""ActivityWatch 监控Skill - 基于开源 ActivityWatch 服务采集窗口使用数据"""

import asyncio
import socket
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import aiohttp
from loguru import logger

from watchme.core.event_bus import EventBus
from watchme.core.storage import Storage
from watchme.skills.base import Skill


class ActivityWatchSkill(Skill):
    """通过 ActivityWatch API 获取窗口和屏幕使用情况"""

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        event_bus: EventBus,
        storage: Storage,
    ):
        super().__init__(name, config, event_bus, storage)
        self.server_url = config.get("server_url", "http://127.0.0.1:5600").rstrip("/")
        self.poll_interval = max(5, int(config.get("poll_interval_seconds", 15)))
        self.window_bucket_prefix = config.get(
            "window_bucket_prefix", "aw-watcher-window_"
        )
        self.hostname = config.get("hostname", socket.gethostname())

        self._session: Optional[aiohttp.ClientSession] = None
        self._poll_task: Optional[asyncio.Task] = None
        self._window_bucket_id: Optional[str] = None
        self._last_poll_time = datetime.now(timezone.utc) - timedelta(
            seconds=self.poll_interval
        )

    async def initialize(self):
        """初始化连接并检查ActivityWatch可用性"""
        timeout = aiohttp.ClientTimeout(total=10)
        self._session = aiohttp.ClientSession(timeout=timeout)

        info = await self._request_json("/api/0/info")
        if not info:
            raise RuntimeError(
                "ActivityWatch server is not reachable. Start aw-server first."
            )

        self._window_bucket_id = await self._resolve_window_bucket()
        if not self._window_bucket_id:
            raise RuntimeError("No ActivityWatch window bucket found")

        logger.info(
            f"ActivityWatch initialized, bucket={self._window_bucket_id}, interval={self.poll_interval}s"
        )

    async def start(self):
        await super().start()
        self._poll_task = asyncio.create_task(self._poll_loop())

    async def stop(self):
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass

        if self._session:
            await self._session.close()
            self._session = None

        await super().stop()

    async def execute(self, task: Any):
        """按需触发一次拉取"""
        await self._poll_once()

    async def _poll_loop(self):
        while self.is_running:
            try:
                await self._poll_once()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error(f"ActivityWatch poll failed: {exc}")
            await asyncio.sleep(self.poll_interval)

    async def _poll_once(self):
        if not self._window_bucket_id:
            return

        end_time = datetime.now(timezone.utc)
        events = await self._fetch_window_events(self._last_poll_time, end_time)
        self._last_poll_time = end_time

        if not events:
            return

        total_screen_seconds = 0
        latest_payload: Optional[Dict[str, Any]] = None

        for event in events:
            duration = int(float(event.get("duration", 0)))
            if duration <= 0:
                continue

            data = event.get("data", {})
            timestamp = event.get("timestamp")
            app_name = data.get("app") or "Unknown"
            window_title = data.get("title") or ""
            total_screen_seconds += duration

            usage_record = {
                "app_name": app_name,
                "window_title": window_title,
                "duration": duration,
                "timestamp": timestamp,
            }
            await self.storage.save_window_usage(usage_record)
            latest_payload = usage_record

        if total_screen_seconds > 0:
            await self.storage.update_activity_stats(
                datetime.now(),
                {
                    "total_screen_time": total_screen_seconds,
                    "total_keystrokes": 0,
                    "total_mouse_clicks": 0,
                },
            )

        if latest_payload:
            await self.emit_event("window_changed", latest_payload)

    async def _resolve_window_bucket(self) -> Optional[str]:
        buckets = await self._request_json("/api/0/buckets")
        if not isinstance(buckets, dict):
            return None

        preferred_bucket = f"{self.window_bucket_prefix}{self.hostname}"
        if preferred_bucket in buckets:
            return preferred_bucket

        candidates = [
            bucket_id
            for bucket_id in buckets
            if bucket_id.startswith(self.window_bucket_prefix)
        ]
        return candidates[0] if candidates else None

    async def _fetch_window_events(
        self, start_time: datetime, end_time: datetime
    ) -> List[Dict[str, Any]]:
        params = {
            "start": start_time.isoformat(),
            "end": end_time.isoformat(),
        }
        path = f"/api/0/buckets/{self._window_bucket_id}/events"
        payload = await self._request_json(path, params=params)
        return payload if isinstance(payload, list) else []

    async def _request_json(
        self, path: str, params: Optional[Dict[str, str]] = None
    ) -> Optional[Any]:
        if not self._session:
            return None
        url = f"{self.server_url}{path}"
        try:
            async with self._session.get(url, params=params) as response:
                if response.status >= 400:
                    logger.warning(f"ActivityWatch request failed: {response.status} {url}")
                    return None
                return await response.json()
        except aiohttp.ClientError as exc:
            logger.warning(f"ActivityWatch request error: {exc}")
            return None
