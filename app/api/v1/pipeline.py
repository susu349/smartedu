"""
模块一、二、三的流水线 API。

包含：
- POST /pipeline/parse-pdf - 解析 PDF（模块一）
- POST /pipeline/extract-knowledge - 知识抽取（模块二）
- POST /pipeline/generate-quizzes - 题目生成（模块三）
- POST /pipeline/run-all - 全流水线（三个模块）- 后台任务
- GET /pipeline/status/{task_id} - 查询任务进度
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, UploadFile, File, Query, Form, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.models.schemas import ApiResponse

# 导入我们的三个模块
from app.modules import parse_pdf, extract_knowledge, generate_quizzes

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/pipeline", tags=["pipeline"])


# ================ 任务状态管理 ================

class TaskStatus:
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStage:
    """任务阶段"""
    UPLOADING = "uploading"
    OCR = "ocr"
    TITLE = "title"
    LOCATE = "locate"
    CHUNK = "chunk"
    INSERTION = "insertion"
    MANIFEST = "manifest"
    KNOWLEDGE = "knowledge"
    QUIZ = "quiz"
    DATABASE = "database"
    DONE = "done"


class TaskState:
    """任务状态数据"""
    def __init__(self, task_id: str, course_id: int | None = None):
        self.task_id = task_id
        self.course_id = course_id
        self.status = TaskStatus.PENDING
        self.stage = TaskStage.UPLOADING
        self.progress = 0.0
        self.message = "等待开始"
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.result: dict | None = None
        self.error: str | None = None
        self.logs: list[str] = []
        self._lock = threading.Lock()

    def update(self, stage: str, progress: float, message: str):
        """更新状态"""
        with self._lock:
            self.stage = stage
            self.progress = progress
            self.message = message
            self.updated_at = datetime.now()
            self.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {message}")

    def set_running(self):
        """设置为运行中"""
        with self._lock:
            self.status = TaskStatus.RUNNING
            self.updated_at = datetime.now()

    def set_completed(self, result: dict):
        """设置为完成"""
        with self._lock:
            self.status = TaskStatus.COMPLETED
            self.result = result
            self.progress = 1.0
            self.updated_at = datetime.now()
            self.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] 完成！")

    def set_failed(self, error: str):
        """设置为失败"""
        with self._lock:
            self.status = TaskStatus.FAILED
            self.error = error
            self.updated_at = datetime.now()
            self.logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] 错误: {error}")

    def to_dict(self) -> dict:
        """转换为字典"""
        with self._lock:
            return {
                "task_id": self.task_id,
                "course_id": self.course_id,
                "status": self.status,
                "stage": self.stage,
                "progress": self.progress,
                "message": self.message,
                "created_at": self.created_at.isoformat(),
                "updated_at": self.updated_at.isoformat(),
                "result": self.result,
                "error": self.error,
                "logs": self.logs[-50:],  # 最近50条
            }


# 内存中的任务存储
_tasks: dict[str, TaskState] = {}
_tasks_lock = threading.Lock()


def create_task(course_id: int | None = None) -> TaskState:
    """创建新任务"""
    task_id = str(uuid.uuid4())
    task = TaskState(task_id, course_id)
    with _tasks_lock:
        _tasks[task_id] = task
    return task


def get_task(task_id: str) -> TaskState | None:
    """获取任务"""
    with _tasks_lock:
        return _tasks.get(task_id)


# ================ 响应模型 ================

class TaskStatusResponse(BaseModel):
    task_id: str = Field(..., description="任务ID")
    status: str = Field(..., description="状态: pending/running/completed/failed")
    stage: str = Field(..., description="当前阶段")
    progress: float = Field(..., description="进度 0-1")
    message: str = Field(..., description="状态消息")
    result: dict | None = Field(None, description="结果（完成时）")
    error: str | None = Field(None, description="错误（失败时）")
    logs: list[str] = Field(default_factory=list, description="日志")


class StartTaskResponse(BaseModel):
    task_id: str = Field(..., description="任务ID")
    message: str = Field(default="任务已启动", description="消息")


# ================ 后台任务运行器 ================

def _run_full_pipeline_task(task: TaskState, pdf_path: str, course_id: int | None):
    """在后台线程中运行完整流水线"""
    import sys
    from pathlib import Path

    try:
        task.set_running()
        task.update(TaskStage.UPLOADING, 0.05, "上传完成，开始处理...")

        # ========== 复用旧接口的完整 pipeline ==========
        sys.path.insert(0, str(Path(__file__).parent.parent.parent))

        from api.routes_edu_interface import _sync_pipeline_to_rows
        from db.mysql_repositories import insert_course_row

        settings = get_settings()

        # 如果没有 course_id，先创建课程
        if course_id is None:
            pdf_name = Path(pdf_path).stem
            course_name = pdf_name.replace("upload_", "").split("_", 2)[-1] if "_" in pdf_name else pdf_name
            course_name = course_name[:100]  # 限制长度

            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                course_id = loop.run_until_complete(
                    insert_course_row(
                        teacher_id=0,
                        course_name=course_name,
                        description="",
                        objectives="",
                        requirements="",
                        cover_url="",
                    )
                )
                task.course_id = course_id
            finally:
                loop.close()

        task.update(TaskStage.OCR, 0.1, "正在运行 MinerU OCR...")

        # 启动一个线程来监控 knowledge_build_progress.json
        stop_monitor = threading.Event()

        def monitor_knowledge_progress():
            """监控知识抽取进度"""
            import time
            last_pdf_stem = None
            for _ in range(600):  # 最多10分钟
                if stop_monitor.is_set():
                    break
                try:
                    if last_pdf_stem is None:
                        # 查找最新的 output 目录
                        out_dir = settings.DATA_DIR / "out"
                        if out_dir.exists():
                            dirs = sorted(out_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True)
                            for d in dirs:
                                if d.is_dir() and (d / "auto").exists():
                                    last_pdf_stem = d.name
                                    break
                    if last_pdf_stem:
                        progress_file = settings.DATA_DIR / "out" / last_pdf_stem / "auto" / "knowledge_build_progress.json"
                        if progress_file.exists():
                            data = json.loads(progress_file.read_text(encoding="utf-8"))
                            done = data.get("done", 0)
                            total = data.get("total", 1)
                            status = data.get("status", "")
                            msg = data.get("message", f"知识抽取中... {done}/{total}")

                            if status == "running":
                                # 知识抽取阶段
                                p = 0.5 + 0.35 * (done / max(total, 1))
                                task.update(TaskStage.KNOWLEDGE, min(p, 0.85), msg)
                            elif status == "completed":
                                task.update(TaskStage.KNOWLEDGE, 0.85, msg)
                                break
                except Exception:
                    pass
                time.sleep(2)

        monitor_thread = threading.Thread(target=monitor_knowledge_progress, daemon=True)
        monitor_thread.start()

        # 运行完整 pipeline（这是同步的，会阻塞直到完成）
        try:
            task.update(TaskStage.OCR, 0.15, "PDF 解析中...")
            sections, chapters, knowledge, pdf_stem = _sync_pipeline_to_rows(pdf_path, course_id)
        finally:
            stop_monitor.set()
            monitor_thread.join(timeout=5)

        task.update(TaskStage.DATABASE, 0.90, "写入数据库...")

        # 数据已经由 _sync_pipeline_to_rows 写入数据库了

        task.update(TaskStage.DONE, 1.0, "完成！")

        # 返回结果
        result = {
            "course_id": course_id,
            "pdf_stem": pdf_stem,
            "chapters_count": len(chapters),
            "sections_count": len(sections),
            "knowledge_count": len(knowledge),
        }
        task.set_completed(result)

    except Exception as e:
        logger.exception("流水线运行失败")
        task.set_failed(str(e))
    finally:
        # 清理临时文件
        try:
            if os.path.exists(pdf_path) and pdf_path.startswith(tempfile.gettempdir()):
                os.unlink(pdf_path)
        except Exception:
            pass


# ================ API 端点 ================

class ParsePDFResponse(BaseModel):
    output_dir: str = Field(..., description="输出目录")
    total_chunks: int = Field(..., description="分块数量")
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")


class ExtractKnowledgeResponse(BaseModel):
    output_dir: str = Field(..., description="输出目录")
    total_points: int = Field(..., description="知识点数量")
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")


class GenerateQuizzesResponse(BaseModel):
    output_dir: str = Field(..., description="输出目录")
    total_questions: int = Field(..., description="题目数量")
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")


class FullPipelineResponse(BaseModel):
    parse_output_dir: str = Field(..., description="解析输出目录")
    extract_output_dir: str = Field(..., description="抽取输出目录")
    quiz_output_dir: str = Field(..., description="题目输出目录")
    total_chunks: int = Field(..., description="分块数量")
    total_points: int = Field(..., description="知识点数量")
    total_questions: int = Field(..., description="题目数量")
    total_time_seconds: float = Field(..., description="总耗时秒")
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")


def create_error_response(message: str, code: int = 500) -> dict:
    return ApiResponse(
        code=code,
        message=message,
        data=None
    ).dict()


def create_success_response(data: Any, message: str = "成功") -> dict:
    return ApiResponse(
        code=0,
        message=message,
        data=data
    ).dict()


@router.post("/parse-pdf", response_model=ApiResponse)
async def parse_pdf_endpoint(
    file: UploadFile = File(...),
    course_id: int | None = Query(None, description="课程 ID"),
    skip_ocr: bool = Query(False, description="是否跳过 OCR"),
) -> Any:
    """解析 PDF（模块一）"""
    settings = get_settings()
    logger.info(f"接收到解析请求: file={file.filename}, course_id={course_id}")

    # 保存上传的文件
    try:
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="smartedu_upload_") as f:
            content = await file.read()
            f.write(content)
            temp_pdf_path = Path(f.name)

        logger.info(f"保存临时文件: {temp_pdf_path}")

        # 运行模块一
        result = parse_pdf(
            str(temp_pdf_path),
            skip_ocr=skip_ocr,
            course_id=course_id
        )

        if not result.success:
            logger.error(f"解析失败: {result.error_message}")
            return create_error_response(result.error_message or "解析失败")

        # 清理临时文件
        temp_pdf_path.unlink(missing_ok=True)

        # 构造响应
        response_data = {
            "output_dir": str(result.output_dir),
            "total_chunks": result.total_chunks,
            "success": result.success,
            "message": f"解析完成，共 {result.total_chunks} 个分块"
        }

        return create_success_response(response_data, "PDF 解析成功")

    except Exception as e:
        logger.exception("解析 PDF 异常")
        return create_error_response(f"解析失败: {str(e)}")


@router.post("/extract-knowledge", response_model=ApiResponse)
async def extract_knowledge_endpoint(
    source_dir: str = Query(..., description="模块一输出目录"),
    use_llm: bool = Query(True, description="是否使用 LLM"),
    concurrency: int = Query(6, ge=1, le=32, description="并发数"),
) -> Any:
    """知识抽取（模块二）"""
    settings = get_settings()
    logger.info(f"接收到抽取请求: source_dir={source_dir}")

    source_path = Path(source_dir)
    if not source_path.exists():
        return create_error_response(f"目录不存在: {source_dir}", code=400)

    try:
        result = extract_knowledge(
            source_dir,
            use_llm=use_llm,
            concurrency=concurrency
        )

        if not result.success:
            logger.error(f"抽取失败: {result.error_message}")
            return create_error_response(result.error_message or "抽取失败")

        response_data = {
            "output_dir": str(result.output_dir),
            "total_points": result.extracted_points,
            "success": result.success,
            "message": f"抽取完成，共 {result.extracted_points} 个知识点"
        }

        return create_success_response(response_data, "知识抽取成功")

    except Exception as e:
        logger.exception("知识抽取异常")
        return create_error_response(f"抽取失败: {str(e)}")


@router.post("/generate-quizzes", response_model=ApiResponse)
async def generate_quizzes_endpoint(
    source_dir: str = Query(..., description="模块二输出目录"),
    questions_per_point: int = Query(3, ge=1, le=10, description="每个知识点题目数"),
) -> Any:
    """题目生成（模块三）"""
    settings = get_settings()
    logger.info(f"接收到题目生成请求: source_dir={source_dir}")

    source_path = Path(source_dir)
    if not source_path.exists():
        return create_error_response(f"目录不存在: {source_dir}", code=400)

    try:
        result = generate_quizzes(
            source_dir,
            questions_per_point=questions_per_point
        )

        if not result.success:
            logger.error(f"生成失败: {result.error_message}")
            return create_error_response(result.error_message or "生成失败")

        response_data = {
            "output_dir": str(result.output_dir),
            "total_questions": result.generated_questions,
            "success": result.success,
            "message": f"生成完成，共 {result.generated_questions} 个题目"
        }

        return create_success_response(response_data, "题目生成成功")

    except Exception as e:
        logger.exception("题目生成异常")
        return create_error_response(f"生成失败: {str(e)}")


@router.post("/run-all", response_model=ApiResponse)
async def run_all_endpoint(
    file: UploadFile = File(...),
    course_id: int | None = Query(None, description="课程 ID"),
    course_name: str | None = Query(None, description="课程名称（创建新课程时使用）"),
) -> Any:
    """完整流水线（后台任务）"""
    settings = get_settings()
    logger.info(f"接收到完整流水线请求: file={file.filename}")

    # 保存上传的文件
    try:
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="smartedu_full_") as f:
            content = await file.read()
            f.write(content)
            temp_pdf_path = Path(f.name)

        logger.info(f"保存临时文件: {temp_pdf_path}")

        # 创建任务
        task = create_task(course_id)
        task.update(TaskStage.UPLOADING, 0.01, "文件已上传，准备开始...")

        # 在后台线程中运行
        thread = threading.Thread(
            target=_run_full_pipeline_task,
            args=(task, str(temp_pdf_path), course_id),
            daemon=True
        )
        thread.start()

        # 返回任务ID
        return create_success_response({
            "task_id": task.task_id
        }, "任务已启动，请查询状态获取进度")

    except Exception as e:
        logger.exception("启动流水线失败")
        return create_error_response(f"启动失败: {str(e)}")


@router.get("/status/{task_id}", response_model=ApiResponse)
async def get_task_status_endpoint(task_id: str) -> Any:
    """查询任务状态"""
    task = get_task(task_id)
    if not task:
        return create_error_response(f"任务不存在: {task_id}", code=404)

    return create_success_response(task.to_dict(), "获取状态成功")


@router.get("/tasks", response_model=ApiResponse)
async def list_tasks_endpoint() -> Any:
    """列出所有任务（调试用）"""
    with _tasks_lock:
        tasks_list = [t.to_dict() for t in _tasks.values()]
    return create_success_response({"tasks": tasks_list}, "获取成功")
