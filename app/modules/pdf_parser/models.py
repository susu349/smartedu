"""
PDF 解析分块模块 - 数据模型
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class ChunkType(Enum):
    """分块类型"""

    TEXT = "text"
    IMAGE = "image"
    TABLE = "table"
    TITLE = "title"
    MIXED = "mixed"


@dataclass
class Chunk:
    """分块数据结构"""

    id: str
    """分块唯一标识"""

    content: str
    """分块内容"""

    chunk_type: ChunkType = ChunkType.TEXT
    """分块类型"""

    page_num: int | None = None
    """页码（从 1 开始）"""

    start_line: int | None = None
    """起始行号"""

    end_line: int | None = None
    """结束行号"""

    section_path: list[str] = field(default_factory=list)
    """所属章节路径，如 ["第1章", "1.1节"]"""

    metadata: dict[str, Any] = field(default_factory=dict)
    """其他元数据"""

    created_at: datetime = field(default_factory=datetime.now)
    """创建时间戳"""

    @property
    def section_title(self) -> str:
        """获取章节标题"""
        return " - ".join(self.section_path) if self.section_path else ""

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "content": self.content,
            "chunk_type": self.chunk_type.value,
            "page_num": self.page_num,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "section_path": self.section_path,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Chunk":
        """从字典创建"""
        return cls(
            id=data["id"],
            content=data["content"],
            chunk_type=ChunkType(data.get("chunk_type", "text")),
            page_num=data.get("page_num"),
            start_line=data.get("start_line"),
            end_line=data.get("end_line"),
            section_path=data.get("section_path", []),
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
        )


@dataclass
class ChapterInfo:
    """章节信息"""

    level: int
    """章节层级，1 表示章，2 表示节，以此类推"""

    title: str
    """章节标题"""

    start_line: int
    """起始行号"""

    end_line: int | None = None
    """结束行号"""

    page_num: int | None = None
    """页码"""

    children: list["ChapterInfo"] = field(default_factory=list)
    """子章节"""

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "level": self.level,
            "title": self.title,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "page_num": self.page_num,
            "children": [c.to_dict() for c in self.children],
        }


@dataclass
class ParseResult:
    """解析结果"""

    pdf_path: Path
    """源 PDF 路径"""

    output_dir: Path
    """输出目录"""

    success: bool = False
    """是否成功"""

    error_message: str | None = None
    """错误信息（如果失败）"""

    markdown_path: Path | None = None
    """解析后的 Markdown 文件路径"""

    chunks: list[Chunk] = field(default_factory=list)
    """分块列表"""

    chapters: list[ChapterInfo] = field(default_factory=list)
    """章节结构"""

    total_pages: int = 0
    """总页数"""

    total_chunks: int = 0
    """总分块数"""

    parse_start_time: datetime | None = None
    """解析开始时间"""

    parse_end_time: datetime | None = None
    """解析结束时间"""

    @property
    def parse_duration_seconds(self) -> float:
        """解析耗时（秒）"""
        if self.parse_start_time and self.parse_end_time:
            return (self.parse_end_time - self.parse_start_time).total_seconds()
        return 0.0

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "pdf_path": str(self.pdf_path),
            "output_dir": str(self.output_dir),
            "success": self.success,
            "error_message": self.error_message,
            "markdown_path": str(self.markdown_path) if self.markdown_path else None,
            "chunks": [c.to_dict() for c in self.chunks],
            "chapters": [c.to_dict() for c in self.chapters],
            "total_pages": self.total_pages,
            "total_chunks": self.total_chunks,
            "parse_duration_seconds": self.parse_duration_seconds,
        }

    def save_summary(self, path: Path | None = None) -> Path:
        """保存解析摘要到 JSON"""
        import json

        if path is None:
            path = self.output_dir / "parse_summary.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return path


class PDFParseError(Exception):
    """PDF 解析错误"""

    def __init__(self, message: str, source_error: Exception | None = None):
        super().__init__(message)
        self.source_error = source_error
