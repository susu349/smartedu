"""Elasticsearch：kb_chunks / kb_cards 索引与写入。"""

from __future__ import annotations

from typing import Any

from env.settings import get_settings

_es_client: Any = None


def es_enabled() -> bool:
    s = get_settings()
    return bool(s.kb_es_hosts)


def get_es():
    global _es_client
    if not es_enabled():
        return None
    if _es_client is not None:
        return _es_client
    from elasticsearch import Elasticsearch

    s = get_settings()
    hosts = [h.strip() for h in (s.kb_es_hosts or "").split(",") if h.strip()]
    auth = None
    if s.kb_es_user and s.kb_es_password:
        auth = (s.kb_es_user, s.kb_es_password)
    _es_client = Elasticsearch(hosts, basic_auth=auth, request_timeout=60)
    return _es_client


CHUNKS_MAPPING: dict[str, Any] = {
    "mappings": {
        "properties": {
            "chunk_id": {"type": "long"},
            "book_id": {"type": "long"},
            "course_id": {"type": "long"},
            "chapter_id": {"type": "integer"},
            "section_id": {"type": "integer"},
            "domain_path": {"type": "keyword"},
            "section_title": {"type": "text"},
            "text": {"type": "text"},
        }
    }
}

CARDS_MAPPING: dict[str, Any] = {
    "mappings": {
        "properties": {
            "concept_id": {"type": "long"},
            "book_id": {"type": "long"},
            "course_id": {"type": "long"},
            "domain_path": {"type": "keyword"},
            "canonical_name": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
            "aliases": {"type": "keyword"},
            "summary_text": {"type": "text"},
            "definition_text": {"type": "text"},
            "explanation_text": {"type": "text"},
            "pitfalls_text": {"type": "text"},
            "extensions_text": {"type": "text"},
            "full_card_text": {"type": "text"},
        }
    }
}


def ensure_indices() -> None:
    es = get_es()
    if es is None:
        return
    s = get_settings()
    for name, body in (
        (s.kb_es_index_chunks, CHUNKS_MAPPING),
        (s.kb_es_index_cards, CARDS_MAPPING),
    ):
        if not es.indices.exists(index=name):
            # elasticsearch-py 8.x：用 mappings 参数而非 body
            es.indices.create(index=name, mappings=body.get("mappings", {}))


def index_chunk(
    *,
    chunk_id: int,
    book_id: int,
    course_id: int,
    chapter_id: int,
    section_id: int,
    domain_path: str,
    section_title: str,
    text: str,
) -> None:
    es = get_es()
    if es is None:
        return
    ensure_indices()
    s = get_settings()
    doc = {
        "chunk_id": chunk_id,
        "book_id": book_id,
        "course_id": course_id,
        "chapter_id": chapter_id,
        "section_id": section_id,
        "domain_path": domain_path,
        "section_title": section_title,
        "text": text,
    }
    es.index(index=s.kb_es_index_chunks, id=str(chunk_id), document=doc)


def index_card(
    *,
    concept_id: int,
    book_id: int,
    course_id: int,
    domain_path: str,
    canonical_name: str,
    aliases: list[str],
    summary_text: str,
    definition_text: str,
    explanation_text: str,
    pitfalls_text: str,
    extensions_text: str,
    full_card_text: str,
) -> None:
    es = get_es()
    if es is None:
        return
    ensure_indices()
    s = get_settings()
    doc = {
        "concept_id": concept_id,
        "book_id": book_id,
        "course_id": course_id,
        "domain_path": domain_path,
        "canonical_name": canonical_name,
        "aliases": aliases[:100],
        "summary_text": summary_text,
        "definition_text": definition_text,
        "explanation_text": explanation_text,
        "pitfalls_text": pitfalls_text,
        "extensions_text": extensions_text,
        "full_card_text": full_card_text,
    }
    es.index(index=s.kb_es_index_cards, id=str(concept_id), document=doc)


def search_chunks(*, query: str, size: int = 10) -> list[dict[str, Any]]:
    es = get_es()
    if es is None:
        return []
    ensure_indices()
    s = get_settings()
    resp = es.search(
        index=s.kb_es_index_chunks,
        query={"multi_match": {"query": query, "fields": ["text", "section_title"]}},
        size=size,
    )
    hits = resp.get("hits", {}).get("hits", [])
    return [{"id": h["_id"], "score": h.get("_score"), "source": h.get("_source", {})} for h in hits]


def search_cards(*, query: str, size: int = 10) -> list[dict[str, Any]]:
    es = get_es()
    if es is None:
        return []
    ensure_indices()
    s = get_settings()
    resp = es.search(
        index=s.kb_es_index_cards,
        query={
            "multi_match": {
                "query": query,
                "fields": [
                    "canonical_name",
                    "summary_text",
                    "full_card_text",
                    "aliases",
                ],
            }
        },
        size=size,
    )
    hits = resp.get("hits", {}).get("hits", [])
    return [{"id": h["_id"], "score": h.get("_score"), "source": h.get("_source", {})} for h in hits]
