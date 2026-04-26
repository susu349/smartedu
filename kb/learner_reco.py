"""学习者贪心推荐：未见过概念权重大 + 相似降重。"""

from __future__ import annotations

import os
from typing import Any

from kb import kb_mysql
from kb.embeddings import embed_one
from kb.milvus_kb import search_similar_concepts


def _importance_heuristic(card: dict[str, Any]) -> float:
    """无 LLM 时的粗重要性：有结论/自测/误区则加分。"""
    s = 0.35
    if card.get("conclusion"):
        s += 0.25
    if card.get("self_check"):
        s += 0.15
    if card.get("misconceptions"):
        s += 0.15
    if card.get("example"):
        s += 0.1
    return min(1.0, s)


def _teachability(card: dict[str, Any]) -> float:
    exp = card.get("explanation") or []
    if isinstance(exp, list) and len(exp) >= 3:
        return 0.9
    if isinstance(exp, list) and len(exp) >= 1:
        return 0.65
    return 0.4


async def greedy_recommend(
    *,
    learner_id: int,
    concept_ids: list[int],
    budget: int = 5,
    alpha: float | None = None,
    beta: float | None = None,
    gamma: float | None = None,
    expand_milvus: bool = True,
    domain_id: int | None = None,
) -> list[dict[str, Any]]:
    a = float(alpha if alpha is not None else os.environ.get("KB_RECO_ALPHA", "0.55"))
    b = float(beta if beta is not None else os.environ.get("KB_RECO_BETA", "0.25"))
    g = float(gamma if gamma is not None else os.environ.get("KB_RECO_GAMMA", "0.2"))
    budget = max(1, min(int(budget), 50))

    # 扩展候选：对种子概念做向量近邻
    candidates: dict[int, dict] = {}
    for cid in concept_ids:
        row = await kb_mysql.kb_get_concept(concept_id=cid)
        if not row:
            continue
        card = row.get("card_json") or {}
        candidates[cid] = {"concept_id": cid, "card": card}
        if expand_milvus and card:
            text = " ".join(
                filter(
                    None,
                    [
                        row.get("canonical_name"),
                        row.get("summary_md"),
                        card.get("summary"),
                        card.get("conclusion"),
                    ],
                )
            )
            if text.strip():
                vec = embed_one(text[:2000])
                sims = search_similar_concepts(
                    embedding=vec, top_k=8, domain_id=domain_id
                )
                for srow in sims:
                    oid = int(srow["concept_id"])
                    if oid not in candidates:
                        orow = await kb_mysql.kb_get_concept(concept_id=oid)
                        if orow:
                            candidates[oid] = {
                                "concept_id": oid,
                                "card": orow.get("card_json") or {},
                            }

    ids = list(candidates.keys())
    states = await kb_mysql.kb_get_learner_states(learner_id=learner_id, concept_ids=ids)

    scored: list[tuple[int, float, dict]] = []
    for cid, meta in candidates.items():
        seen, mastery = states.get(cid, (0, 0.0))
        novelty = 1.0 / (1.0 + float(seen)) * (1.0 - min(1.0, float(mastery)))
        card = meta["card"] if isinstance(meta.get("card"), dict) else {}
        imp = _importance_heuristic(card)
        teach = _teachability(card)
        score = a * novelty + b * imp + g * teach
        scored.append((cid, score, {"novelty": novelty, "importance": imp, "teach": teach}))

    scored.sort(key=lambda x: x[1], reverse=True)
    picked: list[dict[str, Any]] = []
    picked_ids: set[int] = set()
    for cid, sc, breakdown in scored:
        if len(picked) >= budget:
            break
        if cid in picked_ids:
            continue
        row = await kb_mysql.kb_get_concept(concept_id=cid)
        if not row:
            continue
        picked.append(
            {
                "concept_id": cid,
                "score": sc,
                "breakdown": breakdown,
                "canonical_name": row["canonical_name"],
                "summary_md": row.get("summary_md"),
                "card_json": row.get("card_json"),
            }
        )
        picked_ids.add(cid)

    return picked
