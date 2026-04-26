"""
知识抽取模块 - LLM 客户端
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMClient:
    """LLM 客户端封装"""

    def __init__(self):
        settings = get_settings()
        self.api_key = settings.API or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = settings.BASE_URL or os.environ.get("OPENAI_BASE_URL", "")
        self.model = settings.MODEL or os.environ.get("OPENAI_MODEL", "gpt-4")

    def is_available(self) -> bool:
        """检查是否可用"""
        return bool(self.api_key or self.base_url)

    def extract_json(self, prompt: str) -> dict[str, Any]:
        """调用 LLM 并提取 JSON"""
        if not self.is_available():
            logger.warning("LLM 未配置，返回空结果")
            return {}

        try:
            import openai

            client = openai.Client(
                api_key=self.api_key,
                base_url=self.base_url,
            )

            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个教学内容分析专家，返回 JSON 格式。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=2000,
            )

            content = response.choices[0].message.content or ""
            return self._parse_json_output(content)

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            return {}

    def _parse_json_output(self, content: str) -> dict[str, Any]:
        """解析 LLM 输出的 JSON"""
        # 提取 ```json 和 ``` 之间的内容
        start = content.find("```json")
        if start >= 0:
            start += 7
            end = content.find("```", start)
            if end >= 0:
                content = content[start:end].strip()
        else:
            # 没有标记，尝试直接解析
            brace_start = content.find("{")
            brace_end = content.rfind("}")
            if brace_start >= 0 and brace_end > brace_start:
                content = content[brace_start: brace_end + 1]

        try:
            return json.loads(content)
        except json.JSONDecodeError:
            logger.error(f"无法解析为 JSON: {content[:200]}")
            return {}


class HeuristicExtractor:
    """启发式抽取器 - 当 LLM 不可用时使用"""

    def extract_from_chunk(self, content: str) -> list[dict]:
        """简单的启发式抽取"""
        points: list[dict] = []

        # 寻找标题和定义
        lines = content.splitlines()
        for i, line in enumerate(lines):
            line = line.strip()

            # 寻找可能的定义
            if ("是" in line or "：" in line or ":" in line) and len(line) < 100:
                if any(keyword in line for keyword in ["定义", "概念", "定理", "定律"]):
                    points.append({
                        "title": line.split("：")[0].split(":")[0].split("是")[0].strip(),
                        "content": line,
                        "type": "concept",
                        "difficulty": 0.5,
                        "importance": 0.6,
                    })
                elif len(line) > 10 and i + 2 < len(lines):
                    points.append({
                        "title": line[:30] + "..." if len(line) > 30 else line,
                        "content": line + "\n" + "\n".join(lines[i+1:i+3]),
                        "type": "fact",
                        "difficulty": 0.4,
                        "importance": 0.5,
                    })

        if not points:
            points.append({
                "title": lines[0][:50] if lines else "内容片段",
                "content": content,
                "type": "summary",
                "difficulty": 0.3,
                "importance": 0.4,
            })

        return points
