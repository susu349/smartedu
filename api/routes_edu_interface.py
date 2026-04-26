"""
按「接口.md」形状提供：PDF 解析入库、课程创建、大纲查询（章/节/知识点）。
仅操作 pipeline 相关表：courses / course_chapters / course_sections / course_knowledge
（含 course_knowledge_detail、course_knowledge_meta）。
"""

from __future__ import annotations

import asyncio
import json
import mimetypes
import os
import re
import tempfile
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse

from db.ensure_pipeline_tables import ensure_pipeline_tables
from db.mysql_repositories import (
    _fetchone_course_tuple,
    ensure_course_row_with_id,
    fetch_course_row,
    fetch_outline_chapters,
    fetch_outline_knowledge,
    fetch_outline_sections,
    fetch_section_file_path,
    insert_course_row,
    list_courses_brief,
    replace_course_knowledge_only,
    replace_course_outline_and_insert,
)
from src.outdir_naming import (
    course_name_hint_from_knowledge_json_path,
    upload_course_id_from_knowledge_json_path,
)
from model.schemas import SyncKnowledgeJsonBody, TeacherCourseCreateBody, UploadPdfJsonBody
from security_logging.logger_factory import get_logger

log = get_logger(__name__)

router = APIRouter(tags=["edu_interface"])


def _ok(data=None, message: str = "") -> dict:
    return {"code": 0, "message": message, "data": data}


def _err(message: str, code: int = 1, data=None) -> dict:
    return {"code": code, "message": message, "data": data}


def _sync_pipeline_to_rows(pdf_abs: str, course_id: int) -> tuple[list[dict], list[dict], list[dict], str]:
    """
    上传 PDF 的完整链路（与单独跑 pipeline 脚本一致）：
    run_pdf_pipeline → build_knowledge_json → section/chapter/knowledge 行入库。
    依赖在函数内延迟导入；服务启动时不会加载，故「能起服务」不等于「本机已装齐 OCR/LLM/向量」等依赖。
    """
    from src.chapter_rows_builder import build_chapter_rows
    from src.knowledge_json_builder import build_knowledge_json
    from src.knowledge_rows_builder import build_knowledge_rows
    from src.pdf_processing_pipeline import run_pdf_pipeline
    from src.section_rows_builder import build_section_rows

    pdf_name = run_pdf_pipeline(pdf_abs)
    path_stub = str(Path(pdf_abs).resolve().parent / f"{pdf_name}.pdf")
    build_knowledge_json(path_stub)
    sections = build_section_rows(course_id, pdf_name)
    chapters = build_chapter_rows(course_id, path_stub)
    knowledge = build_knowledge_rows(course_id, path_stub)
    return sections, chapters, knowledge, pdf_name


def _download_pdf_to_temp(url: str) -> str:
    fd, path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    try:
        urllib.request.urlretrieve(url, path)
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return path


async def _require_course(course_id: int) -> dict | None:
    await ensure_pipeline_tables()
    row = await _fetchone_course_tuple(course_id)
    if not row:
        return None
    return row


@router.post("/teacher/courses")
async def teacher_create_course(body: TeacherCourseCreateBody) -> dict:
    await ensure_pipeline_tables()
    try:
        new_id = await insert_course_row(
            teacher_id=body.teacherId if body.teacherId else None,
            course_name=body.courseName,
            description=body.description,
            objectives=body.objectives,
            requirements=body.requirements,
            cover_url=body.coverUrl,
        )
    except Exception as e:
        log.exception("创建课程失败")
        return _err(f"创建课程失败：{e}")
    return _ok(data=str(new_id), message="ok")


@router.get("/teacher/courses/list")
async def teacher_courses_list() -> dict:
    await ensure_pipeline_tables()
    try:
        return _ok(data=await list_courses_brief(), message="ok")
    except Exception as e:
        log.exception("课程列表失败")
        return _err(f"课程列表失败：{e}")


def _register_duplicate_get(path_stu: str, path_teacher: str, handler):
    router.add_api_route(path_stu, handler, methods=["GET"])
    router.add_api_route(path_teacher, handler, methods=["GET"])


async def _outline_chapters_handler(course_id: int) -> dict:
    if not await _require_course(course_id):
        return _err("课程不存在")
    data = await fetch_outline_chapters(course_id)
    return _ok(data=data)


async def _outline_sections_handler(course_id: int) -> dict:
    if not await _require_course(course_id):
        return _err("课程不存在")
    data = await fetch_outline_sections(course_id)
    return _ok(data=data)


