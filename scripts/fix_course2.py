"""把已经解析好的课程 2 数据写入数据库"""

import sys
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import asyncio
from db.mysql_repositories import (
    replace_course_outline_and_insert,
)
from src.chapter_rows_builder import build_chapter_rows
from src.section_rows_builder import build_section_rows
from src.knowledge_rows_builder import build_knowledge_rows


async def main():
    course_id = 2
    pdf_name = "upload_2_910e5d25830f468082245e44b3456c68_概率论与数理统计 (同济大学数学系) (z-library.sk, 1lib.sk, z-lib.sk)"

    print(f"正在处理课程 {course_id}...")

    # 构建数据
    print("1. 构建章节...")
    chapters = build_chapter_rows(course_id, str(PROJECT_ROOT / "data" / "out" / f"{pdf_name}.pdf"))
    print(f"   找到 {len(chapters)} 章")

    print("2. 构建节...")
    sections = build_section_rows(course_id, pdf_name)
    print(f"   找到 {len(sections)} 节")

    print("3. 构建知识点...")
    knowledge = build_knowledge_rows(course_id, str(PROJECT_ROOT / "data" / "out" / f"{pdf_name}.pdf"))
    print(f"   找到 {len(knowledge)} 知识点")

    # 写入数据库
    print("4. 写入数据库...")
    counts = await replace_course_outline_and_insert(
        course_id=course_id,
        section_rows=sections,
        chapter_rows=chapters,
        knowledge_rows=knowledge,
        pdf_source_path=pdf_name,
    )
    print(f"   写入完成: {counts}")

    print("\n✅ 完成！现在可以刷新知识图谱了。")


if __name__ == "__main__":
    asyncio.run(main())
