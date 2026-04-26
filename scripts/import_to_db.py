#!/usr/bin/env python3
"""
把已解析好的 PDF 结果导入数据库（跳过 MinerU）
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import logging
import asyncio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def import_to_db(parse_output_dir: str):
    """导入到数据库"""
    from app.modules.pdf_parser import PDFParser
    from db.mysql_repositories import (
        replace_course_outline_and_insert,
        insert_course_row,
    )

    # 1. 加载解析结果
    parser = PDFParser()
    result = parser.load_result(parse_output_dir)
    if not result:
        logger.error("❌ 未找到解析结果")
        return

    logger.info(f"✅ 加载解析结果: {result.total_chunks} 个分块, {len(result.chapters)} 个章节")

    # 2. 创建课程
    course_name = Path(parse_output_dir).name.replace("upload_", "").replace("smartedu_full_", "")[:100]
    course_id = await insert_course_row(
        teacher_id=0,
        course_name=course_name,
        description="",
        objectives="",
        requirements="",
        cover_url="",
    )
    logger.info(f"✅ 创建课程: ID={course_id}")

    # 3. 转换格式
    # 需要把新的 ParseResult 转换成旧的 section/chapter/knowledge 行
    # 先看看旧的格式... 这里先用简单版本：
    logger.info("📝 正在转换数据格式...")

    section_rows = []
    chapter_rows = []

    for idx, chapter in enumerate(result.chapters):
        chapter_rows.append({
            "course_id": course_id,
            "chapter_id": idx + 1,
            "title": chapter.title,
            "sort_order": idx + 1,
        })

    # 创建一个简单的节
    section_rows.append({
        "course_id": course_id,
        "chapter_id": 1,
        "section_id": 1,
        "title": "全文",
        "video_path": None,
        "file_path": str(result.markdown_path) if result.markdown_path else None,
        "sort_order": 1,
    })

    # 4. 入库
    logger.info("💾 正在入库...")
    counts = await replace_course_outline_and_insert(
        course_id=course_id,
        section_rows=section_rows,
        chapter_rows=chapter_rows,
        knowledge_rows=[],
        pdf_source_path=parse_output_dir,
    )

    logger.info(f"✅ 入库成功!")
    logger.info(f"   课程ID: {course_id}")
    logger.info(f"   章节数: {counts.get('chapters', 0)}")
    logger.info(f"   节数: {counts.get('sections', 0)}")
    logger.info(f"   知识点: {counts.get('knowledge', 0)}")
    logger.info("")
    logger.info(f"现在访问知识图谱页面，选择课程 ID {course_id} 即可！")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python import_to_db.py <parse_output_dir>")
        print("示例: python import_to_db.py '/home/su/桌面/123/data/out/教材《概率论与数理统计》焦勇，刘源远【2024】'")
        sys.exit(1)

    asyncio.run(import_to_db(sys.argv[1]))
