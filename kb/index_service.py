"""将切片 + v2 审稿结果写入 MySQL / ES / Milvus，并触发概念归一。"""

from __future__ import annotations

import hashlib
from typing import Any

from model.knowledge_schema import KnowledgeExtractionV2, ensure_qualities_on_dict

from kb import kb_mysql
from kb.concept_merge import maybe_link_similar_concept
from kb.embeddings import embed_one
from kb.es_kb import index_card, index_chunk
from kb.milvus_kb import upsert_chunk_vector, upsert_concept_vector


def _card_es_text(card: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    defs = "\n".join(card.get("definitions") or [])
    expl = "\n".join(card.get("explanation") or [])
    mis = "\n".join(card.get("misconceptions") or [])
    ext = "\n".join(
        f"{e.get('kind','')}: {e.get('content','')}" for e in (card.get("extensions") or [])
    )
    full = "\n\n".join(
        filter(
            None,
            [
                card.get("title"),
                card.get("summary"),
                card.get("conclusion"),
                defs,
                expl,
                mis,
                ext,
            ],
        )
    )
    return (
        str(card.get("summary") or ""),
        defs,
        expl,
        mis,
        ext,
        full,
    )


async def ingest_chunk_review(
    *,
    book_title: str,
    book_source_path: str,
    course_id: int,
    course_name: str,
    chapter_id: int,
    section_id: int,
    section_title: str,
    chunk_index: int,
    md_path: str,
    plain_text: str,
    review_json: dict[str, Any],
    result_json: dict[str, Any] | None = None,
    domain_id: int | None = None,
    domain_path: str = "",
    model: str | None = None,
    prompt_version: str | None = "knowledge_v2",
) -> dict[str, Any]:
    text_hash = hashlib.sha256(plain_text.encode("utf-8")).hexdigest()
    dom = int(domain_id) if domain_id is not None else 0
    book_id = await kb_mysql.kb_upsert_book(title=book_title, source_path=book_source_path)
    await kb_mysql.kb_upsert_course(course_id=course_id, name=course_name, domain_id=domain_id)
    section_pk = await kb_mysql.kb_get_or_create_section(
        book_id=book_id,
        course_id=course_id,
        chapter_id=chapter_id,
        section_id=section_id,
        title=section_title,
        md_path=md_path,
    )
    chunk_id = await kb_mysql.kb_get_or_create_chunk(
        section_pk=section_pk,
        chunk_index=chunk_index,
        text_hash=text_hash,
        md_path=md_path,
        plain_text=plain_text,
    )
    run_id = await kb_mysql.kb_start_extraction_run(
        book_id=book_id, model=model, prompt_version=prompt_version
    )
    review_norm: dict[str, Any] = (
        ensure_qualities_on_dict(dict(review_json))
        if isinstance(review_json, dict)
        else {}
    )
    quality_score: float | None = None
    cq = review_norm.get("chunk_quality")
    if isinstance(cq, dict):
        try:
            quality_score = float(cq.get("overall"))
        except (TypeError, ValueError):
            quality_score = None
    await kb_mysql.kb_insert_chunk_extraction(
        chunk_id=chunk_id,
        run_id=run_id,
        result_json=result_json,
        review_json=review_norm,
        quality_score=quality_score,
    )

    data = KnowledgeExtractionV2.model_validate(review_norm)
    concept_ids: list[int] = []
    merge_actions: list[dict] = []

    for kp in data.knowledge_points:
        card = kp.model_dump(mode="json")
        concept_id = await kb_mysql.kb_insert_concept(
            canonical_name=kp.title,
            concept_type="concept",
            domain_id=domain_id,
            definition_md="\n".join(kp.definitions),
            summary_md=kp.summary,
            card_json=card,
        )
        concept_ids.append(concept_id)
        try:
            await kb_mysql.kb_insert_alias(concept_id=concept_id, alias=kp.title)
        except Exception:
            pass
        for ev in kp.evidence:
            await kb_mysql.kb_insert_evidence(
                concept_id=concept_id,
                chunk_id=chunk_id,
                quote=ev.quote,
                why=ev.why,
            )
        ctext = f"{kp.title}\n{kp.summary}\n{kp.conclusion}\n" + "\n".join(
            kp.explanation[:5]
        )
        cvec = embed_one(ctext[:4000])
        acts = await maybe_link_similar_concept(
            new_concept_id=concept_id,
            canonical_name=kp.title,
            domain_id=domain_id,
            embedding=cvec,
        )
        merge_actions.extend(acts)
        upsert_concept_vector(concept_id=concept_id, domain_id=dom, embedding=cvec)
        summ, defs, expl, mis, ext, full = _card_es_text(card)
        index_card(
            concept_id=concept_id,
            book_id=book_id,
            course_id=course_id,
            domain_path=domain_path,
            canonical_name=kp.title,
            aliases=[kp.title],
            summary_text=summ,
            definition_text=defs,
            explanation_text=expl,
            pitfalls_text=mis,
            extensions_text=ext,
            full_card_text=full,
        )

    # 切片向量与 ES
    chunk_vec = embed_one(plain_text[:8000])
    upsert_chunk_vector(
        chunk_id=chunk_id,
        book_id=book_id,
        course_id=course_id,
        domain_id=dom,
        embedding=chunk_vec,
    )
    index_chunk(
        chunk_id=chunk_id,
        book_id=book_id,
        course_id=course_id,
        chapter_id=chapter_id,
        section_id=section_id,
        domain_path=domain_path,
        section_title=section_title,
        text=plain_text[:200000],
    )

    await kb_mysql.kb_finish_extraction_run(run_id=run_id, status="done")
    return {
        "book_id": book_id,
        "chunk_id": chunk_id,
        "run_id": run_id,
        "concept_ids": concept_ids,
        "merge_actions": merge_actions,
    }
