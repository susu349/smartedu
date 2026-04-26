import sys
from pathlib import Path

# 保证无论从何处启动 uvicorn（如 python -m uvicorn api.main:app），都能 import src/agent/tool
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from api.routes_edu_interface import router as edu_interface_router
from api.routes_kb import router as kb_router
from api.routes_learning import router as learning_router
from version import __version__

_WEBUI_DIR = _PROJECT_ROOT / "webui"

app = FastAPI(title="SmartEdu PDF 流水线", version=__version__)
app.include_router(edu_interface_router)
app.include_router(kb_router)
app.include_router(learning_router)

if _WEBUI_DIR.is_dir():
    app.mount("/ui", StaticFiles(directory=str(_WEBUI_DIR), html=True), name="webui")


@app.get("/")
async def root_redirect() -> RedirectResponse:
    if _WEBUI_DIR.is_dir():
        return RedirectResponse(url="/ui/", status_code=302)
    return RedirectResponse(url="/docs", status_code=302)


@app.on_event("startup")
async def _startup() -> None:
    from db.ensure_pipeline_tables import ensure_pipeline_tables

    try:
        await ensure_pipeline_tables()
    except Exception:
        import logging

        logging.getLogger(__name__).exception(
            "ensure_pipeline_tables 启动时失败，请检查 MySQL"
        )
