"""文本向量（与 env 中 EMBEDDING_MODEL_ID / EMBEDDING_MODEL_PATH 一致）。"""

from __future__ import annotations

import os

_model = None


def embed_texts(texts: list[str]) -> list[list[float]]:
    """返回与 KB_VECTOR_DIM 一致的向量列表（SentenceTransformer）。"""
    if not texts:
        return []
    global _model
    from sentence_transformers import SentenceTransformer

    from env.settings import get_settings, resolve_embedding_load_source

    s = get_settings()
    dim = s.kb_vector_dim
    if _model is None:
        # 允许仅用 CPU，避免无 GPU 环境 import 失败
        device = os.environ.get("KB_EMBED_DEVICE", "cpu")
        _model = SentenceTransformer(resolve_embedding_load_source(), device=device)
    emb = _model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    out = emb.tolist()
    for v in out:
        if len(v) != dim:
            raise RuntimeError(
                f"嵌入维度 {len(v)} 与 KB_VECTOR_DIM={dim} 不一致，请调整 .env 中 KB_VECTOR_DIM 或换模型"
            )
    return out


def embed_one(text: str) -> list[float]:
    return embed_texts([text])[0]
