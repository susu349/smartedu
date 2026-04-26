"""统一日志：按模块名区分，避免向接口返回堆栈中的敏感信息。"""

from __future__ import annotations

import logging
import os

_configured = False


def configure_logging(level: int | str | None = None) -> None:
    global _configured
    if _configured:
        return
    if level is None:
        raw = os.environ.get("LOG_LEVEL", "INFO")
        level = getattr(logging, str(raw).upper(), logging.INFO)
    elif isinstance(level, str):
        level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    _configured = True


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(name)
