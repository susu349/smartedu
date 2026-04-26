#!/usr/bin/env python3
"""
查看数据库数据
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import asyncio
import asyncmy
from app.core.config import get_settings


async def check_db():
    """检查数据库"""
    settings = get_settings()

    print("=" * 60)
    print("数据库连接信息")
    print("=" * 60)
    print(f"Host: {settings.MYSQL_HOST}")
    print(f"Port: {settings.MYSQL_PORT}")
    print(f"User: {settings.MYSQL_USER}")
    print(f"Database: {settings.MYSQL_DATABASE}")
    print()

    conn = await asyncmy.connect(
        host=settings.MYSQL_HOST,
        port=settings.MYSQL_PORT,
        user=settings.MYSQL_USER,
        password=settings.MYSQL_PASSWORD,
        database=settings.MYSQL_DATABASE,
    )

    try:
        async with conn.cursor() as cur:
            print("=" * 60)
            print("1. 课程列表 (courses)")
            print("=" * 60)
            await cur.execute("SELECT * FROM courses")
            courses = await cur.fetchall()
            if courses:
                for c in courses:
                    print(f"  ID: {c[0]}, 名称: {c[2]}, 创建时间: {c[9]}")
            else:
                print("  (空)")
            print()

            print("=" * 60)
            print("2. 章节列表 (course_chapters)")
            print("=" * 60)
            await cur.execute("SELECT * FROM course_chapters ORDER BY course_id, chapter_id")
            chapters = await cur.fetchall()
            if chapters:
                for ch in chapters:
                    print(f"  课程ID: {ch[0]}, 章ID: {ch[1]}, 标题: {ch[2]}")
            else:
                print("  (空)")
            print()

            print("=" * 60)
            print("3. 节列表 (course_sections) - 前10条")
            print("=" * 60)
            await cur.execute("SELECT * FROM course_sections ORDER BY course_id, chapter_id, section_id LIMIT 10")
            sections = await cur.fetchall()
            if sections:
                for s in sections:
                    print(f"  课程ID: {s[0]}, 章ID: {s[1]}, 节ID: {s[2]}, 标题: {s[3]}")
            else:
                print("  (空)")
            print()

            print("=" * 60)
            print("4. 知识点数量 (course_knowledge)")
            print("=" * 60)
            await cur.execute("SELECT course_id, COUNT(*) as cnt FROM course_knowledge GROUP BY course_id")
            counts = await cur.fetchall()
            if counts:
                for c in counts:
                    print(f"  课程ID: {c[0]}, 知识点: {c[1]}")
            else:
                print("  (空)")

    finally:
        conn.close()


if __name__ == "__main__":
    asyncio.run(check_db())
