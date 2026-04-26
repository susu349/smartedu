# Quiz Generator Module
"""
模块三：练习题生成与解答

基于知识点生成自测题目和解答。

主要组件：
- QuizQuestion - 题目
- QuizSet - 题目集
- QuizGenerator - 生成器
- QuizResult - 结果
"""

from .quiz_generator import (
    QuizQuestion,
    QuizSet,
    QuizResult,
    QuizGenerator,
    QuestionType,
)

__all__ = [
    "QuizQuestion",
    "QuizSet",
    "QuizResult",
    "QuizGenerator",
    "QuestionType",
]
