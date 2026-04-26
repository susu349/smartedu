"""知识库 MySQL 异步 CRUD（kb_* 表）。"""

from __future__ import annotations

import json
from typing import Any

import asyncmy

from env.settings import mysql_config_dict


async def _exec(sql: str, args: tuple | list | None = None, many: bool = False) -> int:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            if many and args:
                await cur.executemany(sql, args)
            elif args is not None:
                await cur.execute(sql, args)
            else:
                await cur.execute(sql)
            await conn.commit()
            return cur.rowcount or 0
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def _fetchone(sql: str, args: tuple | None = None) -> tuple | None:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(sql, args or ())
            return await cur.fetchone()
    finally:
        conn.close()


async def _fetchall(sql: str, args: tuple | None = None) -> list[tuple]:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(sql, args or ())
            return list(await cur.fetchall())
    finally:
        conn.close()


async def kb_upsert_book(
    *, title: str, source_path: str, authors: str | None = None, isbn: str | None = None
) -> int:
    row = await _fetchone(
        "SELECT book_id FROM kb_book WHERE source_path=%s LIMIT 1", (source_path,)
    )
    if row:
        await _exec(
            """UPDATE kb_book SET title=%s, authors=COALESCE(%s,authors), isbn=COALESCE(%s,isbn)
               WHERE book_id=%s""",
            (title, authors, isbn, row[0]),
        )
        return int(row[0])
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO kb_book (title, authors, isbn, source_path)
                   VALUES (%s, %s, %s, %s)""",
                (title, authors, isbn, source_path),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_upsert_course(*, course_id: int, name: str, domain_id: int | None = None) -> None:
    await _exec(
        """INSERT INTO kb_course (course_id, name, domain_id)
           VALUES (%s, %s, %s)
           ON DUPLICATE KEY UPDATE name=VALUES(name), domain_id=VALUES(domain_id)""",
        (course_id, name, domain_id),
    )


async def kb_insert_domain(
    *, name: str, path: str, parent_id: int | None = None, sort_order: int = 0
) -> int:
    await _exec(
        """INSERT INTO kb_domain (parent_id, name, path, sort_order)
           VALUES (%s, %s, %s, %s)""",
        (parent_id, name, path, sort_order),
    )
    row = await _fetchone(
        "SELECT domain_id FROM kb_domain WHERE path=%s ORDER BY domain_id DESC LIMIT 1",
        (path,),
    )
    return int(row[0]) if row else 0


async def kb_get_or_create_section(
    *,
    book_id: int,
    course_id: int,
    chapter_id: int,
    section_id: int,
    title: str,
    md_path: str | None = None,
) -> int:
    row = await _fetchone(
        """SELECT section_pk FROM kb_section
           WHERE book_id=%s AND course_id=%s AND chapter_id=%s AND section_id=%s""",
        (book_id, course_id, chapter_id, section_id),
    )
    if row:
        return int(row[0])
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO kb_section (book_id, course_id, chapter_id, section_id, title, md_path)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (book_id, course_id, chapter_id, section_id, title, md_path),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_get_or_create_chunk(
    *,
    section_pk: int,
    chunk_index: int,
    text_hash: str,
    md_path: str | None,
    plain_text: str | None,
) -> int:
    row = await _fetchone(
        "SELECT chunk_id FROM kb_chunk WHERE section_pk=%s AND chunk_index=%s",
        (section_pk, chunk_index),
    )
    if row:
        cid = int(row[0])
        await _exec(
            """UPDATE kb_chunk SET text_hash=%s, md_path=%s, plain_text=%s WHERE chunk_id=%s""",
            (text_hash, md_path, plain_text, cid),
        )
        return cid
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO kb_chunk (section_pk, chunk_index, text_hash, md_path, plain_text)
                   VALUES (%s, %s, %s, %s, %s)""",
                (section_pk, chunk_index, text_hash, md_path, plain_text),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_start_extraction_run(
    *, book_id: int, model: str | None, prompt_version: str | None
) -> int:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO kb_extraction_run (book_id, model, prompt_version, status)
                   VALUES (%s, %s, %s, 'running')""",
                (book_id, model, prompt_version),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_finish_extraction_run(*, run_id: int, status: str = "done") -> None:
    await _exec(
        "UPDATE kb_extraction_run SET ended_at=CURRENT_TIMESTAMP, status=%s WHERE run_id=%s",
        (status, run_id),
    )


async def kb_insert_chunk_extraction(
    *,
    chunk_id: int,
    run_id: int,
    result_json: dict | None,
    review_json: dict | None,
    quality_score: float | None = None,
) -> None:
    rj = json.dumps(result_json, ensure_ascii=False) if result_json is not None else None
    vj = json.dumps(review_json, ensure_ascii=False) if review_json is not None else None
    await _exec(
        """INSERT INTO kb_chunk_extraction (chunk_id, run_id, result_json, review_json, quality_score)
           VALUES (%s, %s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE
             result_json=VALUES(result_json), review_json=VALUES(review_json),
             quality_score=VALUES(quality_score)""",
        (chunk_id, run_id, rj, vj, quality_score),
    )


async def kb_insert_concept(
    *,
    canonical_name: str,
    concept_type: str = "concept",
    domain_id: int | None = None,
    definition_md: str | None = None,
    summary_md: str | None = None,
    card_json: dict | None = None,
) -> int:
    cj = json.dumps(card_json, ensure_ascii=False) if card_json is not None else None
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO kb_concept
                   (canonical_name, concept_type, domain_id, definition_md, summary_md, card_json)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (canonical_name, concept_type, domain_id, definition_md, summary_md, cj),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_insert_alias(*, concept_id: int, alias: str, lang: str = "zh") -> None:
    norm = alias.strip().lower().replace(" ", "")
    await _exec(
        """INSERT INTO kb_concept_alias (concept_id, alias, lang, normalized)
           VALUES (%s, %s, %s, %s)
           ON DUPLICATE KEY UPDATE concept_id=VALUES(concept_id)""",
        (concept_id, alias, lang, norm),
    )


async def kb_insert_evidence(
    *,
    concept_id: int | None,
    chunk_id: int,
    quote: str,
    why: str | None = None,
) -> int:
    await _exec(
        """INSERT INTO kb_evidence (concept_id, chunk_id, quote, why)
           VALUES (%s, %s, %s, %s)""",
        (concept_id, chunk_id, quote[:2048], why),
    )
    row = await _fetchone(
        """SELECT evidence_id FROM kb_evidence
           WHERE chunk_id=%s ORDER BY evidence_id DESC LIMIT 1""",
        (chunk_id,),
    )
    return int(row[0]) if row else 0


async def kb_insert_relation(
    *,
    src_concept_id: int,
    dst_concept_id: int,
    rel_type: str,
    weight: float | None = None,
) -> None:
    await _exec(
        """INSERT INTO kb_concept_relation (src_concept_id, dst_concept_id, rel_type, weight)
           VALUES (%s, %s, %s, %s)""",
        (src_concept_id, dst_concept_id, rel_type, weight),
    )


async def kb_get_concept(*, concept_id: int) -> dict[str, Any] | None:
    row = await _fetchone(
        """SELECT concept_id, canonical_name, concept_type, domain_id,
                  definition_md, summary_md, card_json, created_at
           FROM kb_concept WHERE concept_id=%s""",
        (concept_id,),
    )
    if not row:
        return None
    return {
        "concept_id": row[0],
        "canonical_name": row[1],
        "concept_type": row[2],
        "domain_id": row[3],
        "definition_md": row[4],
        "summary_md": row[5],
        "card_json": json.loads(row[6]) if row[6] else None,
        "created_at": str(row[7]) if row[7] else None,
    }


async def kb_search_concepts_by_name(*, q: str, limit: int = 20) -> list[dict[str, Any]]:
    rows = await _fetchall(
        """SELECT concept_id, canonical_name, concept_type, summary_md
           FROM kb_concept
           WHERE canonical_name LIKE %s
           LIMIT %s""",
        (f"%{q}%", int(limit)),
    )
    out = []
    for r in rows:
        out.append(
            {
                "concept_id": r[0],
                "canonical_name": r[1],
                "concept_type": r[2],
                "summary_md": r[3],
            }
        )
    return out


async def kb_create_learner(*, name: str | None = None) -> int:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute("INSERT INTO kb_learner (name) VALUES (%s)", (name,))
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def kb_upsert_learner_concept_state(
    *, learner_id: int, concept_id: int, seen_delta: int = 1, mastery: float | None = None
) -> None:
    d = max(1, int(seen_delta))
    m = 0.0 if mastery is None else float(mastery)
    # 首次插入：seen_count 用 d；重复则累加 d；mastery 仅在新值非空意图时更新（用 -1 表示“不更新”由应用层处理）
    if mastery is None:
        await _exec(
            """INSERT INTO kb_learner_concept_state (learner_id, concept_id, seen_count, mastery, last_seen_at)
               VALUES (%s, %s, %s, 0, CURRENT_TIMESTAMP)
               ON DUPLICATE KEY UPDATE
                 seen_count=seen_count+%s,
                 last_seen_at=CURRENT_TIMESTAMP""",
            (learner_id, concept_id, d, d),
        )
    else:
        await _exec(
            """INSERT INTO kb_learner_concept_state (learner_id, concept_id, seen_count, mastery, last_seen_at)
               VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
               ON DUPLICATE KEY UPDATE
                 seen_count=seen_count+%s,
                 mastery=%s,
                 last_seen_at=CURRENT_TIMESTAMP""",
            (learner_id, concept_id, d, m, d, m),
        )


async def kb_get_learner_states(
    *, learner_id: int, concept_ids: list[int]
) -> dict[int, tuple[int, float]]:
    if not concept_ids:
        return {}
    placeholders = ",".join(["%s"] * len(concept_ids))
    rows = await _fetchall(
        f"""SELECT concept_id, seen_count, mastery FROM kb_learner_concept_state
            WHERE learner_id=%s AND concept_id IN ({placeholders})""",
        (learner_id, *concept_ids),
    )
    return {int(r[0]): (int(r[1]), float(r[2])) for r in rows}


async def kb_insert_learner_event(
    *,
    learner_id: int,
    event_type: str,
    chunk_id: int | None = None,
    concept_id: int | None = None,
) -> None:
    await _exec(
        """INSERT INTO kb_learner_event (learner_id, chunk_id, concept_id, event_type)
           VALUES (%s, %s, %s, %s)""",
        (learner_id, chunk_id, concept_id, event_type),
    )


async def kb_list_concepts_for_chunk(*, chunk_id: int) -> list[int]:
    """从 chunk_extraction 的 review_json 无法直接反查 concept；此处通过 evidence 表。"""
    rows = await _fetchall(
        "SELECT DISTINCT concept_id FROM kb_evidence WHERE chunk_id=%s AND concept_id IS NOT NULL",
        (chunk_id,),
    )
    return [int(r[0]) for r in rows if r[0] is not None]
