#!/usr/bin/env python3
"""
数据库初始化脚本
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import asyncio
import logging

from app.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def init_database() -> None:
    """初始化数据库"""
    settings = get_settings()
    logger.info(f"Database: {settings.MYSQL_HOST}:{settings.MYSQL_PORT}")
    logger.info(f"Database name: {settings.MYSQL_DATABASE}")

    schema_path = PROJECT_ROOT / "db" / "schema.sql"
    if not schema_path.exists():
        logger.warning(f"Schema file not found: {schema_path}")
        return

    logger.info("Please execute the schema manually:")
    logger.info(f"  mysql -h {settings.MYSQL_HOST} -P {settings.MYSQL_PORT} "
                f"-u {settings.MYSQL_USER} -p < {schema_path}")


if __name__ == "__main__":
    asyncio.run(init_database())
