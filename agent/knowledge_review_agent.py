from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from env.openai_compat import chat_openai_thinking_extra
from env.settings import get_settings
from model.knowledge_schema import KnowledgeExtractionV2, ensure_qualities_on_dict


class KnowledgeReviewAgent:
    """
    知识点“审稿人”：对抽取结果做一致性/可证性/可读性校验，并输出修订后的 v2 JSON。
    """

    def __init__(self, *, chunk_text: str, extracted_json: dict[str, Any]):
        s = get_settings()
        self.llm = ChatOpenAI(
            api_key=s.knowledge_openai_api_key,
            base_url=s.knowledge_openai_base_url,
            model=s.knowledge_openai_model,
            **chat_openai_thinking_extra(s.knowledge_llm_enable_thinking),
        )
        self.chunk_text = chunk_text
        self.extracted_json = extracted_json

    def _parse_json_obj(self, raw: str) -> dict[str, Any] | None:
        try:
            match = re.search(r"\{.*\}", raw, re.S)
            if not match:
                return None
            obj = json.loads(match.group())
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
        return None

    def review(self, retry: int = 2) -> dict[str, Any]:
        prompt = f"""
你是严苛但务实的教材审稿人。

输入包含两部分：
1) 原始切片文本
2) 机器抽取的知识点 JSON（v2）

你的任务：
- 校验每个知识点是否“有证据锚点”（evidence.quote 必须能在原文中找到，且能支持 conclusion）
- 校验 conclusion 与 conditions 是否匹配（条件缺失要补齐）
- explanation 是否真的在讲“为什么/怎么得出”，避免空话
- misconceptions/self_check/extensions 是否有用、不过度发挥

输出要求（硬性）：
1) 只输出 JSON
2) 必须符合 v2 结构，且在**每个** knowledge_points[] 元素内增加 quality 对象（0~1 小数，保留到 2~4 位均可），字段缺一不可：
{{
  "quality": {{
    "overall": 0.xx,
    "evidence_support": 0.xx,
    "logic_coherence": 0.xx,
    "teachability": 0.xx,
    "usefulness": 0.xx,
    "extension_restraint": 0.xx,
    "issues": ["可选短句，无则 []"]
  }}
}}
3) 根对象增加 chunk_quality：{{ "overall": 0.xx, "notes": "本段整体评价（可空）" }}；chunk overall 建议为各点 overall 的加权平均（你自行判断权重，但需自洽）。
4) 不允许删除 title/summary 字段；允许修改它们让表达更教学化
5) 如果发现无法从原文支持的结论，必须删掉或改写为“原文可支持”的表述

原始切片文本：
{self.chunk_text}

待审稿 JSON：
{json.dumps(self.extracted_json, ensure_ascii=False)}
"""

        for _ in range(max(1, retry)):
            resp = self.llm.invoke([HumanMessage(content=prompt)])
            obj = self._parse_json_obj(resp.content)
            if not obj:
                continue
            obj = ensure_qualities_on_dict(obj)
            try:
                data = KnowledgeExtractionV2.model_validate(obj)
                return data.model_dump(mode="json")
            except Exception:
                continue
        # 如果审稿失败，至少返回原抽取（尝试规整一次）
        try:
            ex = self.extracted_json if isinstance(self.extracted_json, dict) else {}
            fixed = ensure_qualities_on_dict(dict(ex))
            data = KnowledgeExtractionV2.model_validate(fixed)
            return data.model_dump(mode="json")
        except Exception:
            return KnowledgeExtractionV2(knowledge_points=[]).model_dump(mode="json")


Reviewer = KnowledgeReviewAgent

