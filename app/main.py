"""
SmartEdu FastAPI 入口（重构版本）。

包含：
- 原有 API（保持兼容）
- 新增流水线 API（v1/pipeline）
"""

from __future__ import annotations

import sys
from pathlib import Path

# 确保项目根目录在 sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles

# 导入原有路由（保持兼容）
from api.routes_edu_interface import router as edu_interface_router
from api.routes_kb import router as kb_router
from api.routes_learning import router as learning_router

# 导入新的流水线 API
from app.api.v1.pipeline import router as pipeline_router

from app.core.config import get_settings

# 读取版本
_VERSION_FILE = PROJECT_ROOT / "version.py"
__version__ = "2.0.0"
if _VERSION_FILE.exists():
    try:
        with open(_VERSION_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("__version__"):
                    __version__ = line.split("=")[1].strip().strip("\"'")
                    break
    except Exception:
        pass


# 创建 app
settings = get_settings()
app = FastAPI(
    title="SmartEdu PDF 学习系统",
    description="智能 PDF 解析、知识抽取、练习题生成",
    version=__version__,
)

# ========== 注册路由 ==========

# 原有 API（保持兼容）
app.include_router(edu_interface_router)
app.include_router(kb_router)
app.include_router(learning_router)

# 新增流水线 API
app.include_router(pipeline_router)

# ========== 静态文件 ==========
_WEBUI_DIR = PROJECT_ROOT / "webui"
if _WEBUI_DIR.is_dir():
    app.mount("/ui", StaticFiles(directory=str(_WEBUI_DIR), html=True), name="webui")


# ========== 基础端点 ==========

@app.get("/")
async def root_redirect() -> RedirectResponse:
    if _WEBUI_DIR.is_dir():
        return RedirectResponse(url="/ui/pipeline.html", status_code=302)
    return RedirectResponse(url="/docs", status_code=302)


@app.get("/ui/")
async def ui_index() -> FileResponse:
    """返回知识图谱主页"""
    return FileResponse(_WEBUI_DIR / "index.html")


@app.get("/health")
async def health_check() -> dict:
    """健康检查"""
    return {
        "status": "healthy",
        "version": __version__,
        "environment": settings.ENV
    }


@app.on_event("startup")
async def _startup() -> None:
    """启动时初始化"""
    settings.ensure_dirs()


# ========== 启动（本地开发用） ==========

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.is_development
    )
