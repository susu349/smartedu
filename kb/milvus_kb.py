"""Milvus：切片与概念向量集合 upsert / 相似检索。"""

from __future__ import annotations

from typing import Any

from env.settings import get_settings

_connected = False


def milvus_enabled() -> bool:
    s = get_settings()
    return bool(s.kb_milvus_uri)


def _connect() -> None:
    global _connected
    if _connected:
        return
    from pymilvus import connections

    s = get_settings()
    token = s.kb_milvus_token or ""
    connections.connect(
        alias="default",
        uri=s.kb_milvus_uri,
        token=token if token else None,
    )
    _connected = True


def _ensure_chunk_collection() -> Any:
    from pymilvus import (
        Collection,
        CollectionSchema,
        DataType,
        FieldSchema,
        utility,
    )

    _connect()
    s = get_settings()
    name = s.kb_milvus_collection_chunks
    dim = s.kb_vector_dim
    if utility.has_collection(name):
        return Collection(name)
    fields = [
        FieldSchema(name="chunk_id", dtype=DataType.INT64, is_primary=True, auto_id=False),
        FieldSchema(name="book_id", dtype=DataType.INT64),
        FieldSchema(name="course_id", dtype=DataType.INT64),
        FieldSchema(name="domain_id", dtype=DataType.INT64),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dim),
    ]
    schema = CollectionSchema(fields, description="kb chunk vectors")
    col = Collection(name, schema)
    col.create_index(
        field_name="embedding",
        index_params={
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 1024},
        },
    )
    col.load()
    return col


def _ensure_concept_collection() -> Any:
    from pymilvus import (
        Collection,
        CollectionSchema,
        DataType,
        FieldSchema,
        utility,
    )

    _connect()
    s = get_settings()
    name = s.kb_milvus_collection_concepts
    dim = s.kb_vector_dim
    if utility.has_collection(name):
        return Collection(name)
    fields = [
        FieldSchema(name="concept_id", dtype=DataType.INT64, is_primary=True, auto_id=False),
        FieldSchema(name="domain_id", dtype=DataType.INT64),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=dim),
    ]
    schema = CollectionSchema(fields, description="kb concept vectors")
    col = Collection(name, schema)
    col.create_index(
        field_name="embedding",
        index_params={
            "metric_type": "COSINE",
            "index_type": "IVF_FLAT",
            "params": {"nlist": 1024},
        },
    )
    col.load()
    return col


def upsert_chunk_vector(
    *,
    chunk_id: int,
    book_id: int,
    course_id: int,
    domain_id: int,
    embedding: list[float],
) -> None:
    if not milvus_enabled():
        return
    col = _ensure_chunk_collection()
    s = get_settings()
    if len(embedding) != s.kb_vector_dim:
        raise ValueError(
            f"embedding dim {len(embedding)} != KB_VECTOR_DIM {s.kb_vector_dim}"
        )
    # pymilvus 2.4 upsert: list of dict rows
    col.upsert(
        [
            {
                "chunk_id": chunk_id,
                "book_id": book_id,
                "course_id": course_id,
                "domain_id": domain_id,
                "embedding": embedding,
            }
        ]
    )
    col.flush()


def search_similar_chunks(
    *, embedding: list[float], top_k: int = 10, book_id: int | None = None
) -> list[dict[str, Any]]:
    if not milvus_enabled():
        return []
    col = _ensure_chunk_collection()
    s = get_settings()
    if len(embedding) != s.kb_vector_dim:
        raise ValueError("embedding dim mismatch")
    expr = None
    if book_id is not None:
        expr = f"book_id == {int(book_id)}"
    res = col.search(
        data=[embedding],
        anns_field="embedding",
        param={"metric_type": "COSINE", "params": {"nprobe": 16}},
        limit=top_k,
        expr=expr,
        output_fields=["chunk_id", "book_id", "course_id", "domain_id"],
    )
    out: list[dict[str, Any]] = []
    for hits in res:
        for h in hits:
            ent = getattr(h, "entity", None) or {}
            if hasattr(ent, "get"):
                gd = ent
            else:
                gd = {}
            cid = gd.get("chunk_id") if hasattr(gd, "get") else None
            if cid is None:
                cid = getattr(h, "id", None)
            out.append(
                {
                    "chunk_id": cid,
                    "distance": float(h.distance),
                    "book_id": gd.get("book_id") if hasattr(gd, "get") else None,
                    "course_id": gd.get("course_id") if hasattr(gd, "get") else None,
                    "domain_id": gd.get("domain_id") if hasattr(gd, "get") else None,
                }
            )
    return out


def upsert_concept_vector(*, concept_id: int, domain_id: int, embedding: list[float]) -> None:
    if not milvus_enabled():
        return
    col = _ensure_concept_collection()
    s = get_settings()
    if len(embedding) != s.kb_vector_dim:
        raise ValueError(
            f"embedding dim {len(embedding)} != KB_VECTOR_DIM {s.kb_vector_dim}"
        )
    col.upsert(
        [{"concept_id": concept_id, "domain_id": domain_id, "embedding": embedding}]
    )
    col.flush()


def search_similar_concepts(
    *, embedding: list[float], top_k: int = 10, domain_id: int | None = None
) -> list[dict[str, Any]]:
    if not milvus_enabled():
        return []
    col = _ensure_concept_collection()
    s = get_settings()
    if len(embedding) != s.kb_vector_dim:
        raise ValueError("embedding dim mismatch")
    expr = None
    if domain_id is not None:
        expr = f"domain_id == {int(domain_id)}"
    res = col.search(
        data=[embedding],
        anns_field="embedding",
        param={"metric_type": "COSINE", "params": {"nprobe": 16}},
        limit=top_k,
        expr=expr,
        output_fields=["concept_id", "domain_id"],
    )
    out: list[dict[str, Any]] = []
    for hits in res:
        for h in hits:
            ent = getattr(h, "entity", None) or {}
            gd = ent if hasattr(ent, "get") else {}
            ccid = gd.get("concept_id") if hasattr(gd, "get") else None
            if ccid is None:
                ccid = getattr(h, "id", None)
            out.append(
                {
                    "concept_id": ccid,
                    "distance": float(h.distance),
                    "domain_id": gd.get("domain_id") if hasattr(gd, "get") else None,
                }
            )
    return out
