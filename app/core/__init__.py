# Core
"""
SmartEdu 核心基础设施。

模块：
- config - 配置管理
- exceptions - 异常定义
- logging - 日志配置
"""

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    SmartEduError,
    ValidationError,
    NotFoundError,
    AlreadyExistsError,
    DatabaseError,
    AlgorithmError,
    ExternalServiceError,
)


__all__ = [
    "Settings",
    "get_settings",
    "SmartEduError",
    "ValidationError",
    "NotFoundError",
    "AlreadyExistsError",
    "DatabaseError",
    "AlgorithmError",
    "ExternalServiceError",
]
