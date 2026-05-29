"""输入监控Skill - 使用pynput监控键盘鼠标活动"""

import asyncio
import platform
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from loguru import logger
from pynput import keyboard, mouse

from watchme.skills.base import Skill
from watchme.core.event_bus import EventBus
from watchme.core.storage import Storage


@dataclass
class ActivityStats:
    """活动统计"""

    date: str = ""
    total_keystrokes: int = 0
    total_mouse_clicks: int = 0
    total_mouse_moves: int = 0
    total_screen_time: int = 0  # 秒
    last_activity_time: Optional[datetime] = None
    app_usage: Dict[str, int] = field(default_factory=lambda: defaultdict(int))


@dataclass
class WindowInfo:
    """窗口信息"""

    app_name: str = ""
    window_title: str = ""
    pid: int = 0


class InputMonitorSkill(Skill):
    """输入监控Skill - 监控键盘输入和屏幕使用时长"""

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        event_bus: EventBus,
        storage: Storage,
    ):
        super().__init__(name, config, event_bus, storage)

        # 监控配置
        self.track_keystrokes = config.get("track_keystrokes", True)
        self.track_mouse = config.get("track_mouse", True)
        self.track_windows = config.get("track_windows", True)
        self.idle_threshold = config.get("idle_threshold_seconds", 300)
        self.window_sample_interval = config.get("window_sample_interval", 1)

        # 监听器
        self._keyboard_listener: Optional[keyboard.Listener] = None
        self._mouse_listener: Optional[mouse.Listener] = None

        # 统计数据
        self._stats = ActivityStats(date=datetime.now().strftime("%Y-%m-%d"))
        self._current_window: Optional[WindowInfo] = None
        self._window_start_time: Optional[datetime] = None
        self._last_saved_totals = {
            "total_screen_time": 0,
            "total_keystrokes": 0,
            "total_mouse_clicks": 0,
        }

        # 任务
        self._window_track_task: Optional[asyncio.Task] = None
        self._stats_save_task: Optional[asyncio.Task] = None

        # 平台检测
        self._platform = platform.system()

    async def initialize(self):
        """初始化监控器"""
        logger.info("Initializing Input Monitor Skill...")

        # 根据平台导入窗口监控模块
        if self._platform == "Darwin":
            try:
                import AppKit
                self._app_kit = AppKit
            except ImportError:
                logger.warning("AppKit not available, window tracking disabled")
                self.track_windows = False
        elif self._platform == "Windows":
            try:
                import win32gui
                self._win32gui = win32gui
            except ImportError:
                logger.warning("win32gui not available, window tracking disabled")
                self.track_windows = False

    async def start(self):
        """启动监控"""
        await super().start()

        # 启动键盘监听
        if self.track_keystrokes:
            self._keyboard_listener = keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release,
            )
            self._keyboard_listener.start()
            logger.info("Keyboard listener started")

        # 启动鼠标监听
        if self.track_mouse:
            self._mouse_listener = mouse.Listener(
                on_click=self._on_mouse_click,
                on_scroll=self._on_mouse_scroll,
            )
            self._mouse_listener.start()
            logger.info("Mouse listener started")

        # 启动窗口追踪
        if self.track_windows:
            self._window_track_task = asyncio.create_task(self._track_window_loop())

        # 启动统计保存任务
        self._stats_save_task = asyncio.create_task(self._save_stats_loop())

        logger.info("Input Monitor started")

    async def stop(self):
        """停止监控"""
        # 停止监听器
        if self._keyboard_listener:
            self._keyboard_listener.stop()
        if self._mouse_listener:
            self._mouse_listener.stop()

        # 停止任务
        if self._window_track_task:
            self._window_track_task.cancel()
            try:
                await self._window_track_task
            except asyncio.CancelledError:
                pass

        if self._stats_save_task:
            self._stats_save_task.cancel()
            try:
                await self._stats_save_task
            except asyncio.CancelledError:
                pass

        # 保存最终统计
        await self._save_stats()

        await super().stop()

    async def execute(self, task: Any):
        """执行任务"""
        pass

    def _on_key_press(self, key):
        """键盘按下事件"""
        self._stats.total_keystrokes += 1
        self._stats.last_activity_time = datetime.now()

    def _on_key_release(self, key):
        """键盘释放事件"""
        pass

    def _on_mouse_click(self, x, y, button, pressed):
        """鼠标点击事件"""
        if pressed:
            self._stats.total_mouse_clicks += 1
            self._stats.last_activity_time = datetime.now()

    def _on_mouse_scroll(self, x, y, dx, dy):
        """鼠标滚动事件"""
        pass

    async def _track_window_loop(self):
        """窗口追踪循环"""
        logger.info("Window tracking started")

        while self.is_running:
            try:
                window_info = self._get_active_window()

                if window_info and window_info != self._current_window:
                    # 窗口切换
                    if self._current_window and self._window_start_time:
                        duration = (datetime.now() - self._window_start_time).seconds
                        self._stats.app_usage[self._current_window.app_name] += duration
                        self._stats.total_screen_time += duration

                        # 发布窗口使用事件
                        await self.emit_event(
                            "window_changed",
                            {
                                "app_name": self._current_window.app_name,
                                "window_title": self._current_window.window_title,
                                "duration": duration,
                            },
                        )

                    self._current_window = window_info
                    self._window_start_time = datetime.now()

                await asyncio.sleep(self.window_sample_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Window tracking error: {e}")
                await asyncio.sleep(1)

    def _get_active_window(self) -> Optional[WindowInfo]:
        """获取当前活动窗口信息"""
        try:
            if self._platform == "Darwin":
                return self._get_active_window_macos()
            elif self._platform == "Windows":
                return self._get_active_window_windows()
            elif self._platform == "Linux":
                return self._get_active_window_linux()
        except Exception as e:
            logger.debug(f"Failed to get active window: {e}")
        return None

    def _get_active_window_macos(self) -> Optional[WindowInfo]:
        """macOS获取活动窗口"""
        try:
            workspace = self._app_kit.NSWorkspace.sharedWorkspace()
            app = workspace.frontmostApplication()
            return WindowInfo(
                app_name=app.localizedName(),
                window_title="",  # macOS获取窗口标题较复杂
                pid=app.processIdentifier(),
            )
        except Exception:
            return None

    def _get_active_window_windows(self) -> Optional[WindowInfo]:
        """Windows获取活动窗口"""
        try:
            hwnd = self._win32gui.GetForegroundWindow()
            title = self._win32gui.GetWindowText(hwnd)
            return WindowInfo(
                app_name=title.split(" - ")[-1] if " - " in title else title,
                window_title=title,
                pid=0,
            )
        except Exception:
            return None

    def _get_active_window_linux(self) -> Optional[WindowInfo]:
        """Linux获取活动窗口"""
        # TODO: 实现Linux窗口获取
        return None

    async def _save_stats_loop(self):
        """定期保存统计"""
        while self.is_running:
            try:
                await asyncio.sleep(60)  # 每分钟保存一次
                await self._save_stats()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Stats save error: {e}")

    async def _save_stats(self):
        """保存统计数据"""
        try:
            delta_screen = max(
                0,
                self._stats.total_screen_time
                - self._last_saved_totals["total_screen_time"],
            )
            delta_keys = max(
                0,
                self._stats.total_keystrokes
                - self._last_saved_totals["total_keystrokes"],
            )
            delta_clicks = max(
                0,
                self._stats.total_mouse_clicks
                - self._last_saved_totals["total_mouse_clicks"],
            )

            if delta_screen == 0 and delta_keys == 0 and delta_clicks == 0:
                return

            await self.storage.update_activity_stats(
                datetime.now(),
                {
                    "total_screen_time": delta_screen,
                    "total_keystrokes": delta_keys,
                    "total_mouse_clicks": delta_clicks,
                },
            )
            self._last_saved_totals = {
                "total_screen_time": self._stats.total_screen_time,
                "total_keystrokes": self._stats.total_keystrokes,
                "total_mouse_clicks": self._stats.total_mouse_clicks,
            }
        except Exception as e:
            logger.error(f"Failed to save stats: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """获取当前统计"""
        return {
            "date": self._stats.date,
            "keystrokes": self._stats.total_keystrokes,
            "mouse_clicks": self._stats.total_mouse_clicks,
            "last_activity": (
                self._stats.last_activity_time.isoformat()
                if self._stats.last_activity_time
                else None
            ),
            "app_usage": dict(self._stats.app_usage),
        }
