"""概念归一：Milvus 召回相似概念 + 规则过滤 + 写入 relation/alias（可选）。"""

from __future__ import annotations

import os
import re

from kb import kb_mysql
from kb.milvus_kb import search_similar_concepts

# Milvus COSINE：distance 越小越相似（约等于 1 - cosine_similarity）
_DEFAULT_MAX_DIST = 0.12


def _normalize_name(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"\s+", "", s)
    return s


async def maybe_link_similar_concept(
    *,
    new_concept_id: int,
    canonical_name: str,
    domain_id: int | None,
    embedding: list[float],
) -> list[dict]:
    """
    召回 topK 相似概念；若足够相似则写入 relation: connection（待 LLM 仲裁可升级为 merge）。
    返回：[{concept_id, distance, action}]
    """
    max_dist = float(os.environ.get("KB_MERGE_COSINE_MAX_DIST", str(_DEFAULT_MAX_DIST)))
    top_k = int(os.environ.get("KB_MERGE_TOP_K", "5"))
    sims = search_similar_concepts(
        embedding=embedding,
        top_k=top_k + 1,
        domain_id=domain_id,
    )
    new_norm = _normalize_name(canonical_name)
    actions: list[dict] = []
    for row in sims:
        cid = int(row["concept_id"])
        if cid == new_concept_id:
            continue
        dist = float(row["distance"])
        if dist > max_dist:
            continue
        other = await kb_mysql.kb_get_concept(concept_id=cid)
        if not other:
            continue
        other_norm = _normalize_name(str(other["canonical_name"]))
        # 规则：同名或一方包含另一方短名
        strong = new_norm == other_norm or (
            len(new_norm) >= 4 and (new_norm in other_norm or other_norm in new_norm)
        )
        rel = "connection" if not strong else "alias_candidate"
        try:
            await kb_mysql.kb_insert_relation(
                src_concept_id=new_concept_id,
                dst_concept_id=cid,
                rel_type=rel,
                weight=1.0 - dist,
            )
        except Exception:
            # 重复关系等忽略
            pass
        actions.append({"concept_id": cid, "distance": dist, "action": "linked_" + rel})
    return actions
