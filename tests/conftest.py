"""
测试配置与 fixtures。
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Generator

import pytest


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """临时目录 fixture"""
    with tempfile.TemporaryDirectory() as td:
        yield Path(td)


@pytest.fixture
def sample_markdown() -> str:
    """示例 Markdown 内容"""
    return """# 第一章 测试

这是第一章的内容。

## 1.1 第一节

第一节的内容。这里有一些知识点需要提取。

## 1.2 第二节

第二节的内容。
"""


@pytest.fixture
def sample_chunks() -> list[dict]:
    """示例分块数据"""
    return [
        {
            "id": "chunk_001",
            "content": "Python 是一种高级编程语言，由 Guido van Rossum 于 1991 年发布。",
            "section_path": ["第一章", "1.1"],
            "page_num": 1
        },
        {
            "id": "chunk_002",
            "content": "Python 的设计哲学强调代码的可读性，使用缩进来划分代码块。",
            "section_path": ["第一章", "1.2"],
            "page_num": 2
        }
    ]


@pytest.fixture
def sample_knowledge_points() -> list[dict]:
    """示例知识点数据"""
    return [
        {
            "id": "kp_001",
            "title": "Python 简介",
            "content": "Python 是一种高级编程语言，由 Guido van Rossum 于 1991 年发布。",
            "knowledgeType": "concept",
            "difficulty": 0.3,
            "importance": 0.8,
            "section_path": ["第一章", "1.1"]
        }
    ]
