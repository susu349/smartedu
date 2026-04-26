"""
模块一数据模型测试。
"""

from __future__ import annotations

from datetime import datetime

from app.modules.pdf_parser.models import (
    Chunk,
    ChunkType,
    ChapterInfo,
    ParseResult,
    PDFParseError,
)


class TestChunk:
    """测试 Chunk 模型"""

    def test_create_chunk(self):
        """测试创建分块"""
        chunk = Chunk(
            id="test_001",
            content="这是测试内容",
            chunk_type=ChunkType.TEXT,
            page_num=1,
            start_line=0,
            end_line=10,
            section_path=["第一章", "1.1"]
        )

        assert chunk.id == "test_001"
        assert chunk.content == "这是测试内容"
        assert chunk.section_title == "第一章 - 1.1"

    def test_chunk_to_dict(self):
        """测试转换为字典"""
        chunk = Chunk(id="test", content="test")
        d = chunk.to_dict()

        assert d["id"] == "test"
        assert d["content"] == "test"
        assert isinstance(d["createdAt"], str)

    def test_chunk_from_dict(self):
        """测试从字典恢复"""
        data = {
            "id": "test_002",
            "content": "从字典恢复",
            "chunk_type": "text",
            "page_num": 1,
            "start_line": 0,
            "end_line": 20,
            "section_path": ["第二章"],
            "metadata": {"source": "test"},
            "createdAt": "2026-04-26T10:00:00"
        }

        chunk = Chunk.from_dict(data)
        assert chunk.id == "test_002"
        assert chunk.content == "从字典恢复"
        assert chunk.section_path == ["第二章"]


class TestChapterInfo:
    """测试 ChapterInfo 模型"""

    def test_create_chapter(self):
        """测试创建章节"""
        chapter = ChapterInfo(
            level=1,
            title="第一章",
            start_line=0
        )

        assert chapter.level == 1
        assert chapter.title == "第一章"

    def test_chapter_with_children(self):
        """测试嵌套章节"""
        parent = ChapterInfo(level=1, title="第一章", start_line=0)
        child = ChapterInfo(level=2, title="1.1 第一节", start_line=10)

        parent.children.append(child)

        assert len(parent.children) == 1
        assert parent.children[0].title == "1.1 第一节"


class TestParseResult:
    """测试 ParseResult 模型"""

    def test_create_parse_result(self, temp_dir):
        """测试创建解析结果"""
        result = ParseResult(
            pdf_path=Path("/test/book.pdf"),
            output_dir=temp_dir
        )

        assert result.success is False
        result.success = True
        result.total_chunks = 10

        assert result.total_chunks == 10
