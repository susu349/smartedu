from env.bootstrap import apply_huggingface_mirror

apply_huggingface_mirror()

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import FewShotPromptTemplate, PromptTemplate
from langchain_openai import ChatOpenAI
from sklearn.metrics.pairwise import cosine_similarity

from agent.embedding_loader import get_sentence_transformer
from env.openai_compat import chat_openai_thinking_extra
from env.settings import AppSettings, get_settings, resolve_embedding_load_source
from model.prompt_catalog import PromptCatalog
from security_logging.logger_factory import get_logger
from agent.rerank_loader import get_cross_encoder
from langchain_core.messages import HumanMessage
from tool.levenshtein_line_match import pick_best_original_line, top_k_original_lines

load_dotenv()

log = get_logger(__name__)

_s = get_settings()
os.environ.setdefault("HF_HOME", str(_s.hf_home))

# 正文里 Markdown 标题行中的「x.y」节号（与 title.json 中「7.8 xxx」对齐）
_HEAD_SECTION_NUM = re.compile(r"^#+\s*(\d+(?:\.\d+)+)")
# 目录/标题字符串里的节号（优先带点分层，避免把「图9-12」当成 9.12）
_FIRST_DOTTED_SECTION = re.compile(r"(\d+(?:\.\d+)+)")


def _first_dotted_section_number(text: str) -> str | None:
    if not text or not str(text).strip():
        return None
    m = _FIRST_DOTTED_SECTION.search(str(text).strip())
    return m.group(1) if m else None


def _heading_indices_for_section_num(lines: list[str], num_key: str) -> list[int]:
    """返回以 # 开头且标题节号等于 num_key 的行下标（如 ## 7.8一些…）。"""
    if not num_key:
        return []
    out: list[int] = []
    for i, raw in enumerate(lines):
        m = _HEAD_SECTION_NUM.match(raw.strip())
        if m and m.group(1) == num_key:
            out.append(i)
    return out


def get_title(path) -> dict:
    """得到title"""
    with open(path, 'r', encoding='utf-8') as json_file:
        json_data = json.load(json_file)
    return json_data


def get_text(path):
    """链式返回"""
    with open(path) as text_file:
        text_data = text_file.read()
    return text_data


def return_section(title: dict) -> list:
    data_list = []
    for i in title:
        list = title[f'{i}']
    for i in list:
        for m in i:
            list_m = i[f'{m}']
            for n in list_m:
                if type(n) == type(title):
                    for o in n:
                        data_list.append(o)
                else:
                    data_list.append(n)
    return data_list


def process_text(text) -> str:
    return text.replace(' ', '')


def remove_numbers(text: str) -> str:
    """
    去除文本中的数字，但保留其他字符

    Args:
        text: 原始文本

    Returns:
        去除数字后的文本
    """
    import re
    # 去除所有数字（包括小数点、小数点前后的数字）
    # 匹配模式：\d+\.?\d* 匹配整数或小数
    # 例如：1, 1.1, 1.2, 10, 10.5 等
    # 也匹配 "1.1"、"1.2" 这样的格式
    text_no_numbers = re.sub(r'\d+\.?\d*', '', text)
    # 清理多余的空格
    text_no_numbers = re.sub(r'\s+', ' ', text_no_numbers)
    # 清理开头和结尾的空格
    text_no_numbers = text_no_numbers.strip()
    # 清理可能出现的连续标点符号（如 ".." 或 "::"）
    text_no_numbers = re.sub(r'([:：.。])\1+', r'\1', text_no_numbers)
    # 清理可能出现的 "# " 或 "data: " 后的多余空格
    text_no_numbers = re.sub(r'(#|data:)\s+', r'\1', text_no_numbers)
    return text_no_numbers


def remove_before_target(long_string, target_string):
    """
    在长字符串中找到目标字符串的位置，并去除目标字符串前的所有字符。
    """
    position = long_string.find(target_string)
    if position != -1:
        return long_string[position:]
    else:
        return long_string


def get_first_line(text):
    """
    返回字符串中第一个换行符前的部分。
    如果没有换行符，则返回整个字符串。
    """
    if text is None:
        return ""

    newline_index = text.find('\n')
    if newline_index != -1:
        return text[:newline_index]
    else:
        return text


