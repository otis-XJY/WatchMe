"""图像处理工具"""

from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import numpy as np


def compress_image(
    image: np.ndarray,
    max_size: tuple = (640, 480),
    quality: int = 80,
) -> np.ndarray:
    """
    压缩图像

    Args:
        image: 原始图像
        max_size: 最大尺寸 (width, height)
        quality: JPEG质量 (0-100)

    Returns:
        压缩后的图像
    """
    height, width = image.shape[:2]

    # 计算缩放比例
    scale = min(max_size[0] / width, max_size[1] / height, 1.0)

    if scale < 1.0:
        new_width = int(width * scale)
        new_height = int(height * scale)
        image = cv2.resize(image, (new_width, new_height))

    return image


def save_snapshot(
    image: np.ndarray,
    directory: str = "data/anomalies/snapshots",
    prefix: str = "snapshot",
    quality: int = 80,
) -> str:
    """
    保存快照

    Args:
        image: 图像
        directory: 保存目录
        prefix: 文件名前缀
        quality: JPEG质量

    Returns:
        保存的文件路径
    """
    # 创建目录
    Path(directory).mkdir(parents=True, exist_ok=True)

    # 生成文件名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_{timestamp}.jpg"
    filepath = Path(directory) / filename

    # 压缩并保存
    compressed = compress_image(image, quality=quality)
    cv2.imwrite(str(filepath), compressed, [cv2.IMWRITE_JPEG_QUALITY, quality])

    return str(filepath)
