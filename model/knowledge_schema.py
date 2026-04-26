"""
知识点抽取 v2：面向学生展示的结构化 Schema。

设计原则：
- 保留 title/summary 以兼容旧入库逻辑
- 增加 conclusion/conditions/explanation/evidence/extensions/self_check 等字段以支持“讲清楚+可拓展”
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    quote: str = Field(..., description="来自切片的原文/公式片段（尽量短）")
    why: str | None = Field(None, description="为什么这句能支撑该知识点（可选）")


class SelfCheckItem(BaseModel):
    question: str = Field(..., description="自测题（尽量具体）")
    answer_key: str = Field(..., description="答案要点（不是长篇解析）")


class ExtensionItem(BaseModel):
    kind: Literal["application", "connection", "next_question", "reading_keyword"] = Field(
        ..., description="拓展类型"
    )
    content: str = Field(..., description="拓展内容（必须与本知识点相关）")


class PointQualityScores(BaseModel):
    """审稿人对单条知识点的多维打分（0~1，越高越好）。"""

    overall: float = Field(..., ge=0.0, le=1.0, description="综合质量")
    evidence_support: float = Field(
        ..., ge=0.0, le=1.0, description="证据是否支撑结论（可核对原文）"
    )
    logic_coherence: float = Field(
        ..., ge=0.0, le=1.0, description="条件/结论/解释是否自洽"
    )
    teachability: float = Field(
        ..., ge=0.0, le=1.0, description="是否便于学生理解与记忆"
    )
    usefulness: float = Field(
        ..., ge=0.0, le=1.0, description="是否对解题/应用/考试有用"
    )
    extension_restraint: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="拓展是否克制、不编造与原文冲突内容",
    )
    issues: list[str] = Field(
        default_factory=list, description="仍存在的问题（短句），可为空"
    )


class ChunkQualityScores(BaseModel):
    """整段切片抽取结果的总评（0~1）。"""

    overall: float = Field(..., ge=0.0, le=1.0)
    notes: str | None = Field(None, description="审稿人对本段的整体说明")


class KnowledgePointV2(BaseModel):
    # 兼容旧结构
    title: str = Field(..., description="知识点标题（教学化命名）")
    summary: str = Field(..., max_length=120, description="一句话总结（展示用）")

    # 学生展示关键字段
    conclusion: str = Field(..., description="可检验的结论/陈述（尽量明确）")
    conditions: list[str] = Field(default_factory=list, description="适用条件/前提/范围（条目化）")
    definitions: list[str] = Field(default_factory=list, description="关键定义/符号约定（条目化）")
    explanation: list[str] = Field(
        default_factory=list, description="为什么/怎么得到（3-8 条要点）"
    )
    misconceptions: list[str] = Field(default_factory=list, description="常见误区/易错点")
    example: str | None = Field(None, description="最小例子/直观解释（可选）")

    evidence: list[EvidenceItem] = Field(default_factory=list, description="证据锚点（引用片段）")
    self_check: list[SelfCheckItem] = Field(default_factory=list, description="自测题（可选）")
    extensions: list[ExtensionItem] = Field(default_factory=list, description="拓展（可选）")
    quality: PointQualityScores | None = Field(
        None, description="审稿打分；缺失时由代码启发式补齐"
    )


class KnowledgeExtractionV2(BaseModel):
    version: Literal["v2"] = "v2"
    knowledge_points: list[KnowledgePointV2] = Field(default_factory=list)
    chunk_quality: ChunkQualityScores | None = Field(
        None, description="本切片全部知识点的总评；缺失时由代码根据各点 overall 均值补齐"
    )


def heuristic_point_quality_dict(kp: dict) -> dict:
    """当 LLM 未返回 quality 时，用规则生成 0~1 分（保守、可解释）。"""
    ev = kp.get("evidence") or []
    n_ev = len(ev) if isinstance(ev, list) else 0
    exp = kp.get("explanation") or []
    n_exp = len(exp) if isinstance(exp, list) else 0
    cond = kp.get("conditions") or []
    n_cond = len(cond) if isinstance(cond, list) else 0
    mis = kp.get("misconceptions") or []
    sc = kp.get("self_check") or []

    evidence_support = min(1.0, 0.35 + 0.22 * min(n_ev, 2))
    logic_coherence = 0.45
    if kp.get("conclusion") and n_cond > 0:
        logic_coherence += 0.2
    if n_exp >= 2:
        logic_coherence += 0.2
    logic_coherence = min(1.0, logic_coherence)
    teachability = 0.5
    if kp.get("example"):
        teachability += 0.15
    if n_exp >= 1:
        teachability += 0.15
    if sc:
        teachability += 0.15
    if mis:
        teachability += 0.05
    teachability = min(1.0, teachability)
    usefulness = 0.45
    if kp.get("conclusion") and len(str(kp.get("conclusion"))) > 8:
        usefulness += 0.2
    if n_exp >= 3:
        usefulness += 0.15
    if kp.get("extensions"):
        usefulness += 0.1
    usefulness = min(1.0, usefulness)
    extension_restraint = 0.75 if not kp.get("extensions") else 0.65

    overall = (
        0.28 * evidence_support
        + 0.22 * logic_coherence
        + 0.22 * teachability
        + 0.18 * usefulness
        + 0.10 * extension_restraint
    )
    issues: list[str] = []
    if n_ev < 1:
        issues.append("缺少 evidence 锚点")
    if n_exp < 1:
        issues.append("explanation 偏少")
    return {
        "overall": round(overall, 4),
        "evidence_support": round(evidence_support, 4),
        "logic_coherence": round(logic_coherence, 4),
        "teachability": round(teachability, 4),
        "usefulness": round(usefulness, 4),
        "extension_restraint": round(extension_restraint, 4),
        "issues": issues,
    }


def ensure_qualities_on_dict(obj: dict) -> dict:
    """为 knowledge_points 与 chunk 补全 quality / chunk_quality。"""
    if not isinstance(obj, dict):
        return obj
    kps = obj.get("knowledge_points")
    if not isinstance(kps, list):
        return obj
    overalls: list[float] = []
    for i, kp in enumerate(kps):
        if not isinstance(kp, dict):
            continue
        q = kp.get("quality")
        if isinstance(q, dict):
            req = {
                "overall",
                "evidence_support",
                "logic_coherence",
                "teachability",
                "usefulness",
                "extension_restraint",
            }
            if not req.issubset(q.keys()):
                kp.pop("quality", None)
                q = None
        if not isinstance(q, dict) or "overall" not in q:
            kp["quality"] = heuristic_point_quality_dict(kp)
            q = kp["quality"]
        try:
            overalls.append(float(q.get("overall", 0.0)))
        except (TypeError, ValueError):
            pass
        kps[i] = kp
    cq = obj.get("chunk_quality")
    if isinstance(cq, dict) and "overall" not in cq:
        obj.pop("chunk_quality", None)
        cq = None
    if not isinstance(cq, dict) or "overall" not in cq:
        mean_o = sum(overalls) / len(overalls) if overalls else 0.0
        obj["chunk_quality"] = {
            "overall": round(mean_o, 4),
            "notes": None if overalls else "无知识点，未评分",
        }
    return obj

