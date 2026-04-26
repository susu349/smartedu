# Knowledge Extractor Module
"""
模块二：知识抽取模块

从分块文档中抽取知识点，建立知识结构。

主要组件：
- KnowledgePoint - 知识点数据结构
- KnowledgeRelation - 知识点关系
- KnowledgeExtractor - 知识抽取主类
- LLMClient - LLM 调用封装
"""

from .knowledge_extractor import (
    KnowledgePoint,
    KnowledgeRelation,
    KnowledgeGraph,
    ExtractResult,
    KnowledgeExtractor,
)
from .prompts import PromptManager

__all__ = [
    "KnowledgePoint",
    "KnowledgeRelation",
    "KnowledgeGraph",
    "ExtractResult",
    "KnowledgeExtractor",
    "PromptManager",
]
