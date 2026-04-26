"""
PDF 解析模块测试
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

# 添加项目根目录
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class TestChunkModel:
    """测试分块模型"""

    def test_create_chunk(self):
        from app.modules.pdf_parser import Chunk, ChunkType
        chunk = Chunk(
            id="test_001",
            content="这是一个测试分块的内容",
            chunk_type=ChunkType.TEXT,
            page_num=1,
            start_line=0,
            end_line=10,
            section_path=["第一章", "第一节"],
        )
        assert chunk.id == "test_001"
        assert chunk.section_title == "第一章 - 第一节"

    def test_chunk_to_dict(self):
        from app.modules.pdf_parser import Chunk
        chunk = Chunk(id="test", content="hello")
        data = chunk.to_dict()
        assert data["id"] == "test"
        assert data["content"] == "hello"

    def test_chunk_from_dict(self):
        from app.modules.pdf_parser import Chunk
        data = {
            "id": "test",
            "content": "hello world",
            "chunk_type": "text",
            "created_at": "2026-04-26T10:00:00",
        }
        chunk = Chunk.from_dict(data)
        assert chunk.id == "test"
        assert chunk.content == "hello world"


class TestMarkdownChunkProcessor:
    """测试分块处理器"""

    def test_parse_simple_markdown(self):
        from app.modules.pdf_parser.chunk_processor import MarkdownChunkProcessor
        import tempfile

        content = """# 第一章

这是第一章的内容。

## 1.1 第一节

第一节的详细内容。
"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
            f.write(content)
            path = Path(f.name)

        try:
            processor = MarkdownChunkProcessor()
            chunks, chapters = processor.process(path)
            assert len(chapters) >= 1
        finally:
            path.unlink(missing_ok=True)


class TestPDFParser:
    """测试 PDF 解析器（需要真实 PDF 才能运行集成测试）"""

    def test_initialize_parser(self):
        from app.modules.pdf_parser import PDFParser
        parser = PDFParser()
        assert parser is not None

    def test_output_dir_created(self):
        from app.modules.pdf_parser import PDFParser
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir) / "out"
            parser = PDFParser(output_base_dir=output_dir)
            assert output_dir.exists()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
