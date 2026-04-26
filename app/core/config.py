"""
SmartEdu 配置管理
使用 pydantic-settings 进行配置管理
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """应用配置"""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # 运行环境
    ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = True

    # API 配置
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    SECRET_KEY: str = "your-secret-key-here-change-in-production"

    # 项目信息
    PROJECT_NAME: str = "SmartEdu"
    VERSION: str = "2.0.0"

    # 路径配置
    DATA_DIR: Path = PROJECT_ROOT / "data"
    LOG_DIR: Path = PROJECT_ROOT / "logs"
    PDF_UPLOAD_DIR: Path = PROJECT_ROOT / "data" / "pdf"
    WEBUI_DIR: Path = PROJECT_ROOT / "webui"

    # 数据库配置
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "123456"
    MYSQL_DATABASE: str = "smart"
    MYSQL_CHARSET: str = "utf8mb4"

    # 数据库连接池配置
    MYSQL_POOL_SIZE: int = 10
    MYSQL_POOL_RECYCLE: int = 3600
    MYSQL_POOL_TIMEOUT: int = 30

    # 日志配置
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    DEBUG_API_BODY: bool = False

    # Hugging Face 配置
    HF_ENDPOINT: str = "https://hf-mirror.com"
    HF_HOME: str = "~/.cache/huggingface"
    EMBEDDING_MODEL_ID: str = "BAAI/bge-m3"
    EMBEDDING_MODEL_PATH: str | None = None

    # LLM 配置
    API: str | None = None
    BASE_URL: str | None = None
    MODEL: str | None = None
    DE_API: str | None = None
    DE_URL: str | None = None
    DE_MODEL: str | None = None

    # LLM Thinking 配置
    LLM_LOCATOR_ENABLE_THINKING: bool = False
    LLM_TITLE_ENABLE_THINKING: bool = True
    LLM_KNOWLEDGE_ENABLE_THINKING: bool = True

    # 目录抽取配置
    TITLE_MD_MAX_CHARS: int = 120000

    # 切片定位配置
    SECTION_LOCATOR_USE_LLM: bool = False
    SECTION_LOCATOR_USE_EMBEDDING: bool = False
    SECTION_LOCATOR_EMBED_MIN_SIMILARITY: float = 0.38

    # 知识点抽取配置
    KNOWLEDGE_CONCURRENCY: int = 6
    KNOWLEDGE_MAX_CHUNKS: int | None = None
    KNOWLEDGE_SKIP_REVIEW: bool = False
    KNOWLEDGE_NO_CHECKPOINT: bool = False

    # Elasticsearch 配置
    KB_ES_HOSTS: str = ""
    KB_ES_USER: str = ""
    KB_ES_PASSWORD: str = ""
    KB_ES_INDEX_CHUNKS: str = "kb_chunks"
    KB_ES_INDEX_CARDS: str = "kb_cards"

    # Milvus 配置
    KB_MILVUS_URI: str = ""
    KB_MILVUS_TOKEN: str = ""
    KB_MILVUS_COLLECTION_CHUNKS: str = "kb_chunk_vec"
    KB_MILVUS_COLLECTION_CONCEPTS: str = "kb_concept_vec"
    KB_VECTOR_DIM: int = 1024
    KB_EMBED_DEVICE: str = "cpu"
    KB_MERGE_COSINE_MAX_DIST: float = 0.12

    @property
    def DATABASE_URL(self) -> str:
        """构建数据库连接 URL"""
        return (
            f"mysql+asyncmy://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )

    @property
    def is_development(self) -> bool:
        """是否开发环境"""
        return self.ENV == "development"

    @property
    def is_production(self) -> bool:
        """是否生产环境"""
        return self.ENV == "production"

    def ensure_dirs(self) -> None:
        """确保必要的目录存在"""
        for dir_path in [self.DATA_DIR, self.LOG_DIR, self.PDF_UPLOAD_DIR]:
            dir_path.mkdir(parents=True, exist_ok=True)


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()
