import json
from pathlib import Path

from env.settings import get_settings
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


def _marker_find_variants(needle: str) -> list[str]:
    """同一目录行在正文里可能是「无 #」「## 」等，依次尝试。"""
    if not needle:
        return []
    s = needle.strip()
    out: list[str] = []
    for x in (needle, s):
        if x and x not in out:
            out.append(x)
    if s:
        if not s.lstrip().startswith("#"):
            h = "## " + s.lstrip()
            if h not in out:
                out.append(h)
        else:
            collapsed = " ".join(s.split())
            if collapsed != s and collapsed not in out:
                out.append(collapsed)
    return out


def _find_in_text(haystack: str, needle: str, start: int) -> int:
    for cand in _marker_find_variants(needle):
        j = haystack.find(cand, start)
        if j >= 0:
            return j
    return -1


class MarkdownChunkIndexer:
    """按 start.json 切分全书 md，写入 index.json 与 md_file/*.md。"""

    def __init__(self, path: str, outdir: str | Path | None = None):
        s = get_settings()
        self.Ocr_Input_dir = path
        self.Ocr_Output_dir = Path(outdir) if outdir is not None else s.output_dir
        self.PDF_NAME = Path(self.Ocr_Input_dir).resolve().stem
        self.MD_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / f"{self.PDF_NAME}.md"
        self.TITLE_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "title.json"
        self.TITLE_TEXT = self.TITLE_PATH.read_text(encoding="utf-8")
        self.TITLE = json.loads(self.TITLE_TEXT)
        self.INDEX_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "index.json"
        self.NEW_MD_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "new.md"
        self.START_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "start.json"
        self.TXT_PATH = self.Ocr_Output_dir / self.PDF_NAME / "auto" / ".txt"
        self.md_file = self.Ocr_Output_dir / self.PDF_NAME / "auto" / "md_file"

    def build_chunk_files(self):
        full = self.MD_PATH.read_text(encoding="utf-8")
        with open(self.START_PATH, encoding="utf-8") as f:
            start = json.load(f)
        keys = sorted(start.keys(), key=lambda x: int(str(x)))
        chunks: dict[str, str] = {}

        positions: list[tuple[str, int, str]] = []
        search_from = 0
        for m in keys:
            now = start[m]
            pos = _find_in_text(full, now, search_from)
            if pos < 0:
                log.warning(
                    "md_file 切片：在正文中找不到起点 marker key=%s repr=%r（从 offset %s 起搜）",
                    m,
                    (now or "")[:200],
                    search_from,
                )
                positions.append((m, -1, now))
                continue
            positions.append((m, pos, now))
            search_from = pos + 1

        n = len(positions)
        for i, (m, pos, now) in enumerate(positions):
            if pos < 0:
                chunks[m] = ""
                continue
            if i + 1 < n:
                next_pos = positions[i + 1][1]
                if next_pos < 0:
                    end = len(full)
                    log.warning(
                        "md_file 切片：下一节无有效起点 key=%s，本块延伸到文末", m
                    )
                elif next_pos < pos:
                    log.warning(
                        "md_file 切片：下一节起点早于本节 key=%s，本块置空", m
                    )
                    chunks[m] = ""
                    continue
                else:
                    end = next_pos
            else:
                end = len(full)
            chunks[m] = full[pos:end]

        with open(self.INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(chunks, f, ensure_ascii=False, indent=4)
        self.md_file.mkdir(parents=True, exist_ok=True)
        for k, v in chunks.items():
            chunk_path = self.md_file / f"{k}.md"
            with open(chunk_path, "w", encoding="utf-8") as f:
                f.write(v)

    def get_idnex(self):
        """兼容旧方法名。"""
        return self.build_chunk_files()


_index = MarkdownChunkIndexer

if __name__ == "__main__":
    MarkdownChunkIndexer(
        path=r"1773294786006_数据结构(C语言) (周颜军) (z-library.sk, 1lib.sk, z-lib.sk).pdf"
    ).build_chunk_files()
