"""由 knowledge.json 组装 course_knowledge 行及扩展 JSON（入库 course_knowledge_detail）、元数据（course_knowledge_meta）。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from env.settings import get_settings


def _section_knowledge_points(sec_val: Any) -> list[dict[str, Any]]:
    """解析节下知识点列表（支持 v2 knowledge_points 或旧列表结构）。"""
    if isinstance(sec_val, dict):
        kps = sec_val.get("knowledge_points")
        if isinstance(kps, list):
            return [z for z in kps if isinstance(z, dict)]
        return [z for z in sec_val.values() if isinstance(z, dict) and "title" in z]
    if isinstance(sec_val, list):
        return [z for z in sec_val if isinstance(z, dict)]
    return []


def _section_version(sec_val: Any) -> str:
    if not isinstance(sec_val, dict):
        return ""
    v = sec_val.get("version")
    if v is None:
        return ""
    return str(v).strip()


def _section_extras_json(sec_val: Any) -> dict[str, Any]:
    """节对象中除 knowledge_points、version 外的键，写入 meta_json。"""
    if not isinstance(sec_val, dict):
        return {}
    skip = frozenset({"knowledge_points", "version"})
    return {k: v for k, v in sec_val.items() if k not in skip}


def _build_knowledge_rows_from_data(
    course_id: int, builder_data: dict[str, Any]
) -> list[dict[str, Any]]:
    datalist: list[dict[str, Any]] = []
    chapter_id = 1
    for book_key, chapters_list in builder_data.items():
        book_title = str(book_key or "")
        if not isinstance(chapters_list, list):
            continue
        for chapters_dict in chapters_list:
            if not isinstance(chapters_dict, dict):
                continue
            for chapter_key, sections in chapters_dict.items():
                chapter_title = str(chapter_key or "")
                if not isinstance(sections, dict):
                    continue
                section_id = 1
                for section_title, sec_val in sections.items():
                    section_title_s = str(section_title or "")
                    ver = _section_version(sec_val)
                    extras = _section_extras_json(sec_val)
                    for z in _section_knowledge_points(sec_val):
                        title = str(z.get("title") or "")
                        summary = str(z.get("summary") or "")
                        meta_json_obj: dict[str, Any] = {}
                        if extras:
                            meta_json_obj["sectionExtras"] = extras
                        datalist.append(
                            {
                                "course_id": course_id,
                                "chapter_id": chapter_id,
                                "section_id": section_id,
                                "title": title,
                                "content": summary,
                                "detail_json": json.dumps(z, ensure_ascii=False),
                                "meta": {
                                    "book_title": book_title[:512],
                                    "chapter_title": chapter_title[:512],
                                    "section_title": section_title_s[:512],
                                    "section_version": ver[:64] if ver else "",
                                    "meta_json": meta_json_obj,
                                },
                            }
                        )
                    section_id += 1
                chapter_id += 1
    return datalist


def build_knowledge_rows(
    course_id: int, pdf_path: str, out_dir: str | Path | None = None
) -> list[dict[str, Any]]:
    s = get_settings()
    out = Path(out_dir) if out_dir is not None else s.output_dir
    pdf_name = Path(pdf_path).resolve().stem
    knowledge_path = out / pdf_name / "auto" / "knowledge.json"
    with open(knowledge_path, encoding="utf-8") as json_file:
        builder_data = json.load(json_file)
    if not isinstance(builder_data, dict):
        return []
    return _build_knowledge_rows_from_data(course_id, builder_data)


def build_knowledge_rows_from_json_path(
    course_id: int, json_path: str | Path
) -> list[dict[str, Any]]:
    """从任意 knowledge.json 绝对路径构建入库行（须与课程大纲章/节顺序一致）。"""
    p = Path(json_path).expanduser().resolve()
    with open(p, encoding="utf-8") as f:
        builder_data = json.load(f)
    if not isinstance(builder_data, dict):
        return []
    return _build_knowledge_rows_from_data(course_id, builder_data)


def knowledge_data(course_id: int, path: str, outdir: str | Path | None = None) -> list[dict]:
    """兼容旧函数签名。"""
    return build_knowledge_rows(course_id, path, outdir)
