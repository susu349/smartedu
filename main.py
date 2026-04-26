"""服务入口：自项目根目录运行，保证各分层包可被解析。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    import uvicorn

    from env.bootstrap import apply_huggingface_mirror

    apply_huggingface_mirror()
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=False)
