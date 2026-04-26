"""HTTP / 任务边界的 Pydantic 模型。"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------- 知识库 KB ----------


class KbIngestChunkRequest(BaseModel):
    bookTitle: str = Field(..., description="书名")
    bookSourcePath: str = Field(..., description="书来源路径（唯一键）")
    courseId: int = Field(..., ge=1)
    courseName: str = Field(default="", description="课程名")
    chapterId: int = Field(..., ge=1)
    sectionId: int = Field(..., ge=1)
    sectionTitle: str = Field(default="")
    chunkIndex: int = Field(..., ge=1)
    mdPath: str = Field(default="")
    plainText: str = Field(..., description="切片全文")
    reviewJson: dict[str, Any] = Field(..., description="审稿后 v2 JSON")
    resultJson: dict[str, Any] | None = None
    domainId: int | None = None
    domainPath: str = Field(default="")
    model: str | None = None
    promptVersion: str | None = Field(default="knowledge_v2")


class KbSearchResponse(BaseModel):
    code: int
    msg: str
    data: list[dict[str, Any]] | None = None


class KbRecommendRequest(BaseModel):
    learnerId: int = Field(..., ge=1)
    seedConceptIds: list[int] = Field(default_factory=list)
    budget: int = Field(default=5, ge=1, le=50)
    domainId: int | None = None
    alpha: float | None = None
    beta: float | None = None
    gamma: float | None = None


class KbLearnEventRequest(BaseModel):
    learnerId: int = Field(..., ge=1)
    eventType: str = Field(..., description="view/quiz_correct/quiz_wrong")
    chunkId: int | None = None
    conceptId: int | None = None


# ---------- 接口文档：课程 / PDF 解析 ----------


class TeacherCourseCreateBody(BaseModel):
    """POST /teacher/courses"""

    teacherId: int = Field(default=0, description="教师 id")
    courseName: str = Field(..., min_length=1, description="课程名称")
    description: str = Field(default="")
    objectives: str = Field(default="")
    requirements: str = Field(default="")
    coverUrl: str = Field(default="")


class UploadPdfJsonBody(BaseModel):
    """POST /upload/{courseId} JSON：本机绝对路径或 pdfUrl。"""

    filePath: str | None = Field(default=None, description="服务器可读的 PDF 绝对路径")
    pdfUrl: str | None = Field(default=None, description="http(s) PDF 地址，将下载后解析")


class SyncKnowledgeJsonBody(BaseModel):
    """POST /teacher/courses/{id}/sync-knowledge-json：仅重载知识点与元数据。"""

    knowledgeJsonPath: str = Field(
        ...,
        min_length=1,
        description="服务器上 knowledge.json 的绝对路径，须在配置的输出目录内",
    )
    courseName: str | None = Field(
        default=None,
        description="若 courses 中尚无该 course_id，则以此名称自动建课（也可由 upload_{id}_ 目录推断）",
    )
    teacherId: int | None = Field(
        default=None,
        description="自动建课时写入 teacher_id（可选）",
    )


# ---------- 新增：学习者模块 ----------

class CreateLearnerRequest(BaseModel):
    """POST /api/learner 创建学习者"""
    name: str = Field(..., min_length=1, description="学习者名称")


class LearnerResponse(BaseModel):
    """学习者信息响应"""
    id: int
    name: str
    createdAt: str


class LearningState(BaseModel):
    """单个知识点的学习状态"""
    knowledgeId: int
    mastery: float = Field(..., ge=0, le=1)
    viewCount: int
    correctCount: int
    wrongCount: int
    lastViewAt: Optional[str] = None


class LearnerProgressResponse(BaseModel):
    """学习者进度概览"""
    learnerId: int
    courseId: Optional[int] = None
    totalKnowledge: int
    completedCount: int
    inProgressCount: int
    avgMastery: float
    states: list[LearningState]


# ---------- 新增：学习记录模块 ----------

class RecordLearningEventRequest(BaseModel):
    """POST /api/learning/event 记录学习事件"""
    learnerId: int = Field(..., ge=1)
    eventType: str = Field(..., description="view/quiz_correct/quiz_wrong")
    knowledgeId: Optional[int] = Field(default=None, ge=1)


class UpdateMasteryRequest(BaseModel):
    """PUT /api/learning/mastery 更新掌握度"""
    learnerId: int = Field(..., ge=1)
    knowledgeId: int = Field(..., ge=1)
    mastery: float = Field(..., ge=0, le=1)


# ---------- 新增：推荐模块 ----------

class RecommendationItem(BaseModel):
    """单个推荐项"""
    knowledgeId: int
    title: str
    reason: str  # 推荐理由
    priority: float  # 推荐优先级 0-1
    prerequisites: list[int]  # 前置知识点ID列表


class NextRecommendResponse(BaseModel):
    """下一步学习推荐响应"""
    learnerId: int
    recommendations: list[RecommendationItem]


class LearningPathNode(BaseModel):
    """学习路径节点"""
    knowledgeId: int
    title: str
    order: int  # 顺序
    estimatedTime: Optional[int] = None  # 预计学习时间（分钟）
    isReady: bool  # 前置条件是否满足


class LearningPathResponse(BaseModel):
    """完整学习路径响应"""
    learnerId: int
    courseId: int
    path: list[LearningPathNode]
    totalEstimatedTime: Optional[int] = None


class QuizQuestion(BaseModel):
    """单个自测题"""
    id: str
    type: str = "single_choice"  # single_choice, multiple_choice, true_false
    question: str
    options: Optional[list[str]] = None
    answer: str
    explanation: Optional[str] = None


class QuizRecommendResponse(BaseModel):
    """自测题推荐响应"""
    learnerId: int
    knowledgeId: Optional[int] = None
    questions: list[QuizQuestion]


# ---------- 新增：知识图谱模块 ----------

class KnowledgeDependency(BaseModel):
    """知识点依赖关系"""
    fromKnowledgeId: int
    toKnowledgeId: int
    dependencyType: str  # prerequisite, related
    strength: float


class KnowledgeDependenciesResponse(BaseModel):
    """知识点依赖关系响应"""
    knowledgeId: int
    prerequisites: list[KnowledgeDependency]  # 依赖我的
    postrequisites: list[KnowledgeDependency]  # 我依赖的


# ---------- 通用响应 ----------

class ApiResponse(BaseModel):
    """通用 API 响应"""
    code: int = 0
    message: str = ""
    data: Any = None
