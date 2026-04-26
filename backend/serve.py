"""兼容：自 backend 目录启动时请使用 `python ../main.py`（项目根）。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.main import app

if __name__ == "__main__":
    import uvicorn

    from env.bootstrap import apply_huggingface_mirror

    apply_huggingface_mirror()
    uvicorn.run(app, host="0.0.0.0", port=8000)