async def _outline_knowledge_handler(course_id: int) -> dict:
    if not await _require_course(course_id):
        return _err("课程不存在")
    data = await fetch_outline_knowledge(course_id)
    return _ok(data=data)


def _require_knowledge_json_under_output(path_str: str) -> Path:
    """解析 knowledge.json 路径，且必须在 output_dir 下。"""
    from env.settings import get_settings

    root = get_settings().output_dir.resolve()
    p = Path(path_str).expanduser()
    try:
        p = p.resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"路径无效：{e}") from e
    try:
        p.relative_to(root)
    except ValueError:
        raise PermissionError("knowledge.json 须在配置的输出目录（SMART_EDU_OUTPUT_DIR）内") from None
    if p.name != "knowledge.json":
        raise ValueError("文件须命名为 knowledge.json")
    if not p.is_file():
        raise FileNotFoundError(str(p))
    return p


def _read_chunk_markdown_under_output(file_path: str) -> str:
    """仅允许读取 output_dir 下的文件，防止路径穿越。"""
    from env.settings import get_settings

    out_root = get_settings().output_dir.resolve()
    p = Path(file_path).expanduser()
    try:
        p = p.resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"路径无效：{e}") from e
    try:
        p.relative_to(out_root)
    except ValueError:
        raise PermissionError("切片文件必须在配置的输出目录内") from None
    if not p.is_file():
        raise FileNotFoundError(str(p))
    return p.read_text(encoding="utf-8", errors="replace")


_MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(\s*([^)]+?)\s*\)")


def _md_image_url_part(raw_inner: str) -> str:
    """提取 ![](url "title") 中的 url。"""
    s = raw_inner.strip()
    for i, c in enumerate(s):
        if c in " \t" and i + 1 < len(s) and s[i + 1] in "\"'":
            return s[:i].strip()
    return s


def _api_course_prefix(request: Request) -> str:
    p = request.url.path or ""
    if "/teacher/courses/" in p:
        return "/teacher"
    return "/stu"


def _rewrite_slice_markdown_assets(
    markdown: str, request: Request, course_id: int, chapter_id: int, section_id: int
) -> str:
    """将切片内相对路径图片改为可经 API 拉取的绝对路径。"""
    prefix = _api_course_prefix(request)
    base = (
        f"{prefix}/courses/{course_id}/outline/section-asset"
        f"?chapterId={chapter_id}&sectionId={section_id}&rel="
    )

    def repl(m: re.Match) -> str:
        alt, inner = m.group(1), m.group(2)
        url = _md_image_url_part(inner)
        if not url or url.startswith(("/", "data:", "blob:")):
            return m.group(0)
        low = url.lower()
        if low.startswith("http://") or low.startswith("https://"):
            return m.group(0)
        enc = quote(url.replace("\\", "/"), safe="")
        return f"![{alt}]({base}{enc})"

    return _MD_IMG_RE.sub(repl, markdown)


def _safe_asset_path_relative_to_md(md_file: str, rel: str) -> Path:
    """rel 相对 .md 所在目录，结果须在 output_dir 下。

    常见目录布局：切片在 ``auto/md_file/*.md``，图片在同级 ``auto/images/``，
    而 Markdown 仍写作 ``images/xxx.jpg``（相对 md 目录）。此时 ``md_file/images/``
    不存在，需回退到 ``auto/images/xxx.jpg``。
    """
    from env.settings import get_settings

    if not rel or rel.strip().startswith(("/", "\\")):
        raise ValueError("资源相对路径无效")
    norm = rel.replace("\\", "/")
    parts = Path(norm).parts
    if ".." in parts:
        raise ValueError("资源路径非法")
    out_root = get_settings().output_dir.resolve()
    md_p = Path(md_file).expanduser()
    try:
        md_p = md_p.resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"路径无效：{e}") from e
    try:
        md_p.relative_to(out_root)
    except ValueError:
        raise PermissionError("切片文件必须在配置的输出目录内") from None

    def _under_out(p: Path) -> Path:
        try:
            return p.resolve()
        except (OSError, RuntimeError) as e:
            raise ValueError(f"路径无效：{e}") from e

    base = md_p.parent
    target = _under_out(base.joinpath(*parts))
    try:
        target.relative_to(out_root)
    except ValueError:
        raise PermissionError("资源必须在配置的输出目录内") from None

    if target.is_file():
        return target

    # auto/md_file/x.md + images/y.jpg → auto/images/y.jpg
    if parts and parts[0] == "images":
        alt = _under_out(base.parent.joinpath(*parts))
        try:
            alt.relative_to(out_root)
        except ValueError:
            pass
        else:
            if alt.is_file():
                return alt

    return target


