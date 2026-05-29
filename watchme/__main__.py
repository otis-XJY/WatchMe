"""WatchMe 主入口"""

import asyncio
import sys
from pathlib import Path

from loguru import logger

from watchme.core.orchestrator import AgentOrchestrator
from watchme.core.config import Config


def setup_logging(config: Config):
    """配置日志"""
    log_config = config.get("watchme.logging", {})

    # 移除默认处理器
    logger.remove()

    # 控制台输出
    logger.add(
        sys.stderr,
        format=log_config.get("format", "{time} | {level} | {message}"),
        level=log_config.get("level", "INFO"),
    )

    # 文件输出
    log_file = log_config.get("file", "logs/watchme.log")
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        str(log_path),
        format=log_config.get("format", "{time} | {level} | {message}"),
        level=log_config.get("level", "INFO"),
        rotation=log_config.get("max_size", "10 MB"),
        retention=log_config.get("backup_count", 5),
    )


async def main():
    """主函数"""
    # 加载配置
    config = Config()

    # 配置日志
    setup_logging(config)

    logger.info("Starting WatchMe...")
    logger.info(f"Version: {config.get('watchme.version', '1.0.0')}")

    # 创建协调器
    orchestrator = AgentOrchestrator(config)

    try:
        # 启动
        await orchestrator.start()

        # 保持运行
        logger.info("WatchMe is running. Press Ctrl+C to stop.")
        while True:
            await asyncio.sleep(1)

    except KeyboardInterrupt:
        logger.info("Shutting down WatchMe...")
    except Exception as e:
        logger.exception(f"Error: {e}")
    finally:
        # 停止
        await orchestrator.stop()
        logger.info("WatchMe stopped.")


def run():
    """控制台入口"""
    asyncio.run(main())


if __name__ == "__main__":
    run()
