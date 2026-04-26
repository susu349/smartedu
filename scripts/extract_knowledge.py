#!/usr/bin/env python3
"""
知识抽取脚本 - 模块二使用示例

使用方法：
1. 从模块一的输出目录抽取：
   python scripts/extract_knowledge.py data/out/book_name

2. 只使用启发式规则（无需 LLM）：
   python scripts/extract_knowledge.py data/out/book_name --no-llm

3. 指定输出目录：
   python scripts/extract_knowledge.py data/out/book_name -o data/knowledge/mybook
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
    """配置日志"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def progress_callback(stage: str, done: int, total: int) -> None:
    """进度回调"""
    print(f"[{stage}] {done}/{total} ({100*done/total:.0f}%)", end="\r")
    if done == total:
        print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="SmartEdu 模块二：知识抽取",
    )
    parser.add_argument(
        "source_dir",
        help="模块一的输出目录（包含 chunks.jsonl）",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        help="输出目录",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="不使用 LLM，只使用启发式规则",
    )
    parser.add_argument(
        "-c",
        "--concurrency",
        type=int,
        help="并发数",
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

    chunks_file = source_dir / "chunks.jsonl"
    if not chunks_file.exists():
        print(f"错误: 未找到 chunks.jsonl: {chunks_file}")
        print("请先运行模块一解析 PDF。")
        return 1

    print("=" * 60)
    print("SmartEdu 模块二：知识抽取")
    print("=" * 60)
    print(f"源目录: {source_dir}")
    print(f"使用 LLM: {not args.no_llm}")
    if args.concurrency:
        print(f"并发数: {args.concurrency}")

    from app.modules.knowledge_extractor import KnowledgeExtractor

    extractor = KnowledgeExtractor(
        output_base_dir=args.output_dir,
        concurrency=args.concurrency,
        use_llm=not args.no_llm,
    )

    try:
        result = extractor.extract_from_dir(
            source_dir,
            progress_callback=progress_callback,
        )

        print()
        print("=" * 60)
        if result.success:
            print("✅ 知识抽取成功!")
            print("-" * 60)
            print(f"处理分块: {result.total_chunks}")
            print(f"抽取知识点: {result.extracted_points}")
            print(f"关系数量: {len(result.knowledge_graph.relations)}")
            print(f"耗时: {result.extract_duration_seconds:.1f} 秒")
            print("-" * 60)
            print(f"知识点列表: {result.output_dir / 'knowledge_points.jsonl'}")
            print(f"摘要: {result.output_dir / 'extract_summary.json'}")
            print("=" * 60)
            if result.knowledge_graph.points:
                print("\n示例知识点:")
                for i, point in enumerate(result.knowledge_graph.points[:5]):
                    print(f"  {i+1}. {point.title} ({point.knowledge_type.value})")
                if len(result.knowledge_graph.points) > 5:
                    print(f"  ... 还有 {len(result.knowledge_graph.points) - 5} 个")
            return 0
        else:
            print("❌ 抽取失败!")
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
