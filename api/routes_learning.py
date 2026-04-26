"""
学习推荐与学习记录 API。
包含：学习者管理、学习推荐、学习记录、知识图谱扩展。
"""

from __future__ import annotations

from typing import Any, Dict
from datetime import datetime

from fastapi import APIRouter, Query

from model.schemas import (
    CreateLearnerRequest,
    RecordLearningEventRequest,
    UpdateMasteryRequest,
    ApiResponse,
)
from security_logging.logger_factory import get_logger
from algorithms.recommendation import (
    RecommendationEngine,
    MasteryCalculator,
    KnowledgeState,
)
from algorithms.sample_data import SAMPLE_KNOWLEDGE_NODES, get_sample_states

log = get_logger(__name__)

router = APIRouter(prefix="/api", tags=["learning"])

# 初始化推荐引擎
_recommendation_engine: RecommendationEngine | None = None
_learner_states: Dict[int, Dict[int, KnowledgeState]] = {}
_learner_counter = 1


def get_recommendation_engine() -> RecommendationEngine:
    global _recommendation_engine
    if _recommendation_engine is None:
        _recommendation_engine = RecommendationEngine(SAMPLE_KNOWLEDGE_NODES)
    return _recommendation_engine


def get_learner_states(learner_id: int) -> Dict[int, KnowledgeState]:
    if learner_id not in _learner_states:
        _learner_states[learner_id] = get_sample_states()
    return _learner_states[learner_id]


def _ok(data=None, message: str = "") -> dict:
    return {"code": 0, "message": message, "data": data}


def _err(message: str, code: int = 1, data=None) -> dict:
    return {"code": code, "message": message, "data": data}


# ---------- 学习者模块 ----------

@router.post("/learner", response_model=ApiResponse)
async def create_learner(request: CreateLearnerRequest) -> dict:
    """创建新学习者"""
    global _learner_counter
    new_id = _learner_counter
    _learner_counter += 1
    _learner_states[new_id] = get_sample_states()

    return _ok(
        data={
            "id": new_id,
            "name": request.name,
            "createdAt": datetime.now().isoformat()
        },
        message="学习者创建成功"
    )


@router.get("/learner/{learner_id}", response_model=ApiResponse)
async def get_learner(learner_id: int) -> dict:
    """获取学习者信息"""
    return _ok(
        data={
            "id": learner_id,
            "name": "测试学习者",
            "createdAt": "2026-04-01T00:00:00"
        }
    )


@router.get("/learner/{learner_id}/progress", response_model=ApiResponse)
async def get_learner_progress(learner_id: int, course_id: int | None = None) -> dict:
    """获取学习者进度概览"""
    states = get_learner_states(learner_id)

    total_count = len(SAMPLE_KNOWLEDGE_NODES)
    completed_count = sum(1 for s in states.values() if s.mastery >= 0.7)
    in_progress_count = sum(1 for s in states.values() if 0.3 <= s.mastery < 0.7)
    avg_mastery = (
        sum(s.mastery for s in states.values()) / len(states) if states else 0.0
    )

    state_list = [
        {
            "knowledgeId": k,
            "mastery": s.mastery,
            "viewCount": s.view_count,
            "correctCount": s.correct_count,
            "wrongCount": s.wrong_count,
            "lastViewAt": s.last_view_at
        }
        for k, s in states.items()
    ]

    return _ok(
        data={
            "learnerId": learner_id,
            "courseId": course_id,
            "totalKnowledge": total_count,
            "completedCount": completed_count,
            "inProgressCount": in_progress_count,
            "avgMastery": avg_mastery,
            "states": state_list
        }
    )


# ---------- 学习推荐模块 ----------

@router.post("/recommend/next", response_model=ApiResponse)
async def recommend_next(
    learner_id: int = Query(...),
    course_id: int = Query(...),
    top_k: int = Query(3, ge=1, le=10)
) -> dict:
    """获取下一步学习推荐"""
    engine = get_recommendation_engine()
    states = get_learner_states(learner_id)

    recommendations = engine.get_next_recommendations(states, course_id, top_k)

    return _ok(
        data={
            "learnerId": learner_id,
            "recommendations": [
                {
                    "knowledgeId": r.knowledge_id,
                    "title": r.title,
                    "reason": r.reason,
                    "priority": r.priority,
                    "prerequisites": r.prerequisites
                }
                for r in recommendations
            ]
        }
    )


@router.get("/recommend/path/{learner_id}/{course_id}", response_model=ApiResponse)
async def get_learning_path(learner_id: int, course_id: int) -> dict:
    """获取完整学习路径"""
    engine = get_recommendation_engine()
    states = get_learner_states(learner_id)

    path, total_time = engine.get_learning_path(states, course_id)

    return _ok(
        data={
            "learnerId": learner_id,
            "courseId": course_id,
            "path": [
                {
                    "knowledgeId": p.knowledge_id,
                    "title": p.title,
                    "order": p.order,
                    "estimatedTime": p.estimated_time,
                    "isReady": p.is_ready
                }
                for p in path
            ],
            "totalEstimatedTime": total_time
        }
    )


