"""
PDF 解析分块模块 - 分块处理
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any

from .models import Chunk, ChunkType, ChapterInfo

logger = logging.getLogger(__name__)


# 标题匹配正则
HEADING_PATTERNS = [
    # 第X章/节
    re.compile(r"^\s*(第\s*[0-9一二三四五六七八九十百]+[章节节节]\s*.+)\s*$"),
    # X.X 标题
    re.compile(r"^\s*([0-9]+\.[0-9]+(?:\.[0-9]+)*\s*.+)\s*$"),
    # X.X.X 标题
    re.compile(r"^\s*([0-9]+\.[0-9]+(?:\.[0-9]+)*\s*.+)\s*$"),
]


class MarkdownChunkProcessor:
    """Markdown 分块处理器"""

    def __init__(
        self,
        max_chunk_size: int = 1000,
        chunk_overlap: int = 100,
    ):
        """
        初始化分块处理器

        Args:
            max_chunk_size: 每个分块的最大字符数
            chunk_overlap: 分块重叠字符数
        """
        self.max_chunk_size = max_chunk_size
        self.chunk_overlap = chunk_overlap

    def process(
        self,
        markdown_path: Path,
    ) -> tuple[list[Chunk], list[ChapterInfo]]:
        """
        处理 Markdown 文件，生成分块和章节结构

        Args:
            markdown_path: Markdown 文件路径

        Returns:
            (chunks, chapters)
        """
        if not markdown_path.exists():
            raise FileNotFoundError(f"Markdown 文件不存在: {markdown_path}")

        with open(markdown_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        logger.info(f"读取到 {len(lines)} 行")

        # 解析章节结构
        chapters = self._parse_chapters(lines)

        # 生成分块
        chunks = self._split_chunks(lines, chapters)

        return chunks, chapters

    def _parse_chapters(self, lines: list[str]) -> list[ChapterInfo]:
        """解析章节结构"""
        chapters: list[ChapterInfo] = []
        stack: list[ChapterInfo] = []

        for line_num, line in enumerate(lines):
            line = line.rstrip()

            # 检查 Markdown 标题
            heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading_match:
                level = len(heading_match.group(1))
                title = heading_match.group(2).strip()
                chapter = ChapterInfo(
                    level=level,
                    title=title,
                    start_line=line_num,
                )
                # 管理栈，找父节点
                while stack and stack[-1].level >= level:
                    stack.pop()

                if stack:
                    stack[-1].children.append(chapter)
                else:
                    chapters.append(chapter)
                stack.append(chapter)

            # 检查我们自定义的标题模式
            else:
                for pattern in HEADING_PATTERNS:
                    match = pattern.match(line)
                    if match:
                        title = match.group(1).strip()
                        if len(title) < 5 or len(title) > 100:
                            continue

                        level = self._estimate_heading_level(title)
                        chapter = ChapterInfo(
                            level=level,
                            title=title,
                            start_line=line_num,
                        )

                        while stack and stack[-1].level >= level:
                            stack.pop()

                        if stack:
                            stack[-1].children.append(chapter)
                        else:
                            chapters.append(chapter)
                        stack.append(chapter)
                        break

        # 填充结束行号
        for chapter in chapters:
            self._fill_end_line(chapter, len(lines))

        return chapters

    def _estimate_heading_level(self, title: str) -> int:
        """估计标题层级"""
        if "章" in title or "第" in title:
            return 1
        if "节" in title:
            return 2
        # 通过点的个数来判断: 1.1 -> 2, 1.1.1 -> 3
        dots = title.count('.')
        if dots == 0:
            return 1
        return dots + 1

    def _fill_end_line(self, chapter: ChapterInfo, max_line: int) -> None:
        """递归填充结束行"""
        if chapter.children:
            for child in chapter.children:
                self._fill_end_line(child, max_line)
            last_child_end = max(c.end_line for c in chapter.children) if chapter.children else max_line
            chapter.end_line = last_child_end
        else:
            chapter.end_line = max_line

    def _split_chunks(
        self,
        lines: list[str],
        chapters: list[ChapterInfo],
    ) -> list[Chunk]:
        """分割为分块"""
        chunks: list[Chunk] = []

        # 构建行到章节路径的映射
        line_to_section: list[list[str]] = [[] for _ in lines]

        def fill_line_to_section(chapters: list[ChapterInfo], path: list[str]) -> None:
            for chapter in chapters:
                current_path = path + [chapter.title]
                start = chapter.start_line
                end = chapter.end_line or len(lines)
                for i in range(start, min(end, len(lines))):
                    line_to_section[i] = current_path.copy()
                fill_line_to_section(chapter.children, current_path)

        fill_line_to_section(chapters, [])

        # 按章节分组
        current_section: list[str] = []
        chunk_buffer: list[str] = []
        chunk_start_line = 0

        for line_num, line in enumerate(lines):
            section = line_to_section[line_num]

            # 章节切换时，先输出缓冲区
            if section != current_section:
                if chunk_buffer:
                    chunk = self._create_chunk(
                        chunk_buffer,
                        chunk_start_line,
                        line_num - 1,
                        current_section,
                        len(chunks),
                    )
                    chunks.append(chunk)
                    # 保留重叠
                    overlap = chunk_buffer[-self.chunk_overlap // 50:]
                    chunk_buffer = overlap.copy()
                    chunk_start_line = line_num - len(overlap)
                current_section = section.copy()

            # 检查是否超过最大大小
            if len('\n'.join(chunk_buffer + [line])) > self.max_chunk_size:
                if chunk_buffer:
                    chunk = self._create_chunk(
                        chunk_buffer,
                        chunk_start_line,
                        line_num - 1,
                        current_section,
                        len(chunks),
                    )
                    chunks.append(chunk)
                    # 保留重叠
                    overlap = chunk_buffer[-self.chunk_overlap // 50:]
                    chunk_buffer = overlap.copy()
                    chunk_start_line = line_num - len(overlap)

            chunk_buffer.append(line)

        # 处理剩余的
        if chunk_buffer:
            chunk = self._create_chunk(
                chunk_buffer,
                chunk_start_line,
                len(lines) - 1,
                current_section,
                len(chunks),
            )
            chunks.append(chunk)

        logger.info(f"生成了 {len(chunks)} 个分块")
        return chunks

    def _create_chunk(
        self,
        lines: list[str],
        start_line: int,
        end_line: int,
        section_path: list[str],
        chunk_idx: int,
    ) -> Chunk:
        """创建分块"""
        content = '\n'.join(lines).strip()
        if not content:
            content = "(空)"

        chunk_id = self._generate_chunk_id(content, chunk_idx)

        chunk_type = ChunkType.TEXT
        if any('|' in line and line.count('|') for line in lines):
            chunk_type = ChunkType.TABLE
        elif lines and lines[0].startswith('#'):
            chunk_type = ChunkType.TITLE

        return Chunk(
            id=chunk_id,
            content=content,
            chunk_type=chunk_type,
            start_line=start_line,
            end_line=end_line,
            page_num=self._estimate_page(start_line),
            section_path=section_path.copy(),
        )

    def _generate_chunk_id(self, content: str, idx: int) -> str:
        """生成块 ID"""
        content_hash = hashlib.md5(content.encode('utf-8')).hexdigest()[:8]
        return f"chunk_{idx}_{content_hash}"

    def _estimate_page(self, line_num: int) -> int:
        """根据行号估算页码"""
        return (line_num // 50) + 1


def merge_small_chunks(chunks: list[Chunk], min_size: int = 200) -> list[Chunk]:
    """合并过小的分块"""
    if len(chunks) < 2:
        return chunks

    result: list[Chunk] = []

    i = 0
    while i < len(chunks):
        current = chunks[i]
        if len(current.content) >= min_size:
            result.append(current)
            i += 1
            continue

        # 尝试与前一个或后一个合并
        if i > 0:
            # 与前一个合并
            prev = result.pop()
            merged = _merge_two_chunks(prev, current)
            result.append(merged)
        elif i < len(chunks) - 1:
            # 与后一个合并
            merged = _merge_two_chunks(current, chunks[i + 1])
            result.append(merged)
            i += 1
        else:
            # 只剩一个
            result.append(current)
        i += 1

    return result


def _merge_two_chunks(a: Chunk, b: Chunk) -> Chunk:
    """合并两个分块"""
    return Chunk(
        id=a.id,
        content=a.content + '\n\n' + b.content,
        chunk_type=ChunkType.MIXED if a.chunk_type != b.chunk_type else a.chunk_type,
        page_num=a.page_num,
        start_line=a.start_line,
        end_line=b.end_line,
        section_path=a.section_path if a.section_path else b.section_path,
        metadata={
            'merged': True,
            'merged_from': [a.id, b.id],
        },
    )
