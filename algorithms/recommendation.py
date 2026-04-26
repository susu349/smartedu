"""
自适应学习推荐算法

主要功能：
1. 掌握度计算
2. 学习路径规划
3. 知识点依赖分析
"""

from __future__ import annotations

import math
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass


@dataclass
class KnowledgeState:
    """知识点学习状态"""
    knowledge_id: int
    mastery: float = 0.0
    view_count: int = 0
    correct_count: int = 0
    wrong_count: int = 0
    last_view_at: Optional[str] = None


@dataclass
class KnowledgeNode:
    """知识点节点"""
    knowledge_id: int
    title: str
    difficulty: float = 0.5
    importance: float = 0.5
    prerequisites: List[int] = None

    def __post_init__(self):
        if self.prerequisites is None:
            self.prerequisites = []


@dataclass
class RecommendationItem:
    """推荐项"""
    knowledge_id: int
    title: str
    reason: str
    priority: float
    prerequisites: List[int]


@dataclass
class LearningPathNode:
    """学习路径节点"""
    knowledge_id: int
    title: str
    order: int
    estimated_time: int = 15
    is_ready: bool = True


class MasteryCalculator:
    """掌握度计算器"""

    @staticmethod
    def calculate(
        view_count: int,
        correct_count: int,
        wrong_count: int,
        recent_activity: bool = False
    ) -> float:
        """
        计算掌握度

        参数:
            view_count: 查看次数
            correct_count: 正确次数
            wrong_count: 错误次数
            recent_activity: 是否有近期活动

        返回:
            0.0 - 1.0 的掌握度
        """
        total_attempts = correct_count + wrong_count

        # 基础分：基于查看次数
        view_score = min(1.0, view_count / 5.0) * 0.2

        # 练习分：基于正确率
        practice_score = 0.0
        if total_attempts > 0:
            accuracy = correct_count / total_attempts
            # 使用对数增长，避免少量高正确率产生过高分数
            practice_weight = min(1.0, total_attempts / 3.0)
            practice_score = accuracy * practice_weight * 0.6

        # 活跃度加分
        activity_score = 0.2 if recent_activity and view_count > 2 else 0.0

        mastery = view_score + practice_score + activity_score
        return min(1.0, max(0.0, mastery))

    @staticmethod
    def update_from_event(
        current_mastery: float,
        event_type: str,
        learning_rate: float = 0.1
    ) -> float:
        """
        根据学习事件更新掌握度

        参数:
            current_mastery: 当前掌握度
            event_type: 事件类型 ('view', 'quiz_correct', 'quiz_wrong')
            learning_rate: 学习率

        返回:
            更新后的掌握度
        """
        if event_type == "view":
            # 查看有少量增益，边际递减
            gain = (1.0 - current_mastery) * learning_rate * 0.3
        elif event_type == "quiz_correct":
            # 正确答案有较大增益
            gain = (1.0 - current_mastery) * learning_rate
        elif event_type == "quiz_wrong":
            # 错误答案有少量惩罚
            gain = -current_mastery * learning_rate * 0.3
        else:
            gain = 0.0

        new_mastery = current_mastery + gain
        return min(1.0, max(0.0, new_mastery))


