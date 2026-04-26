"""
SmartEdu 日志配置。
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from datetime import datetime
from logging.handlers import RotatingFileHandler

from app.core.config import get_settings


def setup_logging():
    """
    配置全局日志。

    使用：
        from app.core.logging import setup_logging
        setup_logging()
    """
    settings = get_settings()
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    # 根 logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # 清理已有的 handler
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # 日志格式
    fmt = (
        "[%(asctime)s] [%(levelname)s] [%(name)s:%(lineno)d] "
        "- %(message)s"
    )
    formatter = logging.Formatter(fmt)

    # 控制台输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # 文件输出（如果配置了日志目录）
    log_dir = Path(settings.LOG_DIR) if settings.LOG_DIR else (Path("logs"))
    log_dir.mkdir(parents=True, exist_ok=True)

    file_handler = RotatingFileHandler(
        log_dir / "smartedu.log",
        maxBytes=50 * 1024 * 1024,  # 50MB
        backupCount=10,
        encoding="utf-8"
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # 也可以添加错误专用日志
    error_handler = RotatingFileHandler(
        log_dir / "error.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    root_logger.addHandler(error_handler)

    logging.info(f"日志已初始化，等级: {settings.LOG_LEVEL}")
