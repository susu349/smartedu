"""CrossEncoder 精排模型懒加载（sentence-transformers）。"""

from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=4)
def get_cross_encoder(model_id: str):
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_id)
