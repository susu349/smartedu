"""
练习题生成模块 - 主类
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.core.config import get_settings

from .models import (
    QuestionType,
    QuizQuestion,
    QuizResult,
    QuizSet,
)

logger = logging.getLogger(__name__)


class QuizGenerator:
    """练习题生成器"""

    def __init__(self, output_base_dir: Path | str | None = None):
        settings = get_settings()
        if output_base_dir is None:
            self.output_base_dir = settings.DATA_DIR / "quiz"
        else:
            self.output_base_dir = Path(output_base_dir)

        self.output_base_dir.mkdir(parents=True, exist_ok=True)

    def generate_from_points(
        self,
        knowledge_points: list[dict],
        output_dir: Path | str | None = None,
        questions_per_point: int = 3,
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> QuizResult:
        """
        从知识点列表生成题目

        Args:
            knowledge_points: 知识点列表（dict 格式）
            output_dir: 输出目录
            questions_per_point: 每个知识点生成多少题
            progress_callback: 进度回调

        Returns:
            生成结果
        """
        result = QuizResult(
            output_dir=Path(output_dir) if output_dir else self.output_base_dir,
            generate_start_time=datetime.now(),
            total_points=len(knowledge_points),
        )

        try:
            logger.info(f"开始为 {len(knowledge_points)} 个知识点生成练习题")

            all_questions: list[QuizQuestion] = []

            for idx, point in enumerate(knowledge_points):
                questions = self._generate_questions_for_point(
                    point,
                    questions_per_point=questions_per_point,
                )
                all_questions.extend(questions)

                if progress_callback:
                    progress_callback("generating", idx + 1, len(knowledge_points))

            result.all_questions = all_questions
            result.generated_questions = len(all_questions)

            # 按章节分组
            result.quiz_sets = self._group_into_sets(all_questions)

            result.success = True
            logger.info(f"生成完成: {len(all_questions)} 个题目")

        except Exception as e:
            logger.exception("生成失败")
            result.success = False
            result.error_message = str(e)

        result.generate_end_time = datetime.now()
        result.save()
        return result

    def generate_from_dir(
        self,
        source_dir: Path | str,
        output_dir: Path | str | None = None,
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> QuizResult:
        """
        从模块二的输出目录中读取知识点并生成题目
        """
        source_dir = Path(source_dir)
        points_file = source_dir / "knowledge_points.jsonl"

        if not points_file.exists():
            raise FileNotFoundError(f"未找到 knowledge_points.jsonl: {points_file}")

        points = []
        with open(points_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    points.append(json.loads(line))

        logger.info(f"读取到 {len(points)} 个知识点")

        result = self.generate_from_points(
            points,
            output_dir=output_dir,
            progress_callback=progress_callback,
        )

        result.output_dir = Path(output_dir) if output_dir else self.output_base_dir
        return result

    def _generate_questions_for_point(
        self,
        point: dict,
        questions_per_point: int = 3,
    ) -> list[QuizQuestion]:
        """为单个知识点生成题目"""
        questions: list[QuizQuestion] = []

        point_id = point.get("id", "")
        title = point.get("title", "")
        content = point.get("content", "")
        difficulty = float(point.get("difficulty", 0.5))

        # 1. 生成一道判断题
        tf_q = self._generate_true_false(point_id, title, content, difficulty)
        questions.append(tf_q)

        # 2. 生成一道单选题
        sc_q = self._generate_single_choice(point_id, title, content, difficulty)
        questions.append(sc_q)

        # 3. 生成一道简答题
        sa_q = self._generate_short_answer(point_id, title, content, difficulty)
        questions.append(sa_q)

        return questions[:questions_per_point]

    def _generate_true_false(
        self,
        point_id: str,
        title: str,
        content: str,
        difficulty: float,
    ) -> QuizQuestion:
        """生成判断题"""
        q_id = _generate_question_id(point_id, "tf")
        is_true = random.random() > 0.4

        if is_true:
            question = f"请判断：{_generate_true_statement(title, content)}"
        else:
            question = f"请判断：{_generate_false_statement(title, content)}"

        return QuizQuestion(
            id=q_id,
            question_type=QuestionType.TRUE_FALSE,
            question=question,
            answer=is_true,
            explanation=f"{'正确' if is_true else '错误'}。知识点：{title}",
            knowledge_point_id=point_id,
            difficulty=difficulty * 0.8,
        )

    def _generate_single_choice(
        self,
        point_id: str,
        title: str,
        content: str,
        difficulty: float,
    ) -> QuizQuestion:
        """生成单选题（启发式）"""
        q_id = _generate_question_id(point_id, "sc")

        options = _generate_options(title, content)
        correct_idx = random.randint(0, min(3, len(options) - 1))

        return QuizQuestion(
            id=q_id,
            question_type=QuestionType.SINGLE_CHOICE,
            question=f"关于 '{title}'，以下哪个是正确的？",
            options=options,
            answer=chr(ord('A') + correct_idx),
            explanation=f"正确答案是 {chr(ord('A') + correct_idx)}。{content[:100]}...",
            knowledge_point_id=point_id,
            difficulty=difficulty,
        )

    def _generate_short_answer(
        self,
        point_id: str,
        title: str,
        content: str,
        difficulty: float,
    ) -> QuizQuestion:
        """生成简答题"""
        q_id = _generate_question_id(point_id, "sa")

        question_templates = [
            f"请简要说明：{title}",
            f"什么是 {title}？",
            f"请解释：{title}",
        ]

        return QuizQuestion(
            id=q_id,
            question_type=QuestionType.SHORT_ANSWER,
            question=random.choice(question_templates),
            answer=content,
            explanation=f"参考答案要点：{content[:150]}...",
            knowledge_point_id=point_id,
            difficulty=difficulty * 1.2,
        )

    def _group_into_sets(self, questions: list[QuizQuestion]) -> list[QuizSet]:
        """将题目分组为题目集（按知识点所属章节）"""
        section_groups: dict[str, list[QuizQuestion]] = {}

        for q in questions:
            # 先尝试从知识点数据（如果有）中获取章节
            # 这里简化，全部放一个题目集或每个知识点一个
            group_key = "all"
            if group_key not in section_groups:
                section_groups[group_key] = []
            section_groups[group_key].append(q)

        sets: list[QuizSet] = []
        for key, qs in section_groups.items():
            q_set = QuizSet(
                id=f"quiz_set_{key}",
                name=f"练习题集 - {key}",
                questions=qs,
            )
            sets.append(q_set)

        return sets


# 辅助函数


def _generate_question_id(point_id: str, q_type: str) -> str:
    """生成题目 ID"""
    unique = f"{point_id}_{q_type}_{random.randint(0, 9999)}"
    return f"q_{hashlib.md5(unique.encode()).hexdigest()[:8]}"


def _generate_true_statement(title: str, content: str) -> str:
    """生成正确的陈述"""
    sentences = content.replace('\n', '。').split('。')
    for s in sentences:
        s = s.strip()
        if len(s) > 10 and len(s) < 100:
            return f"{title}：{s}"
    return f"{title}是课程中的重要内容"


def _generate_false_statement(title: str, content: str) -> str:
    """生成错误的陈述"""
    return f"{title}是完全不需要学习的内容"


def _generate_options(title: str, content: str) -> list[str]:
    """生成选项（启发式）"""
    options = [
        f"{title}是一个重要的概念",
        f"{title}与课程内容无关",
        f"{title}仅在某些特定情况下有用",
        f"{title}已过时，不再需要学习",
    ]
    random.shuffle(options)
    return options
