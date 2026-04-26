"""MySQL 异步写入：章节、小节、知识点。"""

from __future__ import annotations

import json

import asyncmy

from env.settings import mysql_config_dict


async def batch_insert_sections(data_list: list[dict]) -> int:
    if not data_list:
        return 0
    async with asyncmy.connect(**mysql_config_dict()) as conn:
        async with conn.cursor() as cursor:
            sql = """
                INSERT INTO course_sections
                (course_id, chapter_id, section_id, title, video_path, file_path, sort_order)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            values = [
                (
                    d["course_id"],
                    d["chapter_id"],
                    d["section_id"],
                    d["title"],
                    d.get("video_path"),
                    d.get("file_path"),
                    d["sort_order"],
                )
                for d in data_list
            ]
            await cursor.executemany(sql, values)
            await conn.commit()
    return len(data_list)


async def batch_insert_chapters(data_list: list[dict]) -> int:
    if not data_list:
        return 0
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cursor:
            sql = """
            INSERT INTO course_chapters
            (course_id, chapter_id, title, sort_order)
            VALUES (%s, %s, %s, %s)
            """
            values = [
                (d["course_id"], d["chapter_id"], d["title"], d["sort_order"])
                for d in data_list
            ]
            await cursor.executemany(sql, values)
            await conn.commit()
            return cursor.rowcount or 0
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def batch_insert_knowledge(data_list: list[dict]) -> int:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cursor:
            sql = """
            INSERT INTO course_knowledge
            (course_id, chapter_id, section_id, title, content)
            VALUES (%s, %s, %s, %s, %s)
            """
            values = [
                (
                    d["course_id"],
                    d["chapter_id"],
                    d["section_id"],
                    d["title"],
                    d["content"],
                )
                for d in data_list
            ]
            await cursor.executemany(sql, values)
            await conn.commit()
            return cursor.rowcount or 0
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def delete_course_pipeline_rows(course_id: int) -> None:
    """删除某课程下章/节/知识点（重跑 PDF 前清空，不动 courses 主表）。"""
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM course_knowledge WHERE course_id=%s", (course_id,)
            )
            await cur.execute(
                "DELETE FROM course_sections WHERE course_id=%s", (course_id,)
            )
            await cur.execute(
                "DELETE FROM course_chapters WHERE course_id=%s", (course_id,)
            )
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def insert_course_row(
    *,
    teacher_id: int | None,
    course_name: str,
    description: str = "",
    objectives: str = "",
    requirements: str = "",
    cover_url: str = "",
) -> int:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO courses
                (teacher_id, course_name, description, objectives, requirements, cover_url)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    teacher_id,
                    course_name,
                    description or "",
                    objectives or "",
                    requirements or "",
                    cover_url or "",
                ),
            )
            await conn.commit()
            return int(cur.lastrowid)
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def ensure_course_row_with_id(
    course_id: int,
    course_name: str,
    *,
    teacher_id: int | None = None,
    description: str = "",
    objectives: str = "",
    requirements: str = "",
    cover_url: str = "",
) -> bool:
    """
    若尚无该 course_id，则插入主键为 course_id 的课程行（与 upload_N 约定一致）。
    已存在则不改写。返回 True 表示调用前已存在，False 表示本次新建。
    """
    if await _fetchone_course_tuple(course_id):
        return True
    name = (course_name or "").strip() or f"课程 {course_id}"
    if len(name) > 512:
        name = name[:512]
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO courses
                (course_id, teacher_id, course_name, description, objectives, requirements, cover_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    course_id,
                    teacher_id,
                    name,
                    description or "",
                    objectives or "",
                    requirements or "",
                    cover_url or "",
                ),
            )
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()
    return False


async def _fetchone_course_tuple(course_id: int) -> tuple | None:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT course_id, teacher_id, course_name, description, objectives,
                       requirements, score, is_deleted, cover_url, created_at
                FROM courses WHERE course_id=%s LIMIT 1
                """,
                (course_id,),
            )
            return await cur.fetchone()
    finally:
        conn.close()


def _course_tuple_to_do(row: tuple) -> dict:
    (
        course_id,
        _teacher_id,
        course_name,
        description,
        objectives,
        requirements,
        score,
        is_deleted,
        cover_url,
        created_at,
    ) = row
    created = (
        created_at.isoformat(sep=" ")
        if hasattr(created_at, "isoformat")
        else str(created_at)
    )
    return {
        "courseId": int(course_id),
        "courseName": str(course_name or ""),
        "description": str(description or ""),
        "objectives": str(objectives or ""),
        "requirements": str(requirements or ""),
        "score": int(score or 0),
        "isDeleted": int(is_deleted or 0),
        "coverUrl": str(cover_url or ""),
        "createdAt": created,
    }


async def fetch_course_row(course_id: int) -> dict | None:
    row = await _fetchone_course_tuple(course_id)
    if not row:
        return None
    return _course_tuple_to_do(row)


