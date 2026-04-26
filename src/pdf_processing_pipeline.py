"""PDF → OCR → 目录 → 切片定位 → 分块 → 课程清单 的编排逻辑。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from agent.section_locator_agent import SectionLocatorAgent
from agent.title_structure_agent import TitleStructureAgent
from env.settings import AppSettings, get_settings
from security_logging.logger_factory import get_logger
from tool.chapter_insertion_mapper import ChapterInsertionMapper
from tool.local_course_manifest_builder import build_local_course_manifest
from tool.markdown_chunk_indexer import MarkdownChunkIndexer
from tool.pdf_mineru_ocr import ocr_from_pdf_to_txt
from until.timing import time_block

log = get_logger(__name__)

# 上传临时文件主名形如 upload_{courseId}_{hex}_书名...
_UPLOAD_STEM_PREFIX = re.compile(r"^upload_\d+_[0-9a-f]{8,}_", re.I)


def _find_reusable_output_stem(out: Path, upload_stem: str) -> str | None:
    """在 data/out 下找「书名后缀」相同且已有全书 .md 的目录（用于跳过 OCR 时复用 mineru 产物）。"""
    m = _UPLOAD_STEM_PREFIX.match(upload_stem)
    if not m:
        return None
    suffix = upload_stem[m.end() :]
    if not suffix:
        return None
    best_mtime: float = -1.0
    best_name: str | None = None
    for d in out.iterdir():
        if not d.is_dir() or d.name == upload_stem:
            continue
        if not d.name.endswith(suffix):
            continue
        md = d / "auto" / f"{d.name}.md"
        if not md.is_file():
            continue
        mt = d.stat().st_mtime
        if mt > best_mtime:
            best_mtime = mt
            best_name = d.name
    return best_name


def _effective_output_stem(pdf_path: str, s: AppSettings) -> str:
    """跳过 OCR 时：优先当前主名目录；否则按 upload_*_ 后书名匹配已有目录。"""
    out = Path(s.output_dir)
    pdf_stem = Path(pdf_path).resolve().stem
    if not s.pipeline_skip_ocr:
        return pdf_stem
    md_here = out / pdf_stem / "auto" / f"{pdf_stem}.md"
    if md_here.is_file():
        return pdf_stem
    reused = _find_reusable_output_stem(out, pdf_stem)
    if reused:
        log.info(
            "PIPELINE_SKIP_OCR：复用已有 output 目录主名 %r（上传临时主名 %r）",
            reused,
            pdf_stem,
        )
        return reused
    raise FileNotFoundError(
        f"PIPELINE_SKIP_OCR=1 但未找到全书 MD：{md_here}；"
        f"且无法按「upload_*_」后的书名后缀匹配到已有 data/out 子目录。"
        f"请关闭 PIPELINE_SKIP_OCR 先跑 mineru，或保证存在与本书同名的 output 目录。"
    )


def run_pdf_pipeline(
    pdf_path: str,
    *,
    embedding_model_path: str | Path | None = None,
    progress_callback: Callable[[str, float], None] | None = None,
) -> str:
    """跑完整流水线；返回用于 data/out 下子目录名的主名（可能与上传临时 PDF 主名不同）。"""
    s = get_settings()
    out = str(s.output_dir)
    pdf_stem = Path(pdf_path).resolve().stem
    effective_stem = _effective_output_stem(pdf_path, s)
    agent_path = str(Path(pdf_path).resolve().parent / f"{effective_stem}.pdf")
    book_auto = (Path(out) / effective_stem / "auto").resolve()
    log.info("开始 PDF 流水线，PDF=%s", pdf_path)
    log.info("产出根目录 SMART_EDU_OUTPUT_DIR=%s", Path(out).resolve())
    log.info("本书中间结果目录(绝对路径): %s", book_auto)
    if effective_stem != pdf_stem:
        log.info("output 主名 effective_stem=%s（上传文件主名=%s）", effective_stem, pdf_stem)

    book_md = book_auto / f"{effective_stem}.md"
    if s.pipeline_skip_ocr:
        if not book_md.is_file():
            raise FileNotFoundError(
                f"PIPELINE_SKIP_OCR=1 但复用目录下缺少全书 MD：{book_md}"
            )
        log.info("1. mineru OCR（跳过，已存在 %s）", book_md)
    else:
        log.info("1. mineru OCR")
        try:
            if progress_callback:
                progress_callback("ocr", 0.05)
            with time_block(log, "pipeline.ocr", extra=effective_stem):
                ocr_from_pdf_to_txt(pdf_path, output_dir=out)
        except Exception:
            log.exception("OCR 失败")
            raise
    if progress_callback:
        progress_callback("ocr", 0.1)

    log.info("2. 书名/章节结构抽取")
    try:
        with time_block(log, "pipeline.title", extra=effective_stem):
            TitleStructureAgent(path=agent_path).main()
    except Exception:
        log.exception("章节结构抽取失败")
        raise
    if progress_callback:
        progress_callback("title", 0.2)

    log.info(
        "3. 切片起点检索 use_llm=%s use_embedding=%s post_embed=%s post_rerank=%s post_llm=%s embed_path=%s",
        s.locator_use_llm,
        s.locator_use_embedding,
        s.locator_post_embed,
        s.locator_post_rerank,
        s.locator_post_llm,
        embedding_model_path or "(env 默认)",
    )
    try:
        with time_block(log, "pipeline.locate", extra=effective_stem):
            SectionLocatorAgent(
                path=agent_path, embedding_model_path=embedding_model_path
            ).main()
    except Exception:
        log.exception("切片定位失败")
        raise
    if progress_callback:
        progress_callback("locate", 0.4)

    log.info("4. Markdown 分块写入 md_file")
    try:
        with time_block(log, "pipeline.chunk", extra=effective_stem):
            MarkdownChunkIndexer(path=agent_path).build_chunk_files()
    except Exception:
        log.exception("分块失败")
        raise
    if progress_callback:
        progress_callback("chunk", 0.6)

    log.info("5. 章节 insertion 映射")
    try:
        with time_block(log, "pipeline.insertion", extra=effective_stem):
            ChapterInsertionMapper(path=agent_path).main()
    except Exception:
        log.exception("insertion 映射失败")
        raise
    if progress_callback:
        progress_callback("insertion", 0.8)

    log.info("6. local.json 课程清单")
    try:
        with time_block(log, "pipeline.manifest", extra=effective_stem):
            build_local_course_manifest(agent_path)
    except Exception:
        log.exception("local 清单失败")
        raise
    if progress_callback:
        progress_callback("manifest", 0.95)

    log.info("PDF 流水线完成，可检查: %s", book_auto)
    if progress_callback:
        progress_callback("done", 1.0)
    return effective_stem


def process(
    pdf_path: str,
    *,
    embedding_model_path: str | Path | None = None,
    progress_callback: Callable[[str, float], None] | None = None,
) -> str:
    """兼容旧函数名。"""
    return run_pdf_pipeline(
        pdf_path,
        embedding_model_path=embedding_model_path,
        progress_callback=progress_callback,
    )
