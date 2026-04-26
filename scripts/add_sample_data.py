#!/usr/bin/env python3
"""
添加示例数据到数据库，用于测试知识图谱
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


async def add_sample_data() -> None:
    """添加示例数据"""
    settings = get_settings()

    conn = await asyncmy.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        database=settings.MYSQL_DATABASE,
    )

    try:
        async with conn.cursor() as cur:
            # 1. 创建一个示例课程
            await cur.execute(
                """
                INSERT INTO courses (teacher_id, course_name, description)
                VALUES (%s, %s, %s)
                """,
                (0, "计算机网络基础", "计算机网络基础知识图谱测试课程")
            )
            course_id = cur.lastrowid
            logger.info(f"Created course with id: {course_id}")

            # 2. 添加章节
            chapters = [
                (course_id, 1, "概述", 1),
                (course_id, 2, "物理层", 2),
                (course_id, 3, "数据链路层", 3),
                (course_id, 4, "网络层", 4),
            ]
            await cur.executemany(
                "INSERT INTO course_chapters (course_id, chapter_id, title, sort_order) VALUES (%s, %s, %s, %s)",
                chapters
            )
            logger.info("Added chapters")

            # 3. 添加节
            sections = [
                (course_id, 1, 1, "计算机网络在信息时代的作用", None, None, 1),
                (course_id, 1, 2, "因特网概述", None, None, 2),
                (course_id, 1, 3, "三种交换方式", None, None, 3),
                (course_id, 2, 1, "物理层的基本概念", None, None, 1),
                (course_id, 2, 2, "数据通信的基础知识", None, None, 2),
                (course_id, 3, 1, "数据链路层概述", None, None, 1),
                (course_id, 3, 2, "点对点协议PPP", None, None, 2),
                (course_id, 4, 1, "网络层概述", None, None, 1),
                (course_id, 4, 2, "网际协议IP", None, None, 2),
            ]
            await cur.executemany(
                """
                INSERT INTO course_sections
                (course_id, chapter_id, section_id, title, video_path, file_path, sort_order)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                sections
            )
            logger.info("Added sections")

            # 4. 添加知识点
            knowledge_items = [
                (course_id, 1, 1, "互联网的两个基本特点", "互联网的两个基本特点是连通性和共享。"),
                (course_id, 1, 1, "网络的分类", "按作用范围可分为：广域网WAN、局域网LAN、城域网MAN、个人区域网PAN。"),
                (course_id, 1, 2, "因特网的组成", "从工作方式上看，因特网可分为边缘部分和核心部分。"),
                (course_id, 1, 3, "电路交换", "电路交换的特点是：面向连接、独占资源、实时性好。"),
                (course_id, 1, 3, "分组交换", "分组交换采用存储转发技术，优点是高效、灵活、迅速、可靠。"),
                (course_id, 2, 1, "物理层的主要任务", "物理层考虑的是怎样在连接各种计算机的传输媒体上传输数据比特流。"),
                (course_id, 2, 2, "数据通信系统模型", "数据通信系统可分为源系统、传输系统、目的系统三部分。"),
                (course_id, 3, 1, "链路与数据链路", "链路是无源的点到点的物理线路段；数据链路则是另外加上了必要的通信协议。"),
                (course_id, 3, 2, "PPP协议的特点", "PPP协议是用户计算机和ISP进行通信时最常用的数据链路层协议。"),
                (course_id, 4, 1, "网络层的两个层面", "网络层向上提供了数据平面和控制平面两个层面。"),
                (course_id, 4, 2, "IP地址", "IP地址是给因特网上的每一台主机或路由器的每一个接口的唯一标识符。"),
            ]
            for kn in knowledge_items:
                await cur.execute(
                    """
                    INSERT INTO course_knowledge (course_id, chapter_id, section_id, title, content)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    kn
                )
            logger.info("Added knowledge items")

            await conn.commit()
            logger.info(f"Sample data added successfully! Course ID: {course_id}")
            logger.info("Please refresh the page and select course {course_id} to test.")

    except Exception as e:
        await conn.rollback()
        logger.error(f"Error: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    asyncio.run(add_sample_data())
