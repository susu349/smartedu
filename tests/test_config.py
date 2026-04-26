"""
配置模块测试。
"""

from __future__ import annotations

import os
from pathlib import Path

from app.core.config import Settings, get_settings


class TestSettings:
    """测试配置"""

    def test_default_settings(self):
        """测试默认配置"""
        settings = Settings()
        assert settings.ENV == "development"
        assert settings.DEBUG is True

    def test_custom_settings_via_env(self):
        """测试通过环境变量配置"""
        os.environ["MYSQL_HOST"] = "testhost"
        os.environ["MYSQL_PORT"] = "3307"
        settings = Settings()
        assert settings.MYSQL_HOST == "testhost"
        # 清理
        if "MYSQL_HOST" in os.environ:
            del os.environ["MYSQL_HOST"]
        if "MYSQL_PORT" in os.environ:
            del os.environ["MYSQL_PORT"]

    def test_settings_singleton(self):
        """测试单例模式"""
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
