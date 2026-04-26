#!/usr/bin/env python3
"""
完整流水线脚本 - 依次运行三个模块

使用方法：
python scripts/run_pipeline.py /path/to/book.pdf

选项：
--course-id 123          课程 ID
--skip-ocr               跳过 OCR（如果已跑过）
--no-llm                 知识抽取时不使用 LLM
--questions-per-point 3  每个知识点的题目数
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# 添加项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def print_header(title: str) -> None:
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="SmartEdu 完整流水线 - 依次运行三个模块",
    )
    parser.add_argument("pdf_path", help="PDF 文件路径")
    parser.add_argument("--course-id", type=int, help="课程 ID")
    parser.add_argument("--skip-ocr", action="store_true", help="跳过 OCR")
    parser.add_argument("--no-llm", action="store_true", help="知识抽取不使用 LLM")
    parser.add_argument("--questions-per-point", type=int, default=3, help="题目/知识点")
    parser.add_argument("--base-output-dir", help="输出根目录")
    args = parser.parse_args()

    setup_logging()

    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        print(f"错误: PDF 不存在: {pdf_path}")
        return 1

    base_output = Path(args.base_output_dir) if args.base_output_dir else Path("data")

    print_header("SmartEdu 完整流水线")
    print(f"PDF: {pdf_path}")
    print()

    # 模块一：PDF 解析
    print_header("模块一：PDF 解析分块")
    from app.modules.pdf_parser import PDFParser
    parser = PDFParser(output_base_dir=base_output / "out")

    def parse_progress(stage: str, p: float) -> None:
        print(f"  [{stage}] {p:.0%}", end="\r")
        if p == 1.0:
            print()

    try:
        parse_result = parser.parse(
            pdf_path,
            skip_ocr=args.skip_ocr,
            course_id=args.course_id,
            progress_callback=parse_progress,
        )
    except Exception as e:
        print(f"❌ 模块一失败: {e}")
        import traceback
        traceback.print_exc()
        return 1

    if not parse_result.success:
        print(f"❌ 模块一失败: {parse_result.error_message}")
        return 1

    print()
    print(f"✅ 模块一完成: {parse_result.total_chunks} 个分块")
    print(f"  输出目录: {parse_result.output_dir}")

    # 模块二：知识抽取
    print_header("模块二：知识抽取")
    from app.modules.knowledge_extractor import KnowledgeExtractor
    extractor = KnowledgeExtractor(
        output_base_dir=base_output / "knowledge",
        use_llm=not args.no_llm,
    )

    def extract_progress(stage: str, done: int, total: int) -> None:
        print(f"  [{stage}] {done}/{total} ({100*done/total:.0f}%)", end="\r")
        if done == total:
            print()

    try:
        extract_result = extractor.extract_from_dir(
            parse_result.output_dir,
            progress_callback=extract_progress,
        )
    except Exception as e:
        print(f"❌ 模块二失败: {e}")
        import traceback
        traceback.print_exc()
        return 1

    if not extract_result.success:
        print(f"❌ 模块二失败: {extract_result.error_message}")
        return 1

    print()
    print(f"✅ 模块二完成: {extract_result.extracted_points} 个知识点")
    print(f"  输出目录: {extract_result.output_dir}")

    # 模块三：练习题生成
    print_header("模块三：练习题生成")
    from app.modules.quiz_generator import QuizGenerator
    generator = QuizGenerator(output_base_dir=base_output / "quiz")

    def quiz_progress(stage: str, done: int, total: int) -> None:
        print(f"  [{stage}] {done}/{total} ({100*done/total:.0f}%)", end="\r")
        if done == total:
            print()

    try:
        quiz_result = generator.generate_from_dir(
            extract_result.output_dir,
            progress_callback=quiz_progress,
        )
    except Exception as e:
        print(f"❌ 模块三失败: {e}")
        import traceback
        traceback.print_exc()
        return 1

    if not quiz_result.success:
        print(f"❌ 模块三失败: {quiz_result.error_message}")
        return 1

    print()
    print(f"✅ 模块三完成: {quiz_result.generated_questions} 个题目")
    print(f"  输出目录: {quiz_result.output_dir}")

    # 总结
    print_header("流水线完成")
    print()
    print(f"模块一 - PDF 解析: {parse_result.total_chunks} 个分块")
    print(f"           输出: {parse_result.output_dir}")
    print()
    print(f"模块二 - 知识抽取: {extract_result.extracted_points} 个知识点")
    print(f"           输出: {extract_result.output_dir}")
    print()
    print(f"模块三 - 练习题生成: {quiz_result.generated_questions} 个题目")
    print(f"           输出: {quiz_result.output_dir}")
    print()
    print("=" * 60)
    print("  🎉 完整流水线运行成功！")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
