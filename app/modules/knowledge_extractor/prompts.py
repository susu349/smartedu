"""
知识抽取模块 - Prompt 管理
"""

from __future__ import annotations


class PromptManager:
    """Prompt 管理器"""

    @staticmethod
    def knowledge_extraction(chunk_content: str) -> str:
        """知识点抽取 Prompt"""
        return f"""你是一位教学内容专家。请从以下文本中抽取知识点。

文本内容：
{chunk_content}

请返回 JSON 格式，包含：
- "points": 知识点数组，每个知识点包括：
  - "title": 知识点标题（简短明确）
  - "content": 知识点内容（详细说明）
  - "type": 类型（concept/fact/theorem/example/exercise/summary）
  - "difficulty": 难度 0-1（0 简单，1 困难）
  - "importance": 重要性 0-1（0 不重要，1 非常重要）

示例：
{{
  "points": [
    {{
      "title": "导数的定义",
      "content": "导数表示函数在某一点的瞬时变化率，定义为 Δx→0 时 (f(x+Δx)-f(x))/Δx 的极限",
      "type": "concept",
      "difficulty": 0.7,
      "importance": 0.95
    }}
  ]
}}

请仅返回 JSON，不要额外说明。"""

    @staticmethod
    def relation_inference(points: list[dict]) -> str:
        """关系推断 Prompt"""
        point_titles = "\n".join([f"- {i}: {p['title']}" for i, p in enumerate(points)])
        point_descriptions = "\n".join([f"{i}: {p['title']} - {p['content'][:100]}" for i, p in enumerate(points)])

        return f"""请分析以下知识点之间的关系：

知识点列表：
{point_titles}

详细内容：
{point_descriptions}

请返回 JSON 格式的关系：
{{
  "relations": [
    {{
      "from_index": 0,
      "to_index": 1,
      "type": "prerequisite/related/instance_of/part_of/similar",
      "strength": 0.8,
      "description": "简单说明为什么有这个关系"
    }}
  ]
}}

"type" 说明：
- prerequisite: 是前置知识（学习顺序）
- related: 内容相关
- instance_of: 是实例
- part_of: 是一部分
- similar: 相似知识点

"strength" 0-1: 关系强度

请只返回 JSON。"""

    @staticmethod
    def question_generation(knowledge_point: dict) -> str:
        """问题生成 Prompt（供模块三使用）"""
        return f"""请为以下知识点生成自测题目：

知识点标题：{knowledge_point['title']}
内容：{knowledge_point['content']}
难度：{knowledge_point['difficulty']}

请生成：
1. 2 道单选题
2. 1 道判断题
3. 1 道简答题

返回 JSON 格式：
{{
  "questions": [
    {{
      "type": "single_choice",
      "question": "...",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "A",
      "explanation": "..."
    }},
    {{
      "type": "true_false",
      "question": "...",
      "answer": true,
      "explanation": "..."
    }},
    {{
      "type": "short_answer",
      "question": "...",
      "reference_answer": "..."
    }}
  ]
}}"""
