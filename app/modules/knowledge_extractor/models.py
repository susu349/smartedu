"""
知识抽取模块 - 数据模型
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class KnowledgeType(Enum):
    """知识点类型"""

    CONCEPT = "concept"
    """概念定义"""

    FACT = "fact"
    """事实/陈述"""

    THEOREM = "theorem"
    """定理/定律"""

    EXAMPLE = "example"
    """示例"""

    EXERCISE = "exercise"
    """练习题"""

    SUMMARY = "summary"
    """总结"""


class RelationType(Enum):
    """关系类型"""

    PREREQUISITE = "prerequisite"
    """前置依赖（学习顺序）"""

    RELATED = "related"
    """相关知识点"""

    INSTANCE_OF = "instance_of"
    """实例"""

    PART_OF = "part_of"
    """部分-整体关系"""

    SIMILAR = "similar"
    """相似知识点"""


@dataclass
class KnowledgePoint:
    """知识点"""

    id: str
    """知识点唯一标识"""

    title: str
    """知识点标题"""

    content: str
    """知识点内容"""

    knowledge_type: KnowledgeType = KnowledgeType.CONCEPT
    """知识点类型"""

    difficulty: float = 0.5
    """难度 0-1"""

    importance: float = 0.5
    """重要性 0-1"""

    source_chunk_id: str | None = None
    """来源分块 ID"""

    section_path: list[str] = field(default_factory=list)
    """所属章节路径"""

    metadata: dict[str, Any] = field(default_factory=dict)
    """其他元数据"""

    embedding: list[float] | None = None
    """向量嵌入（可选）"""

    created_at: datetime = field(default_factory=datetime.now)
    """创建时间"""

    @property
    def section_title(self) -> str:
        """章节标题"""
        return " - ".join(self.section_path) if self.section_path else ""

    def to_dict(self) -> dict[str, Any]:
        """转为字典"""
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "knowledge_type": self.knowledge_type.value,
            "difficulty": self.difficulty,
            "importance": self.importance,
            "source_chunk_id": self.source_chunk_id,
            "section_path": self.section_path,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "KnowledgePoint":
        """从字典创建"""
        return cls(
            id=data["id"],
            title=data["title"],
            content=data["content"],
            knowledge_type=KnowledgeType(data.get("knowledge_type", "concept")),
            difficulty=data.get("difficulty", 0.5),
            importance=data.get("importance", 0.5),
            source_chunk_id=data.get("source_chunk_id"),
            section_path=data.get("section_path", []),
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
        )


@dataclass
class KnowledgeRelation:
    """知识点关系"""

    id: str
    """关系 ID"""

    from_id: str
    """源知识点 ID"""

    to_id: str
    """目标知识点 ID"""

    relation_type: RelationType
    """关系类型"""

    strength: float = 0.5
    """关系强度 0-1"""

    description: str | None = None
    """关系描述"""

    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转为字典"""
        return {
            "id": self.id,
            "from_id": self.from_id,
            "to_id": self.to_id,
            "relation_type": self.relation_type.value,
            "strength": self.strength,
            "description": self.description,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class KnowledgeGraph:
    """知识图谱"""

    points: list[KnowledgePoint] = field(default_factory=list)
    """知识点列表"""

    relations: list[KnowledgeRelation] = field(default_factory=list)
    """关系列表"""

    def get_point(self, point_id: str) -> KnowledgePoint | None:
        """获取指定 ID 的知识点"""
        for p in self.points:
            if p.id == point_id:
                return p
        return None

    def get_relations_for(self, point_id: str) -> list[KnowledgeRelation]:
        """获取与指定知识点相关的所有关系"""
        result: list[KnowledgeRelation] = []
        for r in self.relations:
            if r.from_id == point_id or r.to_id == point_id:
                result.append(r)
        return result

    def to_dict(self) -> dict[str, Any]:
        """转为字典"""
        return {
            "points": [p.to_dict() for p in self.points],
            "relations": [r.to_dict() for r in self.relations],
        }


@dataclass
class ExtractResult:
    """抽取结果"""

    source_dir: Path
    """源目录（模块一的输出目录）"""

    output_dir: Path
    """输出目录"""

    success: bool = False
    """是否成功"""

    error_message: str | None = None
    """错误信息"""

    knowledge_graph: KnowledgeGraph = field(default_factory=KnowledgeGraph)
    """知识图谱"""

    total_chunks: int = 0
    """处理的分块总数"""

    extracted_points: int = 0
    """抽取的知识点数量"""

    extract_start_time: datetime | None = None
    """开始时间"""

    extract_end_time: datetime | None = None
    """结束时间"""

    @property
    def extract_duration_seconds(self) -> float:
        """耗时（秒）"""
        if self.extract_start_time and self.extract_end_time:
            return (self.extract_end_time - self.extract_start_time).total_seconds()
        return 0.0

    def save(self, output_dir: Path | None = None) -> None:
        """保存结果"""
        import json
        out_dir = output_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        # 保存知识点
        points_file = out_dir / "knowledge_points.jsonl"
        with open(points_file, "w", encoding="utf-8") as f:
            for p in self.knowledge_graph.points:
                f.write(json.dumps(p.to_dict(), ensure_ascii=False))
                f.write("\n")

        # 保存知识图谱摘要
        summary = {
            "source_dir": str(self.source_dir),
            "total_chunks": self.total_chunks,
            "extracted_points": self.extracted_points,
            "duration_seconds": self.extract_duration_seconds,
            "knowledge_graph": self.knowledge_graph.to_dict(),
        }
        with open(out_dir / "extract_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
