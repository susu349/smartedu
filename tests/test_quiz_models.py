"""
模块三数据模型测试。
"""

from __future__ import annotations

from app.modules.quiz_generator.models import (
    QuizQuestion,
    QuestionType,
    QuizSet,
    QuizResult,
)


class TestQuizQuestion:
    """测试题目模型"""

    def test_create_true_false(self):
        """测试创建判断题"""
        q = QuizQuestion(
            id="q_tf_001",
            question_type=QuestionType.TRUE_FALSE,
            question="1+1=2 吗？",
            answer=True,
            explanation="是的，1+1=2",
            difficulty=0.3
        )

        assert q.id == "q_tf_001"
        assert q.question_type == QuestionType.TRUE_FALSE

    def test_create_single_choice(self):
        """测试创建单选题"""
        q = QuizQuestion(
            id="q_sc_001",
            question_type=QuestionType.SINGLE_CHOICE,
            question="1+1=?",
            options=["1", "2", "3", "4"],
            answer="1",  # "B"
            explanation="1+1=2",
            difficulty=0.3
        )

        assert q.options == ["1", "2", "3", "4"]

    def test_check_answer_true_false(self):
        """测试检查判断题答案"""
        q = QuizQuestion(
            id="test_tf",
            question_type=QuestionType.TRUE_FALSE,
            question="测试",
            answer=True
        )

        is_correct, _ = q.check_answer(True)
        assert is_correct is True

        is_correct, _ = q.check_answer(False)
        assert is_correct is False

    def test_to_dict_from_dict(self):
        """测试序列化"""
        q = QuizQuestion(
            id="test_q",
            question_type=QuestionType.SHORT_ANSWER,
            question="请简述？",
            answer="答案内容"
        )

        data = q.to_dict()
        q2 = QuizQuestion.from_dict(data)

        assert q.id == q2.id
        assert q.question_type == q2.question_type


class TestQuizSet:
    """测试题目集"""

    def test_create_set(self):
        """测试创建题目集"""
        q1 = QuizQuestion(id="q1", question_type=QuestionType.TRUE_FALSE, question="测试1", answer=True)
        q2 = QuizQuestion(id="q2", question_type=QuestionType.SINGLE_CHOICE, question="测试2", answer="0")

        quiz_set = QuizSet(
            id="set_001",
            name="测试题目集",
            questions=[q1, q2],
            source_knowledge_point_ids=["kp1", "kp2"]
        )

        assert len(quiz_set.questions) == 2