@router.post("/recommend/quiz", response_model=ApiResponse)
async def recommend_quiz(
    learner_id: int = Query(...),
    knowledge_id: int | None = Query(None)
) -> dict:
    """获取推荐的自测题"""
    # 题库示例
    quiz_bank = {
        1: [
            {
                "id": "q1",
                "type": "single_choice",
                "question": "互联网的两个基本特点是什么？",
                "options": [
                    "连通性和共享",
                    "速度和安全",
                    "稳定和高效",
                    "广泛和便捷"
                ],
                "answer": "0",
                "explanation": "互联网的核心特征是连通性（用户间便捷交换信息）和共享（资源共享）。"
            },
            {
                "id": "q2",
                "type": "true_false",
                "question": "互连网和互联网是同一个概念。",
                "answer": "false",
                "explanation": "互连网指局部范围互连的网络，互联网特指覆盖全球的最大计算机网络。"
            }
        ],
        2: [
            {
                "id": "q1",
                "type": "single_choice",
                "question": "全国科学技术名词审定委员会推荐的 Internet 译名是什么？",
                "options": ["互联网", "因特网", "网际网", "国际互联网"],
                "answer": "1",
                "explanation": "全国科学技术名词审定委员会推荐使用'因特网'作为 Internet 的中文译名。"
            }
        ],
        3: [
            {
                "id": "q1",
                "type": "single_choice",
                "question": "覆盖范围最小的是？",
                "options": ["网络", "互连网", "互联网", "因特网"],
                "answer": "0",
                "explanation": "网络是基础，可以是一个局部的网络；互连网是多个网络连接；互联网/因特网是全球最大的互连网络。"
            }
        ]
    }

    questions = quiz_bank.get(knowledge_id, quiz_bank.get(1, []))

    return _ok(
        data={
            "learnerId": learner_id,
            "knowledgeId": knowledge_id,
            "questions": questions
        }
    )


# ---------- 学习记录模块 ----------

@router.post("/learning/event", response_model=ApiResponse)
async def record_learning_event(request: RecordLearningEventRequest) -> dict:
    """记录学习事件"""
    states = get_learner_states(request.learner_id)

    if request.knowledge_id is not None:
        kid = request.knowledge_id
        if kid not in states:
            states[kid] = KnowledgeState(knowledge_id=kid)

        state = states[kid]
        if request.event_type == "view":
            state.view_count += 1
            state.last_view_at = datetime.now().isoformat()
        elif request.event_type == "quiz_correct":
            state.correct_count += 1
        elif request.event_type == "quiz_wrong":
            state.wrong_count += 1

        # 重新计算掌握度
        state.mastery = MasteryCalculator.calculate(
            state.view_count,
            state.correct_count,
            state.wrong_count,
            recent_activity=True
        )

    return _ok(message="学习事件已记录")


@router.get("/learning/states/{learner_id}/{course_id}", response_model=ApiResponse)
async def get_learning_states(learner_id: int, course_id: int) -> dict:
    """获取知识点掌握状态"""
    states = get_learner_states(learner_id)

    state_list = [
        {
            "knowledgeId": k,
            "mastery": s.mastery,
            "viewCount": s.view_count,
            "correctCount": s.correct_count,
            "wrongCount": s.wrong_count,
            "lastViewAt": s.last_view_at
        }
        for k, s in states.items()
    ]

    return _ok(
        data={
            "learnerId": learner_id,
            "courseId": course_id,
            "states": state_list
        }
    )


@router.put("/learning/mastery", response_model=ApiResponse)
async def update_mastery(request: UpdateMasteryRequest) -> dict:
    """更新知识点掌握度"""
    states = get_learner_states(request.learner_id)

    if request.knowledge_id not in states:
        states[request.knowledge_id] = KnowledgeState(
            knowledge_id=request.knowledge_id
        )

    states[request.knowledge_id].mastery = max(0.0, min(1.0, request.mastery))

    return _ok(message="掌握度已更新")


# ---------- 知识图谱模块 ----------

@router.get("/graph/{course_id}", response_model=ApiResponse)
async def get_knowledge_graph(course_id: int) -> dict:
    """获取课程知识图谱数据"""
    nodes = [
        {
            "id": n.knowledge_id,
            "label": n.title,
            "type": "knowledge",
            "level": 1 if not n.prerequisites else 2
        }
        for n in SAMPLE_KNOWLEDGE_NODES
    ]

    edges = []
    for n in SAMPLE_KNOWLEDGE_NODES:
        for p in n.prerequisites:
            edges.append({
                "from": p,
                "to": n.knowledge_id,
                "relationship": "prerequisite",
                "strength": 0.8
            })

    return _ok(
        data={
            "courseId": course_id,
            "nodes": nodes,
            "edges": edges
        }
    )


@router.get("/graph/dependencies/{knowledge_id}", response_model=ApiResponse)
async def get_knowledge_dependencies(knowledge_id: int) -> dict:
    """获取知识点依赖关系"""
    prereqs = []
    postreqs = []

    for n in SAMPLE_KNOWLEDGE_NODES:
        if n.knowledge_id == knowledge_id:
            for p in n.prerequisites:
                prereqs.append({
                    "fromKnowledgeId": p,
                    "toKnowledgeId": knowledge_id,
                    "dependencyType": "prerequisite",
                    "strength": 0.8
                })
        if knowledge_id in n.prerequisites:
            postreqs.append({
                "fromKnowledgeId": knowledge_id,
                "toKnowledgeId": n.knowledge_id,
                "dependencyType": "prerequisite",
                "strength": 0.8
            })

    return _ok(
        data={
            "knowledgeId": knowledge_id,
            "prerequisites": prereqs,
            "postrequisites": postreqs
        }
    )