async def _section_md_handler(
    course_id: int,
    request: Request,
    chapter_id: int = Query(..., alias="chapterId", description="章 id"),
    section_id: int = Query(..., alias="sectionId", description="节 id"),
) -> dict:
    if not await _require_course(course_id):
        return _err("课程不存在")
    raw = await fetch_section_file_path(course_id, chapter_id, section_id)
    if not raw:
        return _err("该节未关联切片文件")
    try:
        text = await asyncio.to_thread(_read_chunk_markdown_under_output, raw)
    except PermissionError as e:
        return _err(str(e))
    except FileNotFoundError:
        return _err("切片文件不存在或已被移动")
    except ValueError as e:
        return _err(str(e))
    except Exception as e:
        log.exception("读取切片失败")
        return _err(f"读取切片失败：{e}")
    text = _rewrite_slice_markdown_assets(text, request, course_id, chapter_id, section_id)
    return _ok(data={"markdown": text})


async def _section_asset_handler(
    course_id: int,
    chapter_id: int = Query(..., alias="chapterId"),
    section_id: int = Query(..., alias="sectionId"),
    rel: str = Query(..., description="相对切片 .md 所在目录的路径，如 images/a.jpg"),
) -> FileResponse:
    if not await _require_course(course_id):
        raise HTTPException(status_code=404, detail="课程不存在")
    raw = await fetch_section_file_path(course_id, chapter_id, section_id)
    if not raw:
        raise HTTPException(status_code=404, detail="该节未关联切片文件")
    try:
        target = await asyncio.to_thread(_safe_asset_path_relative_to_md, raw, rel)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not target.is_file():
        raise HTTPException(status_code=404, detail="资源不存在")
    media_type, _ = mimetypes.guess_type(target.name)
    return FileResponse(
        path=str(target),
        media_type=media_type or "application/octet-stream",
        filename=target.name,
    )


_register_duplicate_get(
    "/stu/courses/{course_id}/outline/chapters",
    "/teacher/courses/{course_id}/outline/chapters",
    _outline_chapters_handler,
)
_register_duplicate_get(
    "/stu/courses/{course_id}/outline/sections",
    "/teacher/courses/{course_id}/outline/sections",
    _outline_sections_handler,
)
_register_duplicate_get(
    "/stu/courses/{course_id}/outline/knowledge",
    "/teacher/courses/{course_id}/outline/knowledge",
    _outline_knowledge_handler,
)
_register_duplicate_get(
    "/stu/courses/{course_id}/outline/section-md",
    "/teacher/courses/{course_id}/outline/section-md",
    _section_md_handler,
)
_register_duplicate_get(
    "/stu/courses/{course_id}/outline/section-asset",
    "/teacher/courses/{course_id}/outline/section-asset",
    _section_asset_handler,
)


@router.post("/teacher/courses/{course_id}/sync-knowledge-json")
async def teacher_sync_knowledge_json(course_id: int, body: SyncKnowledgeJsonBody) -> dict:
    """
    仅从磁盘 knowledge.json 重载本课程的「知识点 + detail + 元数据表」。
    不修改章/节；章/节顺序须与该 json 的遍历顺序一致（通常与当初 PDF 解析一致）。
    若 courses 中尚无该 course_id，可根据 upload_{id}_ 目录名推断课程名并自动建课，或由 body.courseName 指定。
    """
    await ensure_pipeline_tables()
    try:
        p = await asyncio.to_thread(_require_knowledge_json_under_output, body.knowledgeJsonPath)
    except PermissionError as e:
        return _err(str(e))
    except ValueError as e:
        return _err(str(e))
    except FileNotFoundError as e:
        return _err(str(e))

    u_id = upload_course_id_from_knowledge_json_path(p)
    if u_id is not None and u_id != course_id:
        return _err(
            f"knowledge.json 所在目录为 upload_{u_id}_，与 URL 中的课程 id {course_id} 不一致"
        )

    if not await _require_course(course_id):
        name = (body.courseName or "").strip() or course_name_hint_from_knowledge_json_path(p)
        if not name:
            return _err(
                "课程不存在：请先 POST /teacher/courses 创建，或在请求体填写 courseName，"
                "或使用 upload_{课程id}_ 命名的输出目录"
            )
        tid = body.teacherId if body.teacherId else None
        await ensure_course_row_with_id(course_id, name, teacher_id=tid)

    from src.knowledge_rows_builder import build_knowledge_rows_from_json_path

    try:
        rows = await asyncio.to_thread(build_knowledge_rows_from_json_path, course_id, p)
    except Exception as e:
        log.exception("读取 knowledge.json 失败")
        return _err(f"读取 knowledge.json 失败：{e}")
    if not rows:
        return _err("knowledge.json 无有效知识点或结构不正确")
    try:
        counts = await replace_course_knowledge_only(course_id, rows)
    except Exception as e:
        log.exception("同步知识点入库失败 course_id=%s", course_id)
        return _err(f"同步失败：{e}")
    return _ok(data=counts, message="ok")


