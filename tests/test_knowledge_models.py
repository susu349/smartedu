"""
模块二数据模型测试。
"""

from __future__ import annotations

from app.modules.knowledge_extractor.models import (
    KnowledgePoint,
    KnowledgeType,
    KnowledgeRelation,
    RelationType,
    KnowledgeGraph,
    ExtractResult,
)


class TestKnowledgePoint:
    """测试知识点模型"""

    def test_create_knowledge_point(self):
        """测试创建知识点"""
        kp = KnowledgePoint(
            id="kp_001",
            title="测试知识点",
            content="这是内容",
            knowledge_type=KnowledgeType.CONCEPT,
            difficulty=0.5,
            importance=0.8,
            source_chunk_id="chunk_001"
        )

        assert kp.id == "kp_001"
        assert kp.title == "测试知识点"
        assert kp.section_title == ""

    def test_knowledge_point_types(self):
        """测试知识点类型"""
        types = [
            KnowledgeType.CONCEPT,
            KnowledgeType.FACT,
            KnowledgeType.THEOREM,
            KnowledgeType.EXAMPLE,
            KnowledgeType.EXERCISE,
            KnowledgeType.SUMMARY,
        ]

        for t in types:
            kp = KnowledgePoint(id="test", title="t", content="c", knowledge_type=t)
            assert kp.knowledge_type == t

    def test_to_dict_and_from_dict(self):
        """测试序列化与反序列化"""
        kp = KnowledgePoint(
            id="test_kp",
            title="序列化测试",
            content="这是内容",
            knowledge_type=KnowledgeType.CONCEPT,
            difficulty=0.7,
            importance=0.9,
            section_path=["第一章", "1.1"]
        )

        data = kp.to_dict()
        kp2 = KnowledgePoint.from_dict(data)

        assert kp.id == kp2.id
        assert kp.title == kp2.title
        assert kp.difficulty == kp2.difficulty


class TestKnowledgeRelation:
    """测试知识点关系"""

    def test_create_relation(self):
        """测试创建关系"""
        rel = KnowledgeRelation(
            id="rel_001",
            from_id="kp_001",
            to_id="kp_002",
            relation_type=RelationType.PREREQUISITE,
            strength=0.8,
            description="kp_001 是 kp_002 的前置知识"
        )

        assert rel.id == "rel_001"
        assert rel.relation_type == RelationType.PREREQUISITE


class TestKnowledgeGraph:
    """测试知识图谱"""

    def test_empty_graph(self):
        """测试空图谱"""
        graph = KnowledgeGraph()
        assert len(graph.points) == 0
        assert len(graph.relations) == 0

    def test_graph_with_points(self):
        """测试有知识点的图谱"""
        kp1 = KnowledgePoint(id="kp1", title="测试1", content="内容1")
        kp2 = KnowledgePoint(id="kp2", title="测试2", content="内容2")

        graph = KnowledgeGraph(points=[kp1, kp2])
        assert len(graph.points) == 2

    def test_get_point(self):
        """测试获取知识点"""
        kp = KnowledgePoint(id="find_me", title="测试", content="内容")
        graph = KnowledgeGraph(points=[kp])

        found = graph.get_point("find_me")
        assert found is not None
        assert found.title == "测试"

        not_found = graph.get_point("not_exists")
        assert not_found is None
