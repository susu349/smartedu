import os

from env.settings import get_settings


def ocr_from_pdf_to_txt(input_path: str, output_dir: str | None = None, **kwargs) -> int:
    s = get_settings()
    out = output_dir if output_dir is not None else str(s.output_dir)
    cmd = f'mineru -p "{input_path}" -o "{out}" -b pipeline'
    os.system(cmd)
    return 1


if __name__ == "__main__":
    from pathlib import Path

    path = r""
    ocr_from_pdf_to_txt(input_path=path)