@router.get("/teacher/courses/{course_id}/details")
async def teacher_course_details(course_id: int) -> dict:
    if not await _require_course(course_id):
        return _err("课程不存在")
    data = await fetch_course_row(course_id)
    return _ok(data=data)


@router.post("/upload/{course_id}")
async def upload_pdf_parse(course_id: int, request: Request) -> dict:
    """
    接口文档：POST /upload/{courseId}
    - multipart/form-data：字段 file（二进制）或 filePath（服务器路径字符串）
    - application/json：{ "filePath": "..." } 或 { "pdfUrl": "https://..." }
    """
    if not await _require_course(course_id):
        return _err("课程不存在，请先 POST /teacher/courses 创建课程")

    ct = (request.headers.get("content-type") or "").lower()
    pdf_abs: str | None = None
    cleanup: list[str] = []
    source_label = ""

    try:
        if "application/json" in ct:
            raw = await request.json()
            body = UploadPdfJsonBody.model_validate(raw)
            url = (body.pdfUrl or "").strip()
            fp = (body.filePath or "").strip()
            if url:
                try:
                    pdf_abs = await asyncio.to_thread(_download_pdf_to_temp, url)
                    cleanup.append(pdf_abs)
                    source_label = url[:2048]
                except Exception as e:
                    return _err(f"下载 PDF 失败：{e}")
            elif fp:
                p = Path(fp).expanduser()
                try:
                    p = p.resolve()
                except Exception:
                    return _err("filePath 无效")
                if not p.is_file():
                    return _err(f"文件不存在：{p}")
                if p.suffix.lower() != ".pdf":
                    return _err("仅支持 .pdf")
                pdf_abs = str(p)
                source_label = pdf_abs
            else:
                return _err("JSON 请提供 filePath 或 pdfUrl")
        else:
            form = await request.form()
            up = form.get("file")
            if up is not None and hasattr(up, "read"):
                raw_bytes = await up.read()
                if not raw_bytes:
                    return _err("空文件")
                name = getattr(up, "filename", None) or "upload.pdf"
                dest = (
                    Path(tempfile.gettempdir())
                    / f"upload_{course_id}_{uuid.uuid4().hex}_{name}"
                )
                dest.write_bytes(raw_bytes)
                pdf_abs = str(dest)
                cleanup.append(pdf_abs)
                source_label = str(name)[:2048]
            else:
                fp_field = form.get("filePath")
                if fp_field is not None and str(fp_field).strip():
                    p = Path(str(fp_field).strip()).expanduser().resolve()
                    if not p.is_file():
                        return _err(f"文件不存在：{p}")
                    if p.suffix.lower() != ".pdf":
                        return _err("仅支持 .pdf")
                    pdf_abs = str(p)
                    source_label = pdf_abs
                else:
                    return _err("请提供 multipart 字段 file 或 filePath")

        assert pdf_abs is not None

        sections, chapters, knowledge, pdf_name = await asyncio.to_thread(
            _sync_pipeline_to_rows, pdf_abs, course_id
        )
        counts = await replace_course_outline_and_insert(
            course_id=course_id,
            section_rows=sections,
            chapter_rows=chapters,
            knowledge_rows=knowledge,
            pdf_source_path=source_label or pdf_abs,
        )
        payload = json.dumps(
            {"pdfStem": pdf_name, **counts}, ensure_ascii=False
        )
        return _ok(data=payload, message="ok")
    except Exception as e:
        log.exception("PDF pipeline 入库失败 course_id=%s", course_id)
        return _err(f"解析或入库失败：{e}")
    finally:
        for p in cleanup:
            try:
                if os.path.isfile(p):
                    os.unlink(p)
            except OSError:
                pass