async def list_courses_brief() -> list[dict]:
    """供 Web 下拉等：courseId + courseName。"""
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT course_id, course_name FROM courses
                WHERE IFNULL(is_deleted, 0) = 0
                ORDER BY course_id DESC
                """
            )
            rows = await cur.fetchall()
    finally:
        conn.close()
    return [{"courseId": int(a), "courseName": str(b or "")} for a, b in (rows or [])]


async def update_course_pdf_source_path(course_id: int, pdf_source_path: str) -> None:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE courses SET pdf_source_path=%s WHERE course_id=%s",
                (pdf_source_path[:2048], course_id),
            )
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()


async def fetch_outline_chapters(course_id: int) -> list[dict]:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT course_id, chapter_id, title, sort_order
                FROM course_chapters
                WHERE course_id=%s
                ORDER BY sort_order ASC, chapter_id ASC
                """,
                (course_id,),
            )
            rows = await cur.fetchall()
    finally:
        conn.close()
    out: list[dict] = []
    for r in rows or []:
        cid, chid, title, so = r[0], int(r[1]), r[2], int(r[3])
        out.append(
            {
                "id": int(chid),
                "courseId": int(cid),
                "chapterId": int(chid),
                "title": str(title or ""),
                "sortOrder": int(so),
            }
        )
    return out


async def fetch_outline_sections(course_id: int) -> list[dict]:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT course_id, chapter_id, section_id, title, file_path, video_path, sort_order
                FROM course_sections
                WHERE course_id=%s
                ORDER BY chapter_id ASC, sort_order ASC, section_id ASC
                """,
                (course_id,),
            )
            rows = await cur.fetchall()
    finally:
        conn.close()
    out: list[dict] = []
    for r in rows or []:
        cid, chid, sid = int(r[0]), int(r[1]), int(r[2])
        synthetic_id = chid * 1_000_000 + sid
        out.append(
            {
                "id": synthetic_id,
                "courseId": cid,
                "chapterId": chid,
                "sectionId": sid,
                "title": str(r[3] or ""),
                "filePath": str(r[4] or ""),
                "videoPath": str(r[5] or "") if r[5] else "",
                "sortOrder": int(r[6]),
            }
        )
    return out


async def fetch_section_file_path(
    course_id: int, chapter_id: int, section_id: int
) -> str | None:
    """返回 course_sections.file_path（通常为 auto/md_file 下切片 .md 绝对路径）。"""
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT file_path FROM course_sections
                WHERE course_id=%s AND chapter_id=%s AND section_id=%s
                LIMIT 1
                """,
                (course_id, chapter_id, section_id),
            )
            row = await cur.fetchone()
    finally:
        conn.close()
    if not row or row[0] is None:
        return None
    s = str(row[0]).strip()
    return s or None


async def fetch_outline_knowledge(course_id: int) -> list[dict]:
    conn = await asyncmy.connect(**mysql_config_dict())
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT k.id, k.course_id, k.chapter_id, k.section_id, k.title, k.content,
                       d.detail_json,
                       m.book_title, m.chapter_title, m.section_title, m.section_version,
                       m.meta_json
                FROM course_knowledge k
                LEFT JOIN course_knowledge_detail d ON d.knowledge_id = k.id
                LEFT JOIN course_knowledge_meta m ON m.knowledge_id = k.id
                WHERE k.course_id=%s
                ORDER BY k.chapter_id ASC, k.section_id ASC, k.id ASC
                """,
                (course_id,),
            )
            rows = await cur.fetchall()
    finally:
        conn.close()
    out: list[dict] = []
    for r in rows or []:
        raw_detail = r[6]
        detail_obj: dict | None = None
        if isinstance(raw_detail, dict):
            detail_obj = raw_detail
        elif raw_detail is not None and raw_detail != "":
            try:
                parsed = json.loads(raw_detail)
                detail_obj = parsed if isinstance(parsed, dict) else None
            except (TypeError, json.JSONDecodeError):
                detail_obj = None
        meta_obj: dict | None = None
        if (
            r[7] is not None
            or r[8] is not None
            or r[9] is not None
            or r[10] is not None
            or r[11] is not None
        ):
            meta_obj = {
                "bookTitle": str(r[7] or ""),
                "chapterTitle": str(r[8] or ""),
                "sectionTitle": str(r[9] or ""),
                "sectionVersion": str(r[10] or ""),
            }
            raw_mj = r[11]
            if isinstance(raw_mj, dict):
                meta_obj["extras"] = raw_mj
            elif raw_mj is not None and raw_mj != "":
                try:
                    parsed_m = json.loads(raw_mj)
                    if isinstance(parsed_m, dict):
                        meta_obj["extras"] = parsed_m
                except (TypeError, json.JSONDecodeError):
                    pass
        out.append(
            {
                "id": int(r[0]),
                "courseId": int(r[1]),
                "chapterId": int(r[2]),
                "sectionId": int(r[3]),
                "title": str(r[4] or ""),
                "content": str(r[5] or ""),
                "detail": detail_obj,
                "meta": meta_obj,
            }
        )
    return out


async def _insert_knowledge_with_detail_and_meta(cur, course_id: int, knowledge_rows: list[dict]) -> int:
    """在已清空该课知识点的前提下，插入 course_knowledge / detail / meta。"""
    if not knowledge_rows:
        return 0
    await cur.executemany(
        """
        INSERT INTO course_knowledge
        (course_id, chapter_id, section_id, title, content)
        VALUES (%s, %s, %s, %s, %s)
        """,
        [
            (
                d["course_id"],
                d["chapter_id"],
                d["section_id"],
                d["title"],
                d["content"],
            )
            for d in knowledge_rows
        ],
    )
    await cur.execute(
        """
        SELECT id FROM course_knowledge
        WHERE course_id=%s
        ORDER BY chapter_id ASC, section_id ASC, id ASC
        """,
        (course_id,),
    )
    id_rows = await cur.fetchall()
    new_ids = [int(x[0]) for x in id_rows or []]
    if len(new_ids) != len(knowledge_rows):
        raise RuntimeError(
            "知识点主表行数与插入明细不一致，请检查事务与表结构"
        )
    detail_pairs: list[tuple[int, str]] = []
    meta_pairs: list[tuple[int, str, str, str, str, str]] = []
    for kid, row in zip(new_ids, knowledge_rows, strict=True):
        dj = row.get("detail_json")
        if dj:
            detail_pairs.append(
                (
                    kid,
                    dj if isinstance(dj, str) else json.dumps(dj, ensure_ascii=False),
                )
            )
        m = row.get("meta")
        if isinstance(m, dict):
            mj = m.get("meta_json")
            mj_s = (
                json.dumps(mj, ensure_ascii=False)
                if isinstance(mj, dict) and mj
                else "{}"
            )
            meta_pairs.append(
                (
                    kid,
                    str(m.get("book_title") or "")[:512],
                    str(m.get("chapter_title") or "")[:512],
                    str(m.get("section_title") or "")[:512],
                    str(m.get("section_version") or "")[:64],
                    mj_s,
                )
            )
        else:
            meta_pairs.append((kid, "", "", "", "", "{}"))
    if detail_pairs:
        await cur.executemany(
            """
            INSERT INTO course_knowledge_detail (knowledge_id, detail_json)
            VALUES (%s, %s)
            """,
            detail_pairs,
        )
    if meta_pairs:
        await cur.executemany(
            """
            INSERT INTO course_knowledge_meta
            (knowledge_id, book_title, chapter_title, section_title, section_version, meta_json)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            meta_pairs,
        )
    return len(knowledge_rows)


