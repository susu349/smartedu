#!/usr/bin/env python3
"""
PDF 解析脚本 - 模块一使用示例

使用方法：
1. 解析一个 PDF:
   python scripts/parse_pdf.py /path/to/your/book.pdf

2. 解析并指定课程 ID:
   python scripts/parse_pdf.py /path/to/your/book.pdf --course-id 123

3. 跳过 OCR（复用已有结果）:
   python scripts/parse_pdf.py /path/to/your/book.pdf --skip-ocr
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
    """配置日志"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def progress_callback(stage: str, progress: float) -> None:
    """进度回调"""
    print(f"[{stage}] 进度: {progress:.0%}", end="\r")
    if progress == 1.0:
        print()


def main() -> int:
    """主函数"""
    parser = argparse.ArgumentParser(
        description="SmartEdu PDF 解析模块 - 将 PDF 转换为可检索分块",
    )
    parser.add_argument(
        "pdf_path",
        help="PDF 文件路径",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        help="输出目录（默认: data/out）",
    )
    parser.add_argument(
        "--course-id",
        type=int,
        help="课程 ID，用于生成输出目录名",
    )
    parser.add_argument(
        "--skip-ocr",
        action="store_true",
        help="跳过 OCR（使用已有解析结果）",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="显示详细日志",
    )
    args = parser.parse_args()

    if args.verbose:
        setup_logging()
        logging.getLogger().setLevel(logging.DEBUG)
    else:
        setup_logging()

    pdf_path = Path(args.pdf_path)
    if not pdf_path.exists():
        print(f"错误: PDF 文件不存在: {pdf_path}")
        return 1

    print("=" * 60)
    print("SmartEdu PDF 解析分块模块")
    print("=" * 60)
    print(f"PDF 路径: {pdf_path}")

    # 延迟导入，以确保路径已设置
    from app.modules.pdf_parser import PDFParser, ParseResult

    parser = PDFParser(
        output_base_dir=args.output_dir,
    )

    try:
        print("开始解析...")
        result = parser.parse(
            pdf_path,
            skip_ocr=args.skip_ocr,
            progress_callback=progress_callback,
            course_id=args.course_id,
        )

        print()
        print("=" * 60)
        if result.success:
            print("✅ 解析成功!")
            print("-" * 60)
            print(f"输出目录: {result.output_dir}")
            print(f"Markdown: {result.markdown_path}")
            print(f"总分块数: {result.total_chunks}")
            print(f"总章节数: {len(result.chapters)}")
            print(f"总页数: {result.total_pages}")
            print(f"耗时: {result.parse_duration_seconds:.1f} 秒")
            print("-" * 60)
            print("生成的文件:")
            print(f"  - {result.output_dir / 'parse_summary.json'}")
            print(f"  - {result.output_dir / 'chunks.jsonl'}")
            print(f"  - {result.output_dir / 'chapters.json'}")
            print("=" * 60)
            return 0
        else:
            print("❌ 解析失败!")
            print(f"错误信息: {result.error_message}")
            return 1

    except KeyboardInterrupt:
        print()
        print("⚠️  用户中断")
        return 130
    except Exception as e:
        print()
        print("❌ 解析异常:")
        print(f"  {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
