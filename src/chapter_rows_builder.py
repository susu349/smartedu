"""由 local.json 组装 course_chapters 行。"""

from __future__ import annotations

import json
from pathlib import Path

from env.settings import get_settings
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


def build_chapter_rows(
    course_id: int, pdf_path: str, out_dir: str | Path | None = None
) -> list[dict]:
    s = get_settings()
    out = Path(out_dir) if out_dir is not None else s.output_dir
    pdf_name = Path(pdf_path).resolve().stem
    title_path = out / pdf_name / "auto" / "local.json"
    with open(title_path, encoding="utf-8") as json_file:
        builder_data = json.load(json_file)
    datalist: list[dict] = []
    chapter_id = 1
    for data_key in builder_data:
        chapters_list = builder_data.get(data_key, {})
        for chapters_dict in chapters_list:
            for chapter_key in chapters_dict:
                try:
                    datalist.append(
                        {
                            "course_id": course_id,
                            "chapter_id": chapter_id,
                            "sort_order": chapter_id,
                            "title": chapter_key,
                        }
                    )
                except Exception:
                    log.warning("跳过异常章节键: %s", chapter_key)
                chapter_id += 1
    return datalist


def chapter_data(course_id: int, path: str, outdir: str | Path | None = None) -> list[dict]:
    """兼容旧函数签名。"""
    return build_chapter_rows(course_id, path, outdir)
