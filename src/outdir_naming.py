"""从 pipeline 输出目录名解析课程展示名、upload_* 中的课程 id。"""

from __future__ import annotations

import re
from pathlib import Path

_UPLOAD_BOOK = re.compile(r"^upload_\d+_(?:[a-f0-9]{32}_)?(.+)$", re.I)
_UPLOAD_ID = re.compile(r"^upload_(\d+)_", re.I)


def course_name_hint_from_knowledge_json_path(path: Path) -> str:
    book_dir = path.parent.parent.name
    m = _UPLOAD_BOOK.match(book_dir)
    if m:
        return (m.group(1) or "").strip()
    return (book_dir or "").strip()


def upload_course_id_from_knowledge_json_path(path: Path) -> int | None:
    m = _UPLOAD_ID.match(path.parent.parent.name)
    return int(m.group(1)) if m else None
