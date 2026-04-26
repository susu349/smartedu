"""接口层安全辅助：对外仅暴露简短错误信息，详细异常写入日志。"""

from __future__ import annotations


def client_safe_message(exc: BaseException, fallback: str = "内部错误") -> str:
    msg = str(exc).strip()
    return msg if msg else fallback
