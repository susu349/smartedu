"""
练习题生成模块 - 数据模型
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class QuestionType(Enum):
    """题目类型"""

    SINGLE_CHOICE = "single_choice"
    """单选题"""

    MULTIPLE_CHOICE = "multiple_choice"
    """多选题"""

    TRUE_FALSE = "true_false"
    """判断题"""

    SHORT_ANSWER = "short_answer"
    """简答题"""


@dataclass
class QuizQuestion:
    """单个题目"""

    id: str
    """题目 ID"""

    question_type: QuestionType
    """题目类型"""

    question: str
    """题干"""

    options: list[str] | None = None
    """选项（选择题）"""

    answer: Any = None
    """答案"""

    explanation: str | None = None
    """解析"""

    knowledge_point_id: str | None = None
    """对应的知识点 ID"""

    difficulty: float = 0.5
    """难度 0-1"""

    metadata: dict[str, Any] = field(default_factory=dict)
    """元数据"""

    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转为字典"""
        return {
            "id": self.id,
            "question_type": self.question_type.value,
            "question": self.question,
            "options": self.options,
            "answer": self.answer,
            "explanation": self.explanation,
            "knowledge_point_id": self.knowledge_point_id,
            "difficulty": self.difficulty,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuizQuestion":
        """从字典创建"""
        return cls(
            id=data["id"],
            question_type=QuestionType(data.get("question_type", "single_choice")),
            question=data["question"],
            options=data.get("options"),
            answer=data.get("answer"),
            explanation=data.get("explanation"),
            knowledge_point_id=data.get("knowledge_point_id"),
            difficulty=data.get("difficulty", 0.5),
            metadata=data.get("metadata", {}),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
        )

    def check_answer(self, user_answer: Any) -> tuple[bool, str]:
        """检查答案"""
        is_correct = False
        if self.question_type in (QuestionType.SINGLE_CHOICE, QuestionType.TRUE_FALSE, QuestionType.SHORT_ANSWER):
            is_correct = str(user_answer).strip().lower() == str(self.answer).strip().lower()
        elif self.question_type == QuestionType.MULTIPLE_CHOICE:
            # 多选题答案是列表
            user_set = set(str(x).strip().upper() for x in user_answer) if isinstance(user_answer, list) else {str(user_answer)}
            correct_set = set(str(x).strip().upper() for x in self.answer) if isinstance(self.answer, list) else {str(self.answer)}
            is_correct = user_set == correct_set
        return is_correct, self.explanation or ""


@dataclass
class QuizSet:
    """题目集"""

    id: str
    """题目集 ID"""

    name: str
    """名称"""

    questions: list[QuizQuestion] = field(default_factory=list)
    """题目列表"""

    source_knowledge_point_ids: list[str] = field(default_factory=list)
    """来源知识点 ID 列表"""

    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        """转为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "questions": [q.to_dict() for q in self.questions],
            "source_knowledge_point_ids": self.source_knowledge_point_ids,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class QuizResult:
    """生成结果"""

    output_dir: Path
    """输出目录"""

    success: bool = False
    """是否成功"""

    error_message: str | None = None
    """错误信息"""

    quiz_sets: list[QuizSet] = field(default_factory=list)
    """题目集列表"""

    all_questions: list[QuizQuestion] = field(default_factory=list)
    """所有题目（平展）"""

    total_points: int = 0
    """处理的知识点数量"""

    generated_questions: int = 0
    """生成的题目数量"""

    generate_start_time: datetime | None = None
    generate_end_time: datetime | None = None

    @property
    def generate_duration_seconds(self) -> float:
        if self.generate_start_time and self.generate_end_time:
            return (self.generate_end_time - self.generate_start_time).total_seconds()
        return 0.0

    def save(self, output_dir: Path | None = None) -> None:
        """保存结果"""
        import json
        out_dir = output_dir or self.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)

        all_file = out_dir / "quiz_questions.jsonl"
        with open(all_file, "w", encoding="utf-8") as f:
            for q in self.all_questions:
                f.write(json.dumps(q.to_dict(), ensure_ascii=False))
                f.write("\n")

        if self.quiz_sets:
            quiz_set_file = out_dir / "quiz_sets.json"
            with open(quiz_set_file, "w", encoding="utf-8") as f:
                json.dump([qs.to_dict() for qs in self.quiz_sets], f, ensure_ascii=False, indent=2)

        summary = {
            "total_points": self.total_points,
            "generated_questions": self.generated_questions,
            "duration_seconds": self.generate_duration_seconds,
        }
        with open(out_dir / "quiz_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
