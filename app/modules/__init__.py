# SmartEdu Modules
"""
SmartEdu 模块库。

快速使用：
    from app.modules import run_full_pipeline
    result = run_full_pdf("/path/to/book.pdf")

或分步使用：
    from app.modules import parse_pdf, extract_knowledge, generate_quizzes
    parse_result = parse_pdf("/path/to/book.pdf")
    extract_result = extract_knowledge(parse_result.output_dir)
    quiz_result = generate_quizzes(extract_result.output_dir)
"""

from pathlib import Path
from datetime import datetime
from typing import Any


# 导入各模块
from app.modules.pdf_parser import (
    PDFParser,
    ParseResult,
    Chunk,
    ChunkType,
)

from app.modules.knowledge_extractor import (
    KnowledgeExtractor,
    ExtractResult,
    KnowledgePoint,
)

from app.modules.quiz_generator import (
    QuizGenerator,
    QuizResult,
    QuizQuestion,
)

from app.core.config import get_settings


def parse_pdf(
    pdf_path: Path | str,
    course_id: int | None = None,
    skip_ocr: bool = False,
    output_base_dir: Path | str | None = None,
    progress_callback: Any = None,
) -> ParseResult:
    """
    解析 PDF（模块一）。

    便捷方法：
        result = parse_pdf("/path/to/book.pdf")
        print(f"分块数: {result.total_chunks}")
    """
    settings = get_settings()
    out_dir = output_base_dir or settings.DATA_DIR / "out"
    parser = PDFParser(output_base_dir=out_dir)
    return parser.parse(
        str(pdf_path),
        skip_ocr=skip_ocr,
        course_id=course_id,
        progress_callback=progress_callback
    )


def extract_knowledge(
    source_dir: Path | str,
    use_llm: bool = True,
    concurrency: int = 6,
    output_base_dir: Path | str | None = None,
    progress_callback: Any = None,
) -> ExtractResult:
    """
    抽取知识（模块二）。

    便捷方法：
        result = extract_knowledge("/path/to/module_one/output")
        print(f"知识点数: {result.extracted_points}")
    """
    settings = get_settings()
    out_dir = output_base_dir or settings.DATA_DIR / "knowledge"
    extractor = KnowledgeExtractor(
        output_base_dir=out_dir,
        use_llm=use_llm,
        concurrency=concurrency
    )
    return extractor.extract_from_dir(str(source_dir), progress_callback=progress_callback)


def generate_quizzes(
    source_dir: Path | str,
    questions_per_point: int = 3,
    output_base_dir: Path | str | None = None,
    progress_callback: Any = None,
) -> QuizResult:
    """
    生成题目（模块三）。

    便捷方法：
        result = generate_quizzes("/path/to/module_two/output")
        print(f"题目数: {result.generated_questions}")
    """
    settings = get_settings()
    out_dir = output_base_dir or settings.DATA_DIR / "quiz"
    generator = QuizGenerator(output_base_dir=out_dir)
    return generator.generate_from_dir(
        str(source_dir),
        progress_callback=progress_callback
    )


class FullPipelineResult:
    """完整流水线结果"""
    def __init__(self, parse_result, extract_result, quiz_result, total_time):
        self.parse = parse_result
        self.extract = extract_result
        self.quiz = quiz_result
        self.total_time_seconds = total_time

    @property
    def success(self) -> bool:
        return self.parse.success and self.extract.success and self.quiz.success

    @property
    def summary(self) -> str:
        return (
            f"分块: {self.parse.total_chunks}, "
            f"知识点: {self.extract.extracted_points}, "
            f"题目: {self.quiz.generated_questions}, "
            f"耗时: {self.total_time_seconds:.1f}秒"
        )


def run_full_pipeline(
    pdf_path: Path | str,
    course_id: int | None = None,
    use_llm: bool = True,
    questions_per_point: int = 3,
) -> FullPipelineResult:
    """
    运行完整流水线（三个模块依次运行）。

    使用：
        result = run_full_pipeline("/path/to/book.pdf", course_id=123)
        print(f"成功: {result.success}")
        print(result.summary)
    """
    start_time = datetime.now()

    print("[1/3] 解析 PDF...")
    parse_result = parse_pdf(pdf_path, course_id=course_id)
    if not parse_result.success:
        raise RuntimeError(f"PDF 解析失败: {parse_result.error_message}")

    print(f"      完成！分块数: {parse_result.total_chunks}")

    print("[2/3] 抽取知识...")
    extract_result = extract_knowledge(parse_result.output_dir, use_llm=use_llm)
    if not extract_result.success:
        raise RuntimeError(f"知识抽取失败: {extract_result.error_message}")

    print(f"      完成！知识点数: {extract_result.extracted_points}")

    print("[3/3] 生成题目...")
    quiz_result = generate_quizzes(
        extract_result.output_dir,
        questions_per_point=questions_per_point
    )
    if not quiz_result.success:
        raise RuntimeError(f"题目生成失败: {quiz_result.error_message}")

    print(f"      完成！题目数: {quiz_result.generated_questions}")

    total_time = (datetime.now() - start_time).total_seconds()

    result = FullPipelineResult(parse_result, extract_result, quiz_result, total_time)

    print()
    print("="*60)
    print(f"  完整流水线成功！")
    print(f"  {result.summary}")
    print("="*60)

    return result


__all__ = [
    # 便捷函数
    "parse_pdf",
    "extract_knowledge",
    "generate_quizzes",
    "run_full_pipeline",

    # 模块一
    "PDFParser",
    "ParseResult",
    "Chunk",
    "ChunkType",

    # 模块二
    "KnowledgeExtractor",
    "ExtractResult",
    "KnowledgePoint",

    # 模块三
    "QuizGenerator",
    "QuizResult",
    "QuizQuestion",
]
