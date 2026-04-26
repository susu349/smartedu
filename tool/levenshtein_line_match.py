"""按行与查询的莱文斯坦距离选最相近行（用于嵌入不可用或相似度过低时的保底）。"""

from __future__ import annotations


def levenshtein_distance(a: str, b: str) -> int:
    """经典双行 DP，O(len(a)*len(b))。"""
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            ins = cur[j - 1] + 1
            dele = prev[j] + 1
            sub = prev[j - 1] + (ca != cb)
            cur.append(min(ins, dele, sub))
        prev = cur
    return prev[-1]


def _candidate_indices(norm_lines: list[str], query: str) -> list[int]:
    """缩小扫描范围：与查询至少有一个相同字符；过少则退回全量。"""
    q = query.strip()
    if not q:
        return list(range(len(norm_lines)))
    qset = set(q)
    out = [
        i
        for i, ln in enumerate(norm_lines)
        if any(ch in qset for ch in ln)
    ]
    if len(out) < 5:
        return list(range(len(norm_lines)))
    return out


def pick_best_original_line(
    original_lines: list[str],
    normalized_lines: list[str],
    query_normalized: str,
) -> tuple[str, int]:
    """
    在 normalized_lines 上与 query_normalized 比莱文斯坦距离，返回对应的 original 行与下标。
    """
    if not original_lines or len(original_lines) != len(normalized_lines):
        return "", -1
    q = query_normalized.strip()
    if not q:
        return original_lines[0], 0

    best_i = 0
    best_d = levenshtein_distance(q, normalized_lines[0])
    for i in _candidate_indices(normalized_lines, q):
        ln = normalized_lines[i]
        d = levenshtein_distance(q, ln)
        if d < best_d:
            best_d = d
            best_i = i
    return original_lines[best_i], best_i


def top_k_original_lines(
    original_lines: list[str],
    normalized_lines: list[str],
    query_normalized: str,
    k: int,
) -> list[str]:
    """按归一化莱文斯坦距离升序取前 k 个不同 original 行（用于后跳重排候选池）。"""
    if not original_lines or len(original_lines) != len(normalized_lines) or k < 1:
        return []
    q = query_normalized.strip()
    scored: list[tuple[int, str]] = []
    for i, nl in enumerate(normalized_lines):
        d = levenshtein_distance(q, nl.strip())
        scored.append((d, original_lines[i]))
    scored.sort(key=lambda x: x[0])
    seen: set[str] = set()
    out: list[str] = []
    for _, orig in scored:
        if orig in seen:
            continue
        seen.add(orig)
        out.append(orig)
        if len(out) >= k:
            break
    return out
