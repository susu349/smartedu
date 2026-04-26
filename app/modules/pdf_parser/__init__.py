# PDF Parser Module
"""
模块一：PDF 解析分块模块

使用 MinerU 进行 OCR 解析，端到端处理：
输入：PDF 路径
输出：可检索分块文档

主要组件：
- MinerUWrapper - MinerU 封装
- PDFParser - PDF 解析主类
- Chunk - 分块数据结构
- ParseResult - 解析结果
"""

from .pdf_parser import (
    Chunk,
    ChunkType,
    ParseResult,
    PDFParser,
    PDFParseError,
)

__all__ = [
    "Chunk",
    "ChunkType",
    "ParseResult",
    "PDFParser",
    "PDFParseError",
]
