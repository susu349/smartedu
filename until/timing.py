from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Iterator


@contextmanager
def time_block(log, name: str, extra: str | None = None) -> Iterator[None]:
    """
    统一的耗时统计块。
    - log: logger（需有 .info/.warning）
    - name: 模块/阶段名
    - extra: 可选补充信息（例如 taskId/pdfName）
    """
    t0 = time.perf_counter()
    try:
        yield
    finally:
        dt = time.perf_counter() - t0
        suffix = f" | {extra}" if extra else ""
        try:
            log.info("耗时 %.3fs | %s%s", dt, name, suffix)
        except Exception:
            # 不让日志问题影响主流程
            pass

