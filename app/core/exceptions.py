"""
SmartEdu 异常定义
"""

from __future__ import annotations

from typing import Any


class SmartEduError(Exception):
    """SmartEdu 基础异常类"""

    code: int = 2000
    message: str = "Internal server error"

    def __init__(self, message: str | None = None, **kwargs: Any):
        if message:
            self.message = message
        self.kwargs = kwargs
        super().__init__(self.message)


class ValidationError(SmartEduError):
    """参数验证错误"""

    code = 1001
    message = "Validation error"


class NotFoundError(SmartEduError):
    """资源不存在错误"""

    code = 1002
    message = "Resource not found"


class AlreadyExistsError(SmartEduError):
    """资源已存在错误"""

    code = 1003
    message = "Resource already exists"


class DatabaseError(SmartEduError):
    """数据库错误"""

    code = 2001
    message = "Database error"


class AlgorithmError(SmartEduError):
    """算法错误"""

    code = 2002
    message = "Algorithm error"


class ExternalServiceError(SmartEduError):
    """外部服务错误"""

    code = 3001
    message = "External service error"
