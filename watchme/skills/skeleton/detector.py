"""骨架检测Skill - 使用MediaPipe Pose检测学习状态"""

import asyncio
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional

import cv2
import mediapipe as mp
import numpy as np
from loguru import logger

from watchme.skills.base import Skill
from watchme.core.event_bus import EventBus
from watchme.core.storage import Storage


class UserStatus(str, Enum):
    """用户状态枚举"""

    STUDYING = "studying"  # 正常学习
    LOOKING_DOWN = "looking_down"  # 低头（可能玩手机）
    AWAY_FROM_DESK = "away_from_desk"  # 离开座位
    SLEEPING = "sleeping"  # 趴在桌上
    UNKNOWN = "unknown"


@dataclass
class AnomalyRecord:
    """异常记录"""

    start_time: datetime
    status: UserStatus
    snapshot_path: Optional[str] = None
    end_time: Optional[datetime] = None
    duration: int = 0


class SkeletonDetectionSkill(Skill):
    """骨架检测Skill - 使用MediaPipe Pose进行人体姿态分析"""

    def __init__(
        self,
        name: str,
        config: Dict[str, Any],
        event_bus: EventBus,
        storage: Storage,
    ):
        super().__init__(name, config, event_bus, storage)

        # MediaPipe组件
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.pose = None

        # 摄像头
        self.camera = None

        # 检测参数
        self.detection_confidence = config.get("detection_confidence", 0.7)
        self.tracking_confidence = config.get("tracking_confidence", 0.7)
        self.anomaly_threshold = config.get("anomaly_threshold_seconds", 30)
        self.head_tilt_threshold = config.get("head_tilt_threshold", 30)
        self.snapshot_quality = config.get("snapshot_quality", 80)

        # 状态追踪
        self.current_status = UserStatus.UNKNOWN
        self.current_anomaly: Optional[AnomalyRecord] = None
        self.anomaly_start_time: Optional[datetime] = None

        # 快照存储路径
        self.snapshot_dir = Path("data/anomalies/snapshots")
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)

        # 检测任务
        self._detection_task: Optional[asyncio.Task] = None

    async def initialize(self):
        """初始化MediaPipe和摄像头"""
        logger.info("Initializing Skeleton Detection Skill...")

        # 初始化MediaPipe Pose
        self.pose = self.mp_pose.Pose(
            min_detection_confidence=self.detection_confidence,
            min_tracking_confidence=self.tracking_confidence,
            model_complexity=1,  # 0=lite, 1=full, 2=heavy
        )

        # 初始化摄像头
        camera_index = self.config.get("camera_index", 0)
        self.camera = cv2.VideoCapture(camera_index)

        if not self.camera.isOpened():
            raise RuntimeError(f"Failed to open camera {camera_index}")

        logger.info(f"Camera {camera_index} opened successfully")

    async def start(self):
        """启动检测循环"""
        await super().start()

        # 启动检测循环
        self._detection_task = asyncio.create_task(self._detection_loop())
        logger.info("Skeleton detection started")

    async def stop(self):
        """停止检测"""
        # 停止检测任务
        if self._detection_task:
            self._detection_task.cancel()
            try:
                await self._detection_task
            except asyncio.CancelledError:
                pass

        # 释放资源
        if self.camera:
            self.camera.release()
        if self.pose:
            self.pose.close()

        await super().stop()

    async def execute(self, task: Any):
        """执行任务"""
        # 可以用于执行特定的检测任务
        pass

    async def _detection_loop(self):
        """主检测循环"""
        logger.info("Detection loop started")

        while self.is_running:
            try:
                ret, frame = self.camera.read()
                if not ret:
                    logger.warning("Failed to read frame")
                    await asyncio.sleep(0.1)
                    continue

                # 转换颜色空间
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # 进行姿态检测
                results = self.pose.process(rgb_frame)

                if results.pose_landmarks:
                    # 分析姿态
                    status = self._analyze_pose(results.pose_landmarks)

                    # 处理状态变化
                    await self._process_status(frame, status)

                # 控制帧率（约10fps）
                await asyncio.sleep(0.1)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Detection error: {e}")
                await asyncio.sleep(1)

    def _analyze_pose(self, landmarks) -> UserStatus:
        """
        分析姿态，返回用户状态

        使用MediaPipe Pose的关键点进行姿态分析
        """
        # 获取关键点
        nose = landmarks.landmark[self.mp_pose.PoseLandmark.NOSE]
        left_shoulder = landmarks.landmark[self.mp_pose.PoseLandmark.LEFT_SHOULDER]
        right_shoulder = landmarks.landmark[self.mp_pose.PoseLandmark.RIGHT_SHOULDER]
        left_hip = landmarks.landmark[self.mp_pose.PoseLandmark.LEFT_HIP]
        right_hip = landmarks.landmark[self.mp_pose.PoseLandmark.RIGHT_HIP]
        left_ear = landmarks.landmark[self.mp_pose.PoseLandmark.LEFT_EAR]
        right_ear = landmarks.landmark[self.mp_pose.PoseLandmark.RIGHT_EAR]

        # 检查是否在座位上（通过检测臀部关键点的可见性）
        if left_hip.visibility < 0.5 or right_hip.visibility < 0.5:
            return UserStatus.AWAY_FROM_DESK

        # 计算头部倾斜角度
        head_tilt = self._calculate_head_tilt(nose, left_shoulder, right_shoulder)

        # 计算肩膀中心点
        shoulder_center_y = (left_shoulder.y + right_shoulder.y) / 2

        # 判断是否趴在桌上（鼻子位置低于肩膀）
        if nose.y > shoulder_center_y + 0.1:
            return UserStatus.SLEEPING

        # 判断是否低头
        if head_tilt > self.head_tilt_threshold:
            return UserStatus.LOOKING_DOWN

        return UserStatus.STUDYING

    def _calculate_head_tilt(self, nose, left_shoulder, right_shoulder) -> float:
        """
        计算头部倾斜角度

        通过鼻子和肩膀中心的相对位置计算
        """
        # 肩膀中心点
        shoulder_center_x = (left_shoulder.x + right_shoulder.x) / 2
        shoulder_center_y = (left_shoulder.y + right_shoulder.y) / 2

        # 计算鼻子相对于肩膀中心的偏移
        dx = nose.x - shoulder_center_x
        dy = nose.y - shoulder_center_y

        # 计算角度（弧度转角度）
        if dy > 0:  # 鼻子在肩膀下方
            angle = np.degrees(np.arctan2(abs(dx), dy))
        else:
            angle = 90  # 鼻子在肩膀上方

        return angle

    async def _process_status(self, frame, status: UserStatus):
        """处理检测到的状态"""
        now = datetime.now()

        # 状态变化
        if status != self.current_status:
            # 如果之前有异常，结束它
            if self.current_anomaly and self.current_status != UserStatus.STUDYING:
                await self._end_anomaly(now)

            # 更新状态
            self.current_status = status

            # 如果是异常状态，开始记录
            if status != UserStatus.STUDYING:
                await self._start_anomaly(frame, status, now)

        # 如果持续异常状态，检查是否超过阈值
        elif self.current_anomaly and status != UserStatus.STUDYING:
            duration = (now - self.current_anomaly.start_time).seconds

            if duration >= self.anomaly_threshold:
                # 发布异常事件
                await self._emit_anomaly_event()

                # 保存快照
                snapshot_path = self._save_snapshot(frame)

                # 更新异常记录
                self.current_anomaly.snapshot_path = snapshot_path
                self.current_anomaly.duration = duration

                # 重置异常开始时间（避免重复触发）
                self.current_anomaly.start_time = now

    async def _start_anomaly(
        self, frame, status: UserStatus, timestamp: datetime
    ):
        """开始记录异常"""
        self.current_anomaly = AnomalyRecord(
            start_time=timestamp,
            status=status,
        )
        logger.info(f"Anomaly started: {status.value}")

    async def _end_anomaly(self, timestamp: datetime):
        """结束异常记录"""
        if self.current_anomaly:
            self.current_anomaly.end_time = timestamp
            self.current_anomaly.duration = (
                timestamp - self.current_anomaly.start_time
            ).seconds

            # 保存到存储
            await self.storage.save_anomaly(
                {
                    "start_time": self.current_anomaly.start_time,
                    "end_time": self.current_anomaly.end_time,
                    "status": self.current_anomaly.status.value,
                    "snapshot_path": self.current_anomaly.snapshot_path,
                    "duration": self.current_anomaly.duration,
                }
            )

            logger.info(
                f"Anomaly ended: {self.current_anomaly.status.value}, "
                f"duration: {self.current_anomaly.duration}s"
            )
            self.current_anomaly = None

    async def _emit_anomaly_event(self):
        """发布异常事件"""
        if self.current_anomaly:
            await self.emit_event(
                "anomaly_detected",
                {
                    "status": self.current_anomaly.status.value,
                    "start_time": self.current_anomaly.start_time.isoformat(),
                    "snapshot_path": self.current_anomaly.snapshot_path,
                    "duration": self.current_anomaly.duration,
                },
            )

    def _save_snapshot(self, frame) -> str:
        """保存快照"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"anomaly_{timestamp}.jpg"
        filepath = self.snapshot_dir / filename

        # 压缩并保存
        cv2.imwrite(str(filepath), frame, [cv2.IMWRITE_JPEG_QUALITY, self.snapshot_quality])

        return str(filepath)