async def replace_course_knowledge_only(
    course_id: int, knowledge_rows: list[dict]
) -> dict[str, int]:
    """仅替换某课的知识点（含 detail、meta），不删章/节。大纲须与 knowledge.json 遍历顺序一致。"""
    conn = await asyncmy.connect(**mysql_config_dict())
    n_kn = 0
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM course_knowledge WHERE course_id=%s", (course_id,)
            )
            n_kn = await _insert_knowledge_with_detail_and_meta(
                cur, course_id, knowledge_rows
            )
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()
    return {"knowledge": n_kn}


async def replace_course_outline_and_insert(
    *,
    course_id: int,
    section_rows: list[dict],
    chapter_rows: list[dict],
    knowledge_rows: list[dict],
    pdf_source_path: str,
) -> dict[str, int]:
    """事务：清空章/节/知识点后批量写入，并更新 courses.pdf_source_path。"""
    conn = await asyncmy.connect(**mysql_config_dict())
    n_sec = n_ch = n_kn = 0
    try:
        async with conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM course_knowledge WHERE course_id=%s", (course_id,)
            )
            await cur.execute(
                "DELETE FROM course_sections WHERE course_id=%s", (course_id,)
            )
            await cur.execute(
                "DELETE FROM course_chapters WHERE course_id=%s", (course_id,)
            )
            if chapter_rows:
                await cur.executemany(
                    """
                    INSERT INTO course_chapters
                    (course_id, chapter_id, title, sort_order)
                    VALUES (%s, %s, %s, %s)
                    """,
                    [
                        (d["course_id"], d["chapter_id"], d["title"], d["sort_order"])
                        for d in chapter_rows
                    ],
                )
                n_ch = len(chapter_rows)
            if section_rows:
                await cur.executemany(
                    """
                    INSERT INTO course_sections
                    (course_id, chapter_id, section_id, title, video_path, file_path, sort_order)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (
                            d["course_id"],
                            d["chapter_id"],
                            d["section_id"],
                            d["title"],
                            d.get("video_path"),
                            d.get("file_path"),
                            d["sort_order"],
                        )
                        for d in section_rows
                    ],
                )
                n_sec = len(section_rows)
            if knowledge_rows:
                n_kn = await _insert_knowledge_with_detail_and_meta(
                    cur, course_id, knowledge_rows
                )
            await cur.execute(
                "UPDATE courses SET pdf_source_path=%s WHERE course_id=%s",
                (pdf_source_path[:2048], course_id),
            )
        await conn.commit()
    except Exception:
        await conn.rollback()
        raise
    finally:
        conn.close()
    return {"chapters": n_ch, "sections": n_sec, "knowledge": n_kn}
