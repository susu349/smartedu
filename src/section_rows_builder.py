"""由 local.json 组装写入 course_sections 的行数据。"""

from __future__ import annotations

import json
import time
from pathlib import Path

from env.settings import get_settings
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


def build_section_rows(
    course_id: int, pdf_name: str, out_dir: str | Path | None = None, max_wait_sec: int = 10
) -> list[dict]:
    s = get_settings()
    out = Path(out_dir) if out_dir is not None else s.output_dir
    local_path = out / pdf_name / "auto" / "local.json"

    waited = 0
    while not local_path.exists() and waited < max_wait_sec:
        log.info("等待 local.json: %s (%s/%ss)", local_path, waited, max_wait_sec)
        time.sleep(1)
        waited += 1

    if not local_path.exists():
        raise FileNotFoundError(f"未找到 local.json：{local_path}")

    with open(local_path, "r", encoding="utf-8") as f:
        builder_data = json.load(f)

    datalist: list[dict] = []
    chapter_id = 1
    for data_key in builder_data:
        log.debug("book key: %s", data_key)
        chapters_list = builder_data.get(data_key, {})
        for chapters_dict in chapters_list:
            for chapter_key in chapters_dict:
                sections = chapters_dict.get(chapter_key, {})
                section_id = 1
                for section_title, file_path in sections.items():
                    datalist.append(
                        {
                            "course_id": course_id,
                            "chapter_id": chapter_id,
                            "section_id": section_id,
                            "title": section_title,
                            "video_path": None,
                            "file_path": file_path,
                            "sort_order": section_id,
                        }
                    )
                    section_id += 1
                chapter_id += 1
    return datalist


def build_list_data(course_id: int, pdf_name: str, out_dir: str | Path | None = None) -> list[dict]:
    """兼容旧函数名。"""
    return build_section_rows(course_id, pdf_name, out_dir)
