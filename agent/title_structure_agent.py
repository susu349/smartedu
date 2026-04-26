import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import FewShotPromptTemplate, PromptTemplate
from langchain_openai import ChatOpenAI

from env.openai_compat import chat_openai_thinking_extra
from env.settings import get_settings
from model.prompt_catalog import PromptCatalog
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


class TitleStructureAgent:
    """从 MD 前若干字符抽取目录结构，写入 title.json。"""

    load_dotenv()
    examples = PromptCatalog.prompt["t_examples"]
    system = PromptCatalog.prompt["t_system"]
    example_prompt = PromptTemplate(
        input_variables=["input", "output"],
        template="输入: {input}\n输出: {output}",
    )
    few_shot = FewShotPromptTemplate(
        examples=examples,
        example_prompt=example_prompt,
        prefix=system,
        suffix="input:{input}\nout:",
        input_variables=["input"],
    )

    def __init__(self, path: str, out_dir: str | Path | None = None):
        s = get_settings()
        self.Ocr_Input_dir = path
        self.Ocr_Output_dir = Path(out_dir) if out_dir is not None else s.output_dir
        self.PDF_NAME = Path(self.Ocr_Input_dir).resolve().stem
        self.MD_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / f"{self.PDF_NAME}.md"
        self.TITLE_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "title.json"
        self.model = ChatOpenAI(
            api_key=s.title_openai_api_key or os.getenv("API"),
            base_url=s.title_openai_base_url or os.getenv("BASE_URL"),
            model=s.title_openai_model or os.getenv("MODEL"),
            temperature=0,
            **chat_openai_thinking_extra(s.title_llm_enable_thinking),
        )

    def model_ask(self, prompt):
        return self.model.invoke(prompt)

    def get_title(self, text: str):
        chain = self.few_shot | self.model | JsonOutputParser()
        return chain.invoke(input={"input": text})

    def main(self):
        s = get_settings()
        text = self.MD_PATH.read_text(encoding="utf-8")
        n = min(len(text), max(1, s.title_md_max_chars))
        title_json = self.get_title(text[:n])
        self.TITLE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(self.TITLE_PATH, "w", encoding="utf-8") as file:
            json.dump(title_json, file, ensure_ascii=False, indent=4)
        log.info(
            "title.json 已写入（截取 MD 前 %s / 总 %s 字符）: %s",
            n,
            len(text),
            self.TITLE_PATH.resolve(),
        )


TitleModel = TitleStructureAgent

if __name__ == "__main__":
    TitleStructureAgent(
        path=r"1773294786006_数据结构(C语言) (周颜军) (z-library.sk, 1lib.sk, z-lib.sk).pdf"
    ).main()
