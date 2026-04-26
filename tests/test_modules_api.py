"""
模块便捷 API 测试。
"""

from __future__ import annotations


class TestModulesApi:
    """测试模块顶级 API"""

    def test_imports_work(self):
        """测试导入能正常工作"""
        from app.modules import (
            parse_pdf,
            extract_knowledge,
            generate_quizzes,
            run_full_pipeline,
        )

        # 只要能导入就通过
        assert parse_pdf is not None
        assert extract_knowledge is not None
        assert generate_quizzes is not None
        assert run_full_pipeline is not None

    def test_pdf_parser_import(self):
        """测试模块一导入"""
        from app.modules import PDFParser, ParseResult
        assert PDFParser is not None
        assert ParseResult is not None

    def test_knowledge_extractor_import(self):
        """测试模块二导入"""
        from app.modules import KnowledgeExtractor, ExtractResult
        assert KnowledgeExtractor is not None
        assert ExtractResult is not None

    def test_quiz_generator_import(self):
        """测试模块三导入"""
        from app.modules import QuizGenerator, QuizResult
        assert QuizGenerator is not None
        assert QuizResult is not None
