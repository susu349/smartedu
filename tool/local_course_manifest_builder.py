import json
from pathlib import Path

from env.settings import get_settings
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


def build_local_course_manifest(path: str, outdir: str | Path | None = None) -> None:
    """由 title.json 生成 local.json（与历史逻辑一致，修正输出根路径）。"""
    s = get_settings()
    outdir = Path(outdir) if outdir is not None else s.output_dir
    pdf_name = Path(path).resolve().stem
    title_path = outdir / pdf_name / "auto" / "title.json"
    localdir = outdir / pdf_name / "auto" / "local.json"
    with open(title_path, "r", encoding="utf-8") as f:
        json_data = json.load(f)
    local_json_data = {}
    count = 1
    for book_key in json_data:
        chapter_list = []
        for n in json_data[book_key]:
            dict_2 = {}
            for p in n:
                dict_3 = {}
                section_src = n[p]
                if isinstance(section_src, dict):
                    for q in section_src:
                        md_chunk_path = outdir / pdf_name / "auto" / "md_file" / f"{count}.md"
                        dict_3[q] = str(md_chunk_path)
                        count += 1
                else:
                    for q in section_src:
                        md_chunk_path = outdir / pdf_name / "auto" / "md_file" / f"{count}.md"
                        try:
                            dict_3[q] = str(md_chunk_path)
                        except TypeError:
                            for inner in q:
                                dict_3[inner] = str(md_chunk_path)
                        count += 1
                if not dict_3:
                    log.warning(
                        "章「%s」下未解析到任何小节（title.json 中该章列表为空或结构异常），"
                        "course_sections 将无对应节。",
                        p,
                    )
                dict_2[p] = dict_3
            chapter_list.append(dict_2)
        local_json_data[book_key] = chapter_list
    with open(localdir, "w", encoding="utf-8") as f:
        json.dump(local_json_data, f, ensure_ascii=False, indent=4)
    log.info("local.json 已写入: %s", localdir.resolve())


builder = build_local_course_manifest

if __name__ == "__main__":
    build_local_course_manifest(
        path=r"1773294786006_数据结构(C语言) (周颜军) (z-library.sk, 1lib.sk, z-lib.sk).pdf"
    )
