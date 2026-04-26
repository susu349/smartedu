"""
PDF 解析分块模块 - MinerU 封装
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

# 添加 MinerU 到路径
MINERU_PATH = Path.home() / "桌面" / "MinerU-master"
if str(MINERU_PATH) not in sys.path:
    sys.path.insert(0, str(MINERU_PATH))

logger = logging.getLogger(__name__)


class MinerUWrapper:
    """MinerU 封装类，提供健壮的 OCR 解析功能"""

    def __init__(
        self,
        mineru_path: Path | str = MINERU_PATH,
        log_dir: Path | str | None = None,
    ):
        """
        初始化 MinerU 封装

        Args:
            mineru_path: MinerU 安装目录
            log_dir: 日志目录
        """
        self.mineru_path = Path(mineru_path)
        self.log_dir = Path(log_dir) if log_dir else None

        if not self.mineru_path.exists():
            logger.warning(f"MinerU 路径不存在: {self.mineru_path}，将尝试使用系统命令")

        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)

        self._validate_mineru()

    def _validate_mineru(self) -> bool:
        """验证 MinerU 是否可用"""
        try:
            # 检查 mineru 命令是否可用
            result = subprocess.run(
                ["mineru", "--help"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                logger.info("MinerU 验证成功")
                return True
            else:
                logger.warning(f"MinerU 命令返回非零: {result.returncode}")
                return False
        except FileNotFoundError:
            logger.warning("MinerU 命令未找到，尝试使用 Python 模块")
            try:
                # 尝试导入 mineru 模块
                import mineru
                logger.info("MinerU Python 模块可用")
                return True
            except ImportError:
                logger.error("MinerU 不可用，既没有命令也没有模块")
                return False
        except Exception as e:
            logger.warning(f"MinerU 验证异常: {e}")
            return False

    def parse(
        self,
        pdf_path: Path | str,
        output_dir: Path | str,
        *,
        progress_callback: Callable[[str, float], None] | None = None,
        timeout: int = 1800,
        retry_on_failure: bool = True,
        max_retries: int = 3,
    ) -> Path:
        """
        使用 MinerU 解析 PDF

        Args:
            pdf_path: PDF 文件路径
            output_dir: 输出目录
            progress_callback: 进度回调函数 (stage, progress)
            timeout: 超时时间（秒）
            retry_on_failure: 是否在失败时重试
            max_retries: 最大重试次数

        Returns:
            输出目录路径

        Raises:
            PDFParseError: 解析失败时
        """
        pdf_path = Path(pdf_path)
        output_dir = Path(output_dir)

        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF 文件不存在: {pdf_path}")

        output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"开始解析 PDF: {pdf_path}")
        logger.info(f"输出目录: {output_dir}")

        if progress_callback:
            progress_callback("init", 0.01)

        last_error: Exception | None = None

        for attempt in range(max_retries):
            try:
                return self._parse_once(
                    pdf_path,
                    output_dir,
                    progress_callback=progress_callback,
                    timeout=timeout,
                    attempt=attempt + 1,
                )
            except Exception as e:
                last_error = e
                logger.warning(f"解析尝试 {attempt + 1}/{max_retries} 失败: {e}")

                if not retry_on_failure:
                    break

                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 10  # 递增等待
                    logger.info(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                    # 清理可能的残留文件
                    self._cleanup_output_dir(output_dir)

        raise PDFParseError(f"PDF 解析失败，已重试 {max_retries} 次", source_error=last_error)

    def _parse_once(
        self,
        pdf_path: Path,
        output_dir: Path,
        *,
        progress_callback: Callable[[str, float], None] | None = None,
        timeout: int,
        attempt: int,
    ) -> Path:
        """执行一次解析"""
        from .models import PDFParseError

        if progress_callback:
            progress_callback("parsing", 0.05 + (attempt - 1) * 0.02)

        # 构建 mineru 命令
        cmd = [
            "mineru",
            "-p", str(pdf_path),
            "-o", str(output_dir),
            "-b", "pipeline",
        ]

        logger.info(f"执行命令: {' '.join(cmd)}")

        start_time = time.time()

        try:
            # 使用 subprocess 执行
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            elapsed = time.time() - start_time
            logger.info(f"MinerU 执行完成，耗时 {elapsed:.1f} 秒")

            # 记录日志
            if self.log_dir:
                with open(self.log_dir / f"mineru_out_{int(time.time())}.log", "w") as f:
                    f.write(result.stdout)
                if result.stderr:
                    with open(self.log_dir / f"mineru_err_{int(time.time())}.log", "w") as f:
                        f.write(result.stderr)

            if result.returncode != 0:
                logger.error(f"MinerU 返回非零退出码: {result.returncode}")
                logger.error(f"stderr: {result.stderr[:2000]}")
                raise PDFParseError(f"MinerU 执行失败: {result.stderr[:500]}")

            # 检查输出
            stem = pdf_path.stem
            auto_dir = output_dir / stem / "auto"
            md_file = auto_dir / f"{stem}.md"

            if not md_file.exists():
                logger.warning(f"未找到预期的 Markdown 文件: {md_file}")
                # 尝试查找任何输出
                if auto_dir.exists():
                    files = list(auto_dir.iterdir())
                    if files:
                        logger.info(f"自动目录文件: {[f.name for f in files]}")

            if progress_callback:
                progress_callback("mineru_done", 0.8)

            return output_dir / stem

        except subprocess.TimeoutExpired:
            raise PDFParseError(f"PDF 解析超时（{timeout} 秒）")

    def _cleanup_output_dir(self, output_dir: Path) -> None:
        """清理输出目录中的残留文件"""
        try:
            for item in output_dir.iterdir():
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
        except Exception as e:
            logger.warning(f"清理输出目录失败: {e}")


# 向后兼容
from .models import PDFParseError
