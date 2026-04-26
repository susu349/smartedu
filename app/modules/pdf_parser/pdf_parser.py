"""
PDF 解析分块模块 - 主类
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.core.config import get_settings

from .chunk_processor import MarkdownChunkProcessor, merge_small_chunks
from .mineru_wrapper import MinerUWrapper
from .models import Chunk, ChunkType, ChapterInfo, ParseResult, PDFParseError

logger = logging.getLogger(__name__)


class PDFParser:
    """PDF 解析主类 - 端到端处理"""

    def __init__(
        self,
        output_base_dir: Path | str | None = None,
        *,
        max_chunk_size: int = 1000,
        chunk_overlap: int = 100,
        mineru_timeout: int = 1800,
    ):
        """
        初始化 PDF 解析器

        Args:
            output_base_dir: 输出目录（默认从配置读取）
            max_chunk_size: 分块最大字符数
            chunk_overlap: 分块重叠字符数
            mineru_timeout: MinerU 超时时间（秒）
        """
        settings = get_settings()
        if output_base_dir is None:
            self.output_base_dir = settings.DATA_DIR / "out"
        else:
            self.output_base_dir = Path(output_base_dir)

        self.output_base_dir.mkdir(parents=True, exist_ok=True)

        self.chunk_processor = MarkdownChunkProcessor(
            max_chunk_size=max_chunk_size,
            chunk_overlap=chunk_overlap,
        )
        self.mineru_wrapper = MinerUWrapper(
            log_dir=self.output_base_dir / "logs",
        )
        self.mineru_timeout = mineru_timeout

    def parse(
        self,
        pdf_path: Path | str,
        *,
        skip_ocr: bool = False,
        progress_callback: Callable[[str, float], None] | None = None,
        course_id: int | None = None,
    ) -> ParseResult:
        """
        端到端解析 PDF

        Args:
            pdf_path: PDF 文件路径
            skip_ocr: 是否跳过 OCR（使用已有输出）
            progress_callback: 进度回调 (stage, progress: 0-1)
            course_id: 可选课程 ID，用于生成输出目录名

        Returns:
            解析结果
        """
        pdf_path = Path(pdf_path)
        result = ParseResult(
            pdf_path=pdf_path,
            output_dir=self.output_base_dir,
            parse_start_time=datetime.now(),
        )

        if not pdf_path.exists():
            result.error_message = f"PDF 文件不存在: {pdf_path}"
            result.parse_end_time = datetime.now()
            return result

        try:
            # 确定输出目录名
            stem = pdf_path.stem
            if course_id:
                stem = f"upload_{course_id}_{stem}"
            output_stem = stem
            output_dir = self.output_base_dir / output_stem
            result.output_dir = output_dir
            output_dir.mkdir(parents=True, exist_ok=True)

            logger.info(f"解析 PDF: {pdf_path} -> {output_dir}")

            # 步骤 1: 使用 MinerU 解析
            if skip_ocr:
                logger.info("跳过 OCR，使用已有输出")
                if progress_callback:
                    progress_callback("skip_ocr", 0.1)
                mineru_output_dir = self.output_base_dir / stem
            else:
                if progress_callback:
                    progress_callback("mineru", 0.05)
                mineru_output_dir = self.mineru_wrapper.parse(
                    pdf_path,
                    self.output_base_dir,
                    progress_callback=progress_callback,
                    timeout=self.mineru_timeout,
                    retry_on_failure=True,
                )

            if progress_callback:
                progress_callback("mineru_done", 0.5)

            # 定位 Markdown 文件
            md_file = mineru_output_dir / "auto" / f"{mineru_output_dir.name}.md"
            if not md_file.exists():
                # 尝试寻找任何 markdown
                candidates = list(mineru_output_dir.rglob("*.md"))
                if candidates:
                    md_file = candidates[0]
                else:
                    raise PDFParseError(f"未找到解析后的 Markdown 文件: {mineru_output_dir}")

            result.markdown_path = md_file

            # 步骤 2: 分块处理
            logger.info("开始分块处理")
            if progress_callback:
                progress_callback("chunking", 0.55)

            chunks, chapters = self.chunk_processor.process(md_file)

            result.chapters = chapters
            result.chunks = merge_small_chunks(chunks)
            result.total_chunks = len(result.chunks)

            # 统计
            result.total_pages = self._estimate_page_count(chapters)

            if progress_callback:
                progress_callback("chunking_done", 0.85)

            # 步骤 3: 保存结果
            logger.info("保存解析结果")
            self._save_results(result, output_dir)

            result.success = True
            if progress_callback:
                progress_callback("done", 1.0)

            logger.info(f"PDF 解析完成: {len(chunks)} 个分块, {len(chapters)} 个章节")

        except PDFParseError:
            raise
        except Exception as e:
            logger.exception("解析过程异常")
            result.success = False
            result.error_message = str(e)

        result.parse_end_time = datetime.now()
        return result

    def _save_results(self, result: ParseResult, output_dir: Path) -> None:
        """保存结果"""
        # 保存摘要
        result.save_summary(output_dir / "parse_summary.json")

        # 保存分块 JSONL
        chunks_file = output_dir / "chunks.jsonl"
        with open(chunks_file, "w", encoding="utf-8") as f:
            for chunk in result.chunks:
                f.write(json.dumps(chunk.to_dict(), ensure_ascii=False))
                f.write("\n")

        # 保存章节树
        chapters_file = output_dir / "chapters.json"
        with open(chapters_file, "w", encoding="utf-8") as f:
            json.dump([c.to_dict() for c in result.chapters], f, ensure_ascii=False, indent=2)

    def _estimate_page_count(self, chapters: list[ChapterInfo]) -> int:
        """估算页数"""
        max_page = 0
        def traverse(cs: list[ChapterInfo]) -> None:
            nonlocal max_page
            for c in cs:
                if c.page_num and c.page_num > max_page:
                    max_page = c.page_num
                traverse(c.children)
        traverse(chapters)
        return max(max_page, 1)

    def load_result(self, output_dir: Path | str) -> ParseResult | None:
        """从已有的输出目录加载结果"""
        output_dir = Path(output_dir)
        summary_file = output_dir / "parse_summary.json"
        if not summary_file.exists():
            return None
        with open(summary_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 重建对象
        result = ParseResult(
            pdf_path=Path(data.get("pdf_path", "")),
            output_dir=output_dir,
            success=data.get("success", False),
            error_message=data.get("error_message"),
            total_pages=data.get("total_pages", 0),
            total_chunks=data.get("total_chunks", 0),
        )
        # 加载分块
        chunks_file = output_dir / "chunks.jsonl"
        if chunks_file.exists():
            with open(chunks_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    chunk_data = json.loads(line)
                    result.chunks.append(Chunk.from_dict(chunk_data))
        return result


# 便捷函数
def parse_pdf(
    pdf_path: Path | str,
    output_dir: Path | str | None = None,
    progress_callback: Callable[[str, float], None] | None = None,
    course_id: int | None = None,
) -> ParseResult:
    """解析 PDF 的便捷函数"""
    parser = PDFParser(output_base_dir=output_dir)
    return parser.parse(pdf_path, progress_callback=progress_callback, course_id=course_id)
