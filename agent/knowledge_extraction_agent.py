import json
import re
from typing import Any

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI

from env.openai_compat import chat_openai_thinking_extra
from env.settings import get_settings
from model.knowledge_schema import KnowledgeExtractionV2, ensure_qualities_on_dict


class KnowledgeExtractionAgent:
    """面向知识点抽取的 LLM 调用封装。"""

    def __init__(self, text: str):
        s = get_settings()
        self.llm = ChatOpenAI(
            api_key=s.knowledge_openai_api_key,
            base_url=s.knowledge_openai_base_url,
            model=s.knowledge_openai_model,
            **chat_openai_thinking_extra(s.knowledge_llm_enable_thinking),
        )
        self.text = text

    def _parse_json_obj(self, raw: str) -> dict[str, Any] | None:
        """从 LLM 返回中提取 JSON 对象（尽量容错）。"""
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

    def _validate_v2(self, obj: dict[str, Any]) -> dict[str, Any] | None:
        """用 Pydantic schema 校验并规整输出。"""
        try:
            data = KnowledgeExtractionV2.model_validate(obj)
            return data.model_dump(mode="json")
        except Exception:
            return None

    def extract(self, retry: int = 2) -> dict[str, Any]:
        """
        抽取知识点（v2 结构）。
        - 保留 knowledge_points 作为主字段，兼容旧 downstream（title/summary 仍在）。
        - 增加 version=v2，便于后续迁移/兼容。
        """
        prompt = f"""
你是一名资深教材编辑+教学助教。

任务：从给定切片中抽取“面向学生展示”的高质量知识点，要求有用、讲清楚、可拓展。

硬性要求：
1) 只输出 JSON（不要输出任何多余文本）。
2) 必须符合以下结构（字段齐全；允许空列表，但不要省略字段）：
{{
  "version": "v2",
  "knowledge_points": [
    {{
      "title": "...",
      "summary": "...(<=120字)",
      "conclusion": "...",
      "conditions": ["..."],
      "definitions": ["..."],
      "explanation": ["..."],
      "misconceptions": ["..."],
      "example": "... 或 null",
      "evidence": [{{"quote":"...","why":"... 或 null"}}],
      "self_check": [{{"question":"...","answer_key":"..."}}],
      "extensions": [
        {{"kind":"application|connection|next_question|reading_keyword","content":"..."}}
      ]
    }}
  ]
}}
3) evidence.quote 必须来自原文中的短句/公式/符号片段（不要编造）；每个知识点至少 1 条 evidence。
4) summary 要“学生能背下来”，conclusion 要“可检验”，conditions 要“能约束适用范围”。
5) extensions 允许“拓展”，但不得引入与原文矛盾的结论；阅读关键词用 reading_keyword。

切片文本：
{self.text}
"""

        for _ in range(max(1, retry)):
            resp = self.llm.invoke([HumanMessage(content=prompt)])
            obj = self._parse_json_obj(resp.content)
            if not obj:
                continue
            v2 = self._validate_v2(obj)
            if v2:
                return ensure_qualities_on_dict(v2)

        return ensure_qualities_on_dict(
            KnowledgeExtractionV2(knowledge_points=[]).model_dump(mode="json")
        )
KnowledgeExtractor = KnowledgeExtractionAgent

if __name__ == "__main__":
    sample = """
    哈密顿算符是量子力学中的重要算符，
    它表示系统的总能量，包括动能和势能。
    通过求解薛定谔方程，可以得到系统的能量本征值。
    """
    print(KnowledgeExtractionAgent(text=sample).extract())