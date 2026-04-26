#!/usr/bin/env python3
"""
练习题生成脚本 - 模块三使用示例

使用方法：
1. 从模块二的输出目录生成题目：
   python scripts/generate_quizzes.py data/knowledge/mybook

2. 指定输出目录：
   python scripts/generate_quizzes.py data/knowledge/mybook -o data/quiz/mybook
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


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def progress_callback(stage: str, done: int, total: int) -> None:
    print(f"[{stage}] {done}/{total} ({100*done/total:.0f}%)", end="\r")
    if done == total:
        print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="SmartEdu 模块三：练习题生成",
    )
    parser.add_argument(
        "source_dir",
        help="模块二的输出目录（包含 knowledge_points.jsonl）",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        help="输出目录",
    )
    parser.add_argument(
        "-n",
        "--num-per-point",
        type=int,
        default=3,
        help="每个知识点生成题目数量",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="详细日志",
    )
    args = parser.parse_args()

    setup_logging(args.verbose)

    source_dir = Path(args.source_dir)
    if not source_dir.exists():
        print(f"错误: 目录不存在: {source_dir}")
        return 1

    points_file = source_dir / "knowledge_points.jsonl"
    if not points_file.exists():
        print(f"错误: 未找到 knowledge_points.jsonl: {points_file}")
        print("请先运行模块二进行知识抽取。")
        return 1

    print("=" * 60)
    print("SmartEdu 模块三：练习题生成")
    print("=" * 60)
    print(f"源目录: {source_dir}")
    print(f"题目/知识点: {args.num_per_point}")

    from app.modules.quiz_generator import QuizGenerator

    generator = QuizGenerator(output_base_dir=args.output_dir)

    try:
        result = generator.generate_from_dir(
            source_dir,
            progress_callback=progress_callback,
        )

        print()
        print("=" * 60)
        if result.success:
            print("✅ 练习题生成成功!")
            print("-" * 60)
            print(f"知识点数: {result.total_points}")
            print(f"题目数量: {result.generated_questions}")
            print(f"耗时: {result.generate_duration_seconds:.1f} 秒")
            print("-" * 60)
            print(f"题目文件: {result.output_dir / 'quiz_questions.jsonl'}")
            print(f"摘要: {result.output_dir / 'quiz_summary.json'}")
            print("=" * 60)
            if result.all_questions:
                print("\n示例题目:")
                for i, q in enumerate(result.all_questions[:5]):
                    type_display = {
                        "single_choice": "单选题",
                        "multiple_choice": "多选题",
                        "true_false": "判断题",
                        "short_answer": "简答题",
                    }.get(q.question_type.value, q.question_type.value)
                    print(f"  {i+1}. [{type_display}] {q.question[:60]}...")
                if len(result.all_questions) > 5:
                    print(f"  ... 还有 {len(result.all_questions) - 5} 个")
            return 0
        else:
            print("❌ 生成失败!")
            print(f"错误: {result.error_message}")
            return 1
    except KeyboardInterrupt:
        print()
        print("⚠️ 用户中断")
        return 130
    except Exception as e:
        print()
        print("❌ 异常:")
        print(f"  {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
