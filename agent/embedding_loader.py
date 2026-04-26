"""SentenceTransformer 按路径/id 缓存加载。"""

from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=8)
def get_sentence_transformer(model_source: str, *, trust_remote_code: bool = True):
    """
    model_source：本地权重目录（绝对路径字符串）或 Hub 模型 id。
    同一 source 进程内只构造一次。
    """
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_source, trust_remote_code=trust_remote_code)