def remove_and_return_chars(long_string, target_string):
    """
    删除长字符串中目标字符串之前的所有字符，并返回被删除的部分。
    """
    position = long_string.find(target_string)
    if position != -1:
        removed_chars = long_string[:position]
        return removed_chars
    else:
        return ''


def remove_empty_lines(text):
    """
    删除字符串中的空行
    """
    lines = text.split('\n')
    non_empty_lines = [line for line in lines if line.strip() != '']
    return '\n'.join(non_empty_lines)


class SectionLocatorAgent:
    """定位章节切片起点，生成 start.json / index.json。

    默认不调用定位 LLM（SECTION_LOCATOR_USE_LLM=false）：直接用 dim_search（默认莱文斯坦；
    SECTION_LOCATOR_USE_EMBEDDING=true 时嵌入 + 低相似度则莱文斯坦）。需要旧版「先 LLM 再兜底」时设
    SECTION_LOCATOR_USE_LLM=true。
    """

    examples = PromptCatalog.prompt["r_examples"]
    system = PromptCatalog.prompt["r_system"]

    example_prompt = PromptTemplate(
        input_variables=["data", "input", "output"],
        template="输入:{data}\n {input}\n输出: {output}",
    )

    prompt = FewShotPromptTemplate(
        examples=examples,
        example_prompt=example_prompt,
        prefix=system,
        suffix='\n错误示例{{"start":"data:5.4实例7:七段数码管绘制"}}\ndata:{data}\ninput:{input}\nout:',
        input_variables=["index", "data", "input"],
    )

    def __init__(self, path, out_dir=None, embedding_model_path: str | Path | None = None):
        s = get_settings()
        self._embed_source = resolve_embedding_load_source(embedding_model_path)
        self.Ocr_Input_dir = path
        self.Ocr_Output_dir = Path(out_dir) if out_dir is not None else s.output_dir
        self.PDF_NAME = Path(self.Ocr_Input_dir).resolve().stem
        self.MD_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / f"{self.PDF_NAME}.md"
        self.TITLE_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "title.json"
        self.TITLE_TEXT = self.TITLE_PATH.read_text(encoding="utf-8")
        self.TITLE = json.loads(self.TITLE_TEXT)
        self.INDEX_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "index.json"
        self.NEW_MD_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "new.md"
        self.START_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "start.json"
        self.TXT_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / ".txt"
        api_key = s.title_openai_api_key or os.getenv("API")
        base_url = s.title_openai_base_url or os.getenv("BASE_URL")
        model_name = s.title_openai_model or os.getenv("MODEL")
        _think = chat_openai_thinking_extra(s.locator_llm_enable_thinking)
        self._locator_use_llm = s.locator_use_llm
        self._locator_use_embedding = s.locator_use_embedding
        self._locator_embed_min_similarity = s.locator_embed_min_similarity
        self.model: ChatOpenAI | None = None
        if self._locator_use_llm:
            self.model = ChatOpenAI(
                api_key=api_key,
                base_url=base_url,
                model=model_name,
                temperature=0,
                **_think,
            )
        self._post_llm: ChatOpenAI | None = None
        if s.locator_post_llm:
            self._post_llm = ChatOpenAI(
                api_key=api_key,
                base_url=base_url,
                model=model_name,
                temperature=0,
                **_think,
            )

    @property
    def embed_model(self):
        return get_sentence_transformer(self._embed_source)

    def _normalize_locator_fragment(self, s: str) -> str:
        s = get_first_line(s or "")
        return s.replace(" ", "").replace("：", ":").replace("data:", "")

    def _resolve_start(
        self, text: str, section_title: str, *, use_tail_window: bool
    ) -> str:
        """首节用 use_tail_window=True（与旧 LLM 版一致，仅 LLM 路径截 text[50:]）。"""
        if self._locator_use_llm and self.model is not None:
            window = text[50:] if use_tail_window else text
            out = self.model_search(window, section_title, model=self.model)
            if out != "none":
                frag = self._normalize_locator_fragment(out["start"])
                log.info(
                    "locator tier=0_llm title=%r start=%r",
                    (section_title or "")[:120],
                    frag[:120] if frag else "",
                )
                return frag
            log.info(
                "locator tier=0_llm miss → dim_search title=%r",
                (section_title or "")[:120],
            )
            return self._normalize_locator_fragment(section_title)
        line, _tier = self.dim_search(text, section_title)
        if line:
            return self._normalize_locator_fragment(line)
        return self._normalize_locator_fragment(section_title)

    def model_search(self, text: str, index: str, model) -> dict:
        prompt = self.prompt

        try:
            chain = self.prompt | model | StrOutputParser()
            out = eval(chain.invoke(input={'index': index, 'input': text[:40000], 'data': index}).replace('```json',
                                                                                                          '').replace(
                '```', ''))
        except:
            out = 'none'
        print(out)
        return out

    def _post_hoc_refine(
        self,
        *,
        tag_sec: str,
        tag_sec_no_numbers: str,
        corpus_o: list[str],
        corpus_n: list[str],
        baseline: str,
        exit_tier: int,
        s: AppSettings,
    ) -> tuple[str, int]:
        """在弱匹配之后：6 向量重排候选池 → 7 CrossEncoder 精排 → 8 LLM 选行。"""
        if not baseline or not (
            s.locator_post_embed or s.locator_post_rerank or s.locator_post_llm
        ):
            return baseline, exit_tier

        def _clip(x: str, n: int = 160) -> str:
            x = x.replace("\n", " ")
            return x if len(x) <= n else x[: n - 3] + "..."

        k = min(s.locator_post_top_k, len(corpus_o))
        pool = top_k_original_lines(corpus_o, corpus_n, tag_sec_no_numbers, k)
        if baseline not in pool:
            pool = [baseline] + [x for x in pool if x != baseline][: max(0, k - 1)]

        work = list(pool)
        current = baseline
        max_tier = exit_tier

        if s.locator_post_embed and work:
            try:
                em = self.embed_model
                docs_n = [remove_numbers(w) for w in work]
                mat = em.encode(
                    [tag_sec_no_numbers] + docs_n,
                    convert_to_tensor=False,
                    batch_size=32,
                    show_progress_bar=False,
                )
                sims = cosine_similarity(mat[0:1], mat[1:])[0]
                idx = int(sims.argmax())
                best_sim = float(sims[idx])
                if best_sim >= s.locator_post_embed_min_sim:
                    current = work[idx]
                    max_tier = max(max_tier, 6)
                    log.info(
                        "dim_search tier=6_post_embed_rerank sim=%.4f (min=%.4f) line=%r",
                        best_sim,
                        s.locator_post_embed_min_sim,
                        _clip(current),
                    )
                else:
                    log.info(
                        "dim_search tier=6_post_embed_rerank skipped sim=%.4f < min=%.4f",
                        best_sim,
                        s.locator_post_embed_min_sim,
                    )
                order = sorted(
                    range(len(work)), key=lambda i: float(sims[i]), reverse=True
                )
                work = [work[i] for i in order[: min(8, len(work))]]
            except Exception as e:
                log.warning("dim_search tier=6_post_embed_rerank error: %s", e)

        if s.locator_post_rerank and work:
            try:
                ce = get_cross_encoder(s.locator_rerank_model)
                pairs_ce = [(tag_sec[:512], w[:512]) for w in work]
                scores = ce.predict(pairs_ce, show_progress_bar=False)
                scores_list = (
                    scores.tolist() if hasattr(scores, "tolist") else list(scores)
                )
                j = max(range(len(scores_list)), key=lambda i: float(scores_list[i]))
                current = work[j]
                max_tier = max(max_tier, 7)
                log.info(
                    "dim_search tier=7_cross_encoder_rerank idx=%s score=%.4f line=%r",
                    j,
                    float(scores_list[j]),
                    _clip(current),
                )
            except Exception as e:
                log.warning("dim_search tier=7_cross_encoder_rerank error: %s", e)

        if self._post_llm is not None and work:
            try:
                show = work[:10]
                body = "\n".join(f"[{i}] {_clip(t, 280)}" for i, t in enumerate(show))
                msg = (
                    "下面是从教材 OCR 文本中取出的若干行（可能含章节标题、图注、表格、正文）。\n"
                    "请选出与目录条目最对应的一行，作为「该节在正文中的起始标题行」。\n"
                    f"目录条目：{tag_sec[:400]!r}\n\n{body}\n\n"
                    "只回答一个 0～9 的整数，表示方括号中的行号。不要输出其它文字。"
                )
                r = self._post_llm.invoke([HumanMessage(content=msg)])
                txt = str(r.content or "").strip()
                mm = re.search(r"\d+", txt)
                if mm:
                    picked = int(mm.group(0))
                    if 0 <= picked < len(show):
                        current = show[picked]
                        max_tier = max(max_tier, 8)
                        log.info(
                            "dim_search tier=8_post_llm chose=[%s] line=%r",
                            picked,
                            _clip(current),
                        )
                    else:
                        log.info(
                            "dim_search tier=8_post_llm out_of_range raw=%r",
                            txt[:120],
                        )
                else:
                    log.info("dim_search tier=8_post_llm no_digit raw=%r", txt[:120])
            except Exception as e:
                log.warning("dim_search tier=8_post_llm error: %s", e)

        return current, max_tier

    def dim_search(self, text, tag_sec) -> tuple[str, int]:
        """
        1～5：主链；6～8：后跳（POST_* 且 tier≥POST_MIN_TIER，默认仅 tier5）。
        """
        s = get_settings()
        log.debug("dim_search query=%r", (tag_sec or "")[:200])

        text_corpus_original: list[str] = []
        text_corpus_no_numbers: list[str] = []

        for line in text.split("\n"):
            line = line.strip()
            if len(line) > 0:
                text_corpus_original.append(line)
                text_corpus_no_numbers.append(remove_numbers(line))

        if not text_corpus_original:
            return "", 0

        tag_sec_no_numbers = remove_numbers(tag_sec)
        tnorm = tag_sec_no_numbers.strip()
        num_key = _first_dotted_section_number(tag_sec)
        heading_idxs = _heading_indices_for_section_num(text_corpus_original, num_key)

        def _clip(s: str, n: int = 160) -> str:
            s = s.replace("\n", " ")
            return s if len(s) <= n else s[: n - 3] + "..."

        def _finish(line: str, tier: int) -> tuple[str, int]:
            if (
                line
                and tier >= s.locator_post_min_tier
                and (
                    s.locator_post_embed
                    or s.locator_post_rerank
                    or s.locator_post_llm
                )
            ):
                return self._post_hoc_refine(
                    tag_sec=tag_sec,
                    tag_sec_no_numbers=tag_sec_no_numbers,
                    corpus_o=text_corpus_original,
                    corpus_n=text_corpus_no_numbers,
                    baseline=line,
                    exit_tier=tier,
                    s=s,
                )
            return line, tier

        for orig, nn in zip(text_corpus_original, text_corpus_no_numbers):
            if nn.strip() == tnorm:
                log.info(
                    "dim_search tier=1_exact tag=%r line=%r",
                    _clip(tag_sec),
                    _clip(orig),
                )
                return _finish(orig, 1)

        if len(heading_idxs) == 1:
            o = text_corpus_original[heading_idxs[0]]
            log.info(
                "dim_search tier=2_unique_section_heading num=%s line=%r",
                num_key,
                _clip(o),
            )
            return _finish(o, 2)

        if heading_idxs:
            sub_o = [text_corpus_original[i] for i in heading_idxs]
            sub_n = [text_corpus_no_numbers[i] for i in heading_idxs]
            line, _bi = pick_best_original_line(sub_o, sub_n, tag_sec_no_numbers)
            log.info(
                "dim_search tier=3_heading_levenshtein num=%s n_candidates=%s line=%r",
                num_key,
                len(heading_idxs),
                _clip(line or ""),
            )
            return _finish(line or "", 3)

        if self._locator_use_embedding:
            try:
                corpus_embeddings = self.embed_model.encode(
                    text_corpus_no_numbers,
                    convert_to_tensor=False,
                    batch_size=32,
                    show_progress_bar=False,
                )
                target_embedding = self.embed_model.encode(
                    [tag_sec_no_numbers],
                    convert_to_tensor=False,
                )
                similarities = cosine_similarity(target_embedding, corpus_embeddings)[0]
                most_similar_idx = int(similarities.argmax())
                max_sim = float(similarities[most_similar_idx])
                if max_sim >= self._locator_embed_min_similarity:
                    out = text_corpus_original[most_similar_idx]
                    log.info(
                        "dim_search tier=4_embedding sim=%.4f (min=%.4f) line=%r",
                        max_sim,
                        self._locator_embed_min_similarity,
                        _clip(out),
                    )
                    return _finish(out, 4)
                log.info(
                    "dim_search tier=4_embedding skipped sim=%.4f < min=%.4f → tier5",
                    max_sim,
                    self._locator_embed_min_similarity,
                )
            except Exception as e:
                log.warning("dim_search tier=4_embedding error → tier5: %s", e)

        line, _bi = pick_best_original_line(
            text_corpus_original,
            text_corpus_no_numbers,
            tag_sec_no_numbers,
        )
        log.info("dim_search tier=5_global_levenshtein line=%r", _clip(line or ""))
        return _finish(line or "", 5)

    def process__text(self, text, data_list):
        """
        处理输入的文本，根据 data_list 中的每个项提取相关片段，
        找到每个片段的开始和结束部分，并将处理结果保存到 JSON 文件。
        """
        origin_text = text
        start_list=[]
        text = remove_empty_lines(text).replace(' ', '').replace('：', ':').replace('data:', '').replace(' 11',
                                                                                                             ' 1.1').replace(
            ' 12', ' 1.2').replace(' 13', ' 1.3').replace(' 14', ' 1.4').replace(' 15', ' 1.5').replace(' 16',
                                                                                                        ' 1.6').replace(
            ' 17', ' 1.7').replace(' 18', ' 1.8').replace(' 19', ' 1.9')

        start = self._resolve_start(text, data_list[0], use_tail_window=True)
        position = text.find(start)
        if position == -1:
            # 兜底搜索不要再截断开头，否则当标题刚好在窗口起始附近时会被直接截掉
            start, _ = self.dim_search(text, start)
            position = text.find(start)
        text = remove_before_target(text, start)
        n = 1
        data = {}
        start_list.append(start)
        for m in range(len(data_list)):
            if m == len(data_list) - 1:
                break
            start = self._resolve_start(
                text, data_list[m + 1], use_tail_window=False
            )
            position = text.find(start)
            if position == -1:
                start, _ = self.dim_search(text, start)
                position = text.find(start)
            start_list.append(start)
            data[data_list[n - 1]] = remove_and_return_chars(text, start)
            text = remove_before_target(text, start)
            n += 1


        print("-"*10)
        print("start list:", start_list)
        old_dict={}
        new_dict = {}
        index_dict = {}
        index_list = []
        old_list=origin_text.split('\n')
        for m in range(len(old_list)):
            old_dict[m] = old_list[m]
            new_dict[m] = remove_empty_lines(old_list[m]).replace(' ', '').replace('：', ':').replace('data:', '').replace(' 11',
                                                                                                             ' 1.1').replace(
            ' 12', ' 1.2').replace(' 13', ' 1.3').replace(' 14', ' 1.4').replace(' 15', ' 1.5').replace(' 16',
                                                                                                        ' 1.6').replace(
            ' 17', ' 1.7').replace(' 18', ' 1.8').replace(' 19', ' 1.9')

        for m in range(len(start_list)):
            for k,v in new_dict.items():
                if v == start_list[m]:
                    index_list.append(k)
                    break
                # 标题层级可能由 LLM 给成 `#` 或 `##`，这里两边都去掉 `#` 再比对
                if v.replace('#','')==start_list[m].replace('#',''):
                    index_list.append(k)
                    break
        print("-"*100)
        print("index_list:", index_list)

        count = 1
        for m in range(len(index_list)):
            for k,v in old_dict.items():
                if k == index_list[m]:
                    index_dict[count] = v
            count += 1
        print("-" * 100)
        print("index_dict:", index_dict)
        print(
            self.START_PATH
        )
        with open(self.START_PATH, 'w', encoding='utf-8') as dat_f:
            json.dump(index_dict, dat_f, ensure_ascii=False, indent=2)



        data[data_list[-1]] = text

        # 保存处理结果到 JSON 文件
        with open(self.INDEX_PATH, 'w', encoding='utf-8') as dat_f:
            json.dump(data, dat_f, ensure_ascii=False, indent=2)
        return data

    def main(self):
        text = self.MD_PATH.read_text(encoding='utf-8')
        with open(self.TITLE_PATH, 'r', encoding='utf-8') as dat_f:
            json_data = json.load(dat_f)
        title_json = get_title(self.TITLE_PATH)
        data_list = title_json = return_section(title_json)
        self.process__text(text, data_list)

MixSearch = SectionLocatorAgent

if __name__ == "__main__":
    SectionLocatorAgent(
        path=r"1773294786006_数据结构(C语言) (周颜军) (z-library.sk, 1lib.sk, z-lib.sk).pdf"
    ).main()
