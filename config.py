"""兼容入口：旧代码 `from config import PROMPT` 仍可用。"""

from model.prompt_catalog import PromptCatalog as PROMPT

__all__ = ["PROMPT"]
