#!/usr/bin/env python3
"""将磁盘 knowledge.json 写入 MySQL（course_knowledge + detail + meta），不修改章/节表。"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


async def _main() -> None:
    from db.ensure_pipeline_tables import ensure_pipeline_tables
    from db.mysql_repositories import replace_course_knowledge_only, _fetchone_course_tuple
    from env.settings import get_settings
    from src.knowledge_rows_builder import build_knowledge_rows_from_json_path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-id", type=int, required=True)
    parser.add_argument(
        "--json",
        type=Path,
        required=True,
        help="knowledge.json 绝对路径（须在 output_dir 内）",
    )
    parser.add_argument(
        "--course-name",
        default="",
        help="若 courses 中尚无该 course_id，则以此名称自动建课（默认可从 upload_* 目录推断）",
    )
    args = parser.parse_args()

    root = get_settings().output_dir.resolve()
    jp = args.json.expanduser().resolve()
    jp.relative_to(root)
    if jp.name != "knowledge.json":
        raise SystemExit("须指向名为 knowledge.json 的文件")
    if not jp.is_file():
        raise SystemExit(f"文件不存在：{jp}")

    await ensure_pipeline_tables()
    from db.mysql_repositories import ensure_course_row_with_id
    from src.outdir_naming import course_name_hint_from_knowledge_json_path

    row = await _fetchone_course_tuple(args.course_id)
    if not row:
        name = (args.course_name or "").strip() or course_name_hint_from_knowledge_json_path(jp)
        if not name:
            raise SystemExit(
                f"课程不存在：course_id={args.course_id}，请补 --course-name 或使用 upload_{{id}}_ 输出目录"
            )
        await ensure_course_row_with_id(args.course_id, name)

    rows = build_knowledge_rows_from_json_path(args.course_id, jp)
    if not rows:
        raise SystemExit("knowledge.json 无有效知识点或结构不正确")

    counts = await replace_course_knowledge_only(args.course_id, rows)
    print(counts)


if __name__ == "__main__":
    asyncio.run(_main())
