import re

from env.settings import get_settings


def convert_img_path_to_absolute(
    content: str, base_path: str | None = None
) -> str:
    s = get_settings()
    base = base_path if base_path is not None else str(s.output_dir).replace("\\", "/")
    if not base.endswith("/"):
        base = base + "/"
    pattern = r"!\[\]\(images/([^)]+)\)"

    def replace_match(match):
        img_filename = match.group(1)
        absolute_path = f"{base}images/{img_filename}"
        return f"![]({absolute_path})"

    return re.sub(pattern, replace_match, content)


if __name__ == "__main__":
    pass
