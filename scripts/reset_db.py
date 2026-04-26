#!/usr/bin/env python3
"""
重置数据库脚本 - 清空所有数据并重新创建表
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
import asyncmy

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def reset_database() -> None:
    """重置数据库"""
    settings = get_settings()
    logger.info(f"Database: {settings.MYSQL_HOST}:{settings.MYSQL_PORT}")
    logger.info(f"Database name: {settings.MYSQL_DATABASE}")

    # 先连接到MySQL服务器（不指定数据库）
    conn = await asyncmy.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
    )

    try:
        async with conn.cursor() as cur:
            # 删除并重新创建数据库
            await cur.execute(f"DROP DATABASE IF EXISTS `{settings.MYSQL_DATABASE}`")
            await cur.execute(f"CREATE DATABASE `{settings.MYSQL_DATABASE}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            logger.info(f"Database `{settings.MYSQL_DATABASE}` recreated")

        # 重新连接到指定数据库
        await conn.select_db(settings.MYSQL_DATABASE)

        # 读取并执行schema
        schema_path = PROJECT_ROOT / "db" / "schema.sql"
        if not schema_path.exists():
            logger.error(f"Schema file not found: {schema_path}")
            return

        schema_sql = schema_path.read_text(encoding="utf-8")

        # 移除USE语句，因为我们已经选择了数据库
        lines = schema_sql.split("\n")
        filtered_lines = [line for line in lines if not line.strip().upper().startswith("USE ")]
        schema_sql = "\n".join(filtered_lines)

        # 按分号分割并执行每条语句
        statements = []
        current_statement = []
        in_comment = False

        for line in schema_sql.split("\n"):
            line = line.strip()
            if not line or line.startswith("--"):
                continue
            if line.startswith("/*"):
                in_comment = True
                continue
            if line.endswith("*/"):
                in_comment = False
                continue
            if in_comment:
                continue

            current_statement.append(line)
            if line.endswith(";"):
                statements.append("\n".join(current_statement))
                current_statement = []

        if current_statement:
            statements.append("\n".join(current_statement))

        async with conn.cursor() as cur:
            for stmt in statements:
                stmt = stmt.strip()
                if stmt:
                    try:
                        await cur.execute(stmt)
                        logger.info("Executed statement successfully")
                    except Exception as e:
                        logger.warning(f"Could not execute statement (might be OK): {e}")

        await conn.commit()
        logger.info("Database reset completed successfully!")

    finally:
        conn.close()


if __name__ == "__main__":
    asyncio.run(reset_database())
