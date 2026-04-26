#!/usr/bin/env python3
"""
从已有的 MinerU 输出重新跑解析，跳过 OCR
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import logging
from app.modules.pdf_parser import PDFParser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def retry_parse(mineru_output_dir: str):
    """重新解析"""
    output_path = Path(mineru_output_dir)
    if not output_path.exists():
        logger.error(f"目录不存在: {output_path}")
        return

    # 找到 PDF 文件名
    md_files = list(output_path.rglob("*.md"))
    if not md_files:
        logger.error(f"未找到 Markdown 文件: {output_path}")
        return

    # 构造临时 PDF 路径（Parser需要这个做路径）
    pdf_name = output_path.name.replace("smartedu_full_", "").replace("smartedu_upload_", "") + ".pdf"
    temp_pdf = output_path.parent / pdf_name

    parser = PDFParser(output_base_dir=output_path.parent)
    logger.info(f"重新解析: {output_path}")

    result = parser.parse(
        temp_pdf,  # 实际用 skip_ocr 不会读这个
        skip_ocr=True,
        course_id=None,
    )

    if result.success:
        logger.info(f"✅ 成功！")
        logger.info(f"   分块: {result.total_chunks}")
        logger.info(f"   章节: {len(result.chapters)}")
        logger.info(f"   结果保存在: {result.output_dir}")
    else:
        logger.error(f"❌ 失败: {result.error_message}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python retry_parse.py <mineru_output_dir>")
        print("示例: python retry_parse.py /home/su/桌面/123/data/out/smartedu_full_wx0squlu")
        sys.exit(1)

    retry_parse(sys.argv[1])
