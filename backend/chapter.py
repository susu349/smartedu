"""兼容旧 import：组装行 + DB 写入。"""

import asyncio

from db.mysql_repositories import batch_insert_chapters
from src.chapter_rows_builder import build_chapter_rows, chapter_data

__all__ = ["chapter_data", "build_chapter_rows", "batch_insert_chapters"]

if __name__ == "__main__":

    async def _main():
        path = "1773231040576_数控加工技术 (周丹) (Z-Library).pdf"
        data = chapter_data(course_id=20, path=path)
        await batch_insert_chapters(data)

    asyncio.run(_main())
