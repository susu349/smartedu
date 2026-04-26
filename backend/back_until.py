"""兼容旧 import：逻辑已迁至 src。"""

from src.pdf_processing_pipeline import process, run_pdf_pipeline
from src.section_rows_builder import build_list_data, build_section_rows

__all__ = ["process", "run_pdf_pipeline", "build_list_data", "build_section_rows"]
