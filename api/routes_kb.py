"""知识库 API：概念查询、全文检索、语义检索、推荐、学习事件、切片入库。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from kb import kb_mysql
from kb.embeddings import embed_one
from kb.es_kb import ensure_indices, search_cards, search_chunks
from kb.index_service import ingest_chunk_review
from kb.learner_reco import greedy_recommend
from kb.milvus_kb import search_similar_chunks
from model.schemas import (
    KbIngestChunkRequest,
    KbLearnEventRequest,
    KbRecommendRequest,
    KbSearchResponse,
)
from security_logging.logger_factory import get_logger

router = APIRouter(prefix="/kb", tags=["knowledge_base"])
log = get_logger(__name__)


@router.post("/indices/init")
async def kb_indices_init() -> dict[str, Any]:
    try:
        ensure_indices()
        return {"code": 200, "msg": "ok", "data": {"elasticsearch": True}}
    except Exception as e:
        log.exception("ES init failed")
        return {"code": 500, "msg": str(e), "data": None}


@router.post("/ingest/chunk")
async def kb_ingest_chunk(req: KbIngestChunkRequest) -> dict[str, Any]:
    try:
        out = await ingest_chunk_review(
            book_title=req.bookTitle,
            book_source_path=req.bookSourcePath,
            course_id=req.courseId,
            course_name=req.courseName or f"course_{req.courseId}",
            chapter_id=req.chapterId,
            section_id=req.sectionId,
            section_title=req.sectionTitle,
            chunk_index=req.chunkIndex,
            md_path=req.mdPath,
            plain_text=req.plainText,
            review_json=req.reviewJson,
            result_json=req.resultJson,
            domain_id=req.domainId,
            domain_path=req.domainPath,
            model=req.model,
            prompt_version=req.promptVersion,
        )
        return {"code": 200, "msg": "ok", "data": out}
    except Exception as e:
        log.exception("ingest chunk failed")
        return {"code": 500, "msg": str(e), "data": None}


@router.get("/concept/{concept_id}")
async def kb_get_concept(concept_id: int) -> dict[str, Any]:
    row = await kb_mysql.kb_get_concept(concept_id=concept_id)
    if not row:
        return {"code": 404, "msg": "not found", "data": None}
    return {"code": 200, "msg": "ok", "data": row}


@router.get("/search/text", response_model=KbSearchResponse)
async def kb_search_text(
    q: str,
    scope: str = "all",
    size: int = 10,
) -> KbSearchResponse:
    q = (q or "").strip()
    if not q:
        return KbSearchResponse(code=400, msg="empty query", data=[])
    chunks: list[dict[str, Any]] = []
    cards: list[dict[str, Any]] = []
    if scope in ("all", "chunk"):
        chunks = search_chunks(query=q, size=size)
    if scope in ("all", "card"):
        cards = search_cards(query=q, size=size)
    return KbSearchResponse(
        code=200,
        msg="ok",
        data=[{"type": "chunk", "hits": chunks}, {"type": "card", "hits": cards}],
    )


@router.get("/search/semantic")
async def kb_search_semantic(
    q: str,
    top_k: int = 10,
    book_id: int | None = None,
) -> dict[str, Any]:
    q = (q or "").strip()
    if not q:
        return {"code": 400, "msg": "empty query", "data": None}
    try:
        vec = embed_one(q[:2000])
        hits = search_similar_chunks(embedding=vec, top_k=top_k, book_id=book_id)
        return {"code": 200, "msg": "ok", "data": {"hits": hits}}
    except Exception as e:
        log.exception("semantic search failed")
        return {"code": 500, "msg": str(e), "data": None}


@router.post("/recommend")
async def kb_recommend(req: KbRecommendRequest) -> dict[str, Any]:
    try:
        items = await greedy_recommend(
            learner_id=req.learnerId,
            concept_ids=req.seedConceptIds,
            budget=req.budget,
            alpha=req.alpha,
            beta=req.beta,
            gamma=req.gamma,
            expand_milvus=True,
            domain_id=req.domainId,
        )
        return {"code": 200, "msg": "ok", "data": {"items": items}}
    except Exception as e:
        log.exception("recommend failed")
        return {"code": 500, "msg": str(e), "data": None}


@router.post("/learn/event")
async def kb_learn_event(req: KbLearnEventRequest) -> dict[str, Any]:
    try:
        await kb_mysql.kb_insert_learner_event(
            learner_id=req.learnerId,
            event_type=req.eventType,
            chunk_id=req.chunkId,
            concept_id=req.conceptId,
        )
        if req.conceptId:
            delta = 0
            mast: float | None = None
            if req.eventType == "view":
                delta = 1
            elif req.eventType == "quiz_correct":
                delta = 1
                mast = 0.85
            elif req.eventType == "quiz_wrong":
                delta = 1
                mast = 0.35
            else:
                delta = 1
            await kb_mysql.kb_upsert_learner_concept_state(
                learner_id=req.learnerId,
                concept_id=req.conceptId,
                seen_delta=delta,
                mastery=mast,
            )
        return {"code": 200, "msg": "ok", "data": None}
    except Exception as e:
        log.exception("learn event failed")
        return {"code": 500, "msg": str(e), "data": None}


@router.post("/learner")
async def kb_create_learner(name: str | None = None) -> dict[str, Any]:
    try:
        lid = await kb_mysql.kb_create_learner(name=name)
        return {"code": 200, "msg": "ok", "data": {"learnerId": lid}}
    except Exception as e:
        return {"code": 500, "msg": str(e), "data": None}