class LearningPathPlanner:
    """学习路径规划器"""

    def __init__(self, knowledge_nodes: List[KnowledgeNode]):
        self.nodes = {n.knowledge_id: n for n in knowledge_nodes}
        self.dependency_graph = self._build_dependency_graph()

    def _build_dependency_graph(self) -> Dict[int, List[int]]:
        """构建依赖图"""
        graph: Dict[int, List[int]] = {nid: [] for nid in self.nodes}
        for node in self.nodes.values():
            for prereq in node.prerequisites:
                if prereq in graph:
                    graph[prereq].append(node.knowledge_id)
        return graph

    def calculate_readiness(
        self,
        knowledge_id: int,
        states: Dict[int, KnowledgeState]
    ) -> float:
        """
        计算知识点的准备度

        参数:
            knowledge_id: 知识点 ID
            states: 学习状态字典

        返回:
            准备度 0.0 - 1.0
        """
        node = self.nodes.get(knowledge_id)
        if not node:
            return 0.0

        if not node.prerequisites:
            return 1.0

        # 计算前置知识点的平均掌握度
        prereq_masteries = []
        for prereq_id in node.prerequisites:
            state = states.get(prereq_id)
            if state:
                prereq_masteries.append(state.mastery)
            else:
                prereq_masteries.append(0.0)

        if not prereq_masteries:
            return 1.0

        # 取最低的前置掌握度（短板效应）
        return min(prereq_masteries)

    def plan_path(
        self,
        states: Dict[int, KnowledgeState],
        max_nodes: Optional[int] = None
    ) -> List[LearningPathNode]:
        """
        规划学习路径

        算法：贪心算法
        每次选择准备充分且最有价值的知识点

        参数:
            states: 学习状态字典
            max_nodes: 最大节点数限制

        返回:
            学习路径节点列表
        """
        unlearned = [
            n for n in self.nodes.values()
            if (states.get(n.knowledge_id) is None or
                states.get(n.knowledge_id).mastery < 0.7)
        ]

        path = []
        ordered = set()

        while unlearned and (max_nodes is None or len(path) < max_nodes):
            best_score = -1
            best_node = None

            for node in unlearned:
                if node.knowledge_id in ordered:
                    continue

                # 检查前置是否都已排期
                prereq_ready = all(
                    p in ordered or
                    (states.get(p) and states.get(p).mastery >= 0.7)
                    for p in node.prerequisites
                )

                if not prereq_ready:
                    continue

                readiness = self.calculate_readiness(node.knowledge_id, states)

                # 综合评分：准备度 * 重要性 * (1 - 难度/2 + 0.5)
                score = (
                    readiness *
                    node.importance *
                    (1.0 - node.difficulty * 0.5 + 0.2)
                )

                if score > best_score:
                    best_score = score
                    best_node = node

            if best_node is None:
                # 没有可学习的了
                break

            ordered.add(best_node.knowledge_id)
            unlearned.remove(best_node)

            path.append(LearningPathNode(
                knowledge_id=best_node.knowledge_id,
                title=best_node.title,
                order=len(path) + 1,
                estimated_time=15,
                is_ready=True
            ))

        return path


class RecommendationEngine:
    """推荐引擎"""

    def __init__(self, knowledge_nodes: List[KnowledgeNode]):
        self.planner = LearningPathPlanner(knowledge_nodes)
        self.nodes = {n.knowledge_id: n for n in knowledge_nodes}

    def get_next_recommendations(
        self,
        states: Dict[int, KnowledgeState],
        course_id: int,
        top_k: int = 3
    ) -> List[RecommendationItem]:
        """
        获取下一步学习推荐

        参数:
            states: 学习状态字典
            course_id: 课程 ID
            top_k: 返回推荐数量

        返回:
            推荐项列表
        """
        # 获取完整路径
        path = self.planner.plan_path(states, max_nodes=top_k * 2)

        recommendations = []
        for node in path[:top_k]:
            knowledge_node = self.nodes.get(node.knowledge_id)
            if not knowledge_node:
                continue

            readiness = self.planner.calculate_readiness(node.knowledge_id, states)

            if readiness >= 0.7:
                reason = "前置知识点掌握度较高，准备度充分"
            elif readiness >= 0.4:
                reason = "可以开始学习，建议先复习前置知识点"
            else:
                reason = "建议先完成前置知识点的学习"

            recommendations.append(RecommendationItem(
                knowledge_id=node.knowledge_id,
                title=node.title,
                reason=reason,
                priority=readiness * knowledge_node.importance,
                prerequisites=knowledge_node.prerequisites
            ))

        # 按优先级排序
        recommendations.sort(key=lambda r: r.priority, reverse=True)

        return recommendations[:top_k]

    def get_learning_path(
        self,
        states: Dict[int, KnowledgeState],
        course_id: int
    ) -> Tuple[List[LearningPathNode], int]:
        """
        获取完整学习路径

        参数:
            states: 学习状态字典
            course_id: 课程 ID

        返回:
            (路径节点列表, 总预计时间)
        """
        path = self.planner.plan_path(states)

        total_time = sum(n.estimated_time for n in path)

        return path, total_time
