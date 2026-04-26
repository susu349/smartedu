"""遍历 md_file 切片，调用 LLM 写入 knowledge.json。"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import os
import signal
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from env.settings import get_settings
from security_logging.logger_factory import get_logger

log = get_logger(__name__)


class KnowledgeBuildCancelled(Exception):
    """用户中断（Ctrl+C / SIGTERM）；进程退出码建议 130。"""


def _concurrency() -> int:
    raw = os.environ.get("KNOWLEDGE_CONCURRENCY", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return min(int(raw), 32)
    return 6


def _progress_enabled() -> bool:
    return os.environ.get("KNOWLEDGE_NO_PROGRESS", "").strip().lower() not in (
        "1",
        "true",
        "yes",
        "on",
    )


def _checkpoint_enabled() -> bool:
    return os.environ.get("KNOWLEDGE_NO_CHECKPOINT", "").strip().lower() not in (
        "1",
        "true",
        "yes",
        "on",
    )


def _title_sha256(title_path: Path) -> str:
    return hashlib.sha256(title_path.read_bytes()).hexdigest()


def _atomic_write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(path)


def _load_knowledge_checkpoint(
    path: Path,
    *,
    pdf_stem: str,
    max_chunks: int,
    total_chunks: int,
    title_sha256: str,
) -> dict[int, dict[Any, Any]]:
    """与当前任务一致则返回已完成的 by_count 片段，否则返回空（从头跑）。"""
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if raw.get("schema_version") != 1:
        return {}
    if raw.get("pdf_stem") != pdf_stem:
        return {}
    if int(raw.get("max_chunks", -1)) != int(max_chunks):
        return {}
    if int(raw.get("total_chunks", -1)) != int(total_chunks):
        return {}
    if raw.get("title_sha256") != title_sha256:
        return {}
    chunks = raw.get("chunks")
    if not isinstance(chunks, dict):
        return {}
    out: dict[int, dict[Any, Any]] = {}
    for k, v in chunks.items():
        try:
            ik = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(v, dict):
            out[ik] = v
    return out


def _build_checkpoint_payload(
    *,
    pdf_stem: str,
    max_chunks: int,
    total_chunks: int,
    title_sha256: str,
    by_count: dict[int, dict[Any, Any]],
) -> dict[str, Any]:
    chunks: dict[str, Any] = {str(i): by_count[i] for i in sorted(by_count.keys())}
    return {
        "schema_version": 1,
        "pdf_stem": pdf_stem,
        "max_chunks": int(max_chunks),
        "total_chunks": int(total_chunks),
        "title_sha256": title_sha256,
        "chunks": chunks,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def _skip_knowledge_review() -> bool:
    """为真时不调用审稿 LLM，抽取结果仅经 v2 结构校验（含 quality 补全）后写入。"""
    return os.environ.get("KNOWLEDGE_SKIP_REVIEW", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _progress_phase_label() -> str:
    if _skip_knowledge_review():
        return "抽取（仅格式校验，已关闭审稿）"
    return "抽取 + 审计(审稿)"


def _finalize_extracted_without_review(extracted: dict[str, Any]) -> dict[str, Any]:
    """不审稿：与审稿失败兜底一致，ensure_qualities + Pydantic 通过则放行。"""
    from model.knowledge_schema import KnowledgeExtractionV2, ensure_qualities_on_dict

    try:
        ex = extracted if isinstance(extracted, dict) else {}
        fixed = ensure_qualities_on_dict(dict(ex))
        data = KnowledgeExtractionV2.model_validate(fixed)
        return data.model_dump(mode="json")
    except Exception:
        return KnowledgeExtractionV2(knowledge_points=[]).model_dump(mode="json")


def _write_progress_file(
    path: Path,
    *,
    status: str,
    done: int,
    total: int,
    last_chunk: int | None = None,
    message: str = "",
) -> None:
    """写入人类可读的 JSON，便于 IDE / cat / Web 轮询查看。"""
    pct = round(100.0 * done / total, 1) if total else 0.0
    payload = {
        "status": status,
        "phase": _progress_phase_label(),
        "done": done,
        "total": total,
        "percent": pct,
        "last_completed_chunk_index": last_chunk,
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "message": message,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _process_chunk(text: str, q: Any) -> dict[Any, Any]:
    """单切片：抽取 + 可选审稿；异常分支与原顺序实现一致。"""
    from agent.knowledge_extraction_agent import KnowledgeExtractionAgent
    from agent.knowledge_review_agent import KnowledgeReviewAgent

    dict_3: dict[Any, Any] = {}
    skip = _skip_knowledge_review()
    try:
        extracted = KnowledgeExtractionAgent(text).extract()
        if skip:
            dict_3[q] = _finalize_extracted_without_review(extracted)
        else:
            reviewed = KnowledgeReviewAgent(
                chunk_text=text, extracted_json=extracted
            ).review()
            dict_3[q] = reviewed
    except Exception:
        for inner in q:
            extracted = KnowledgeExtractionAgent(text).extract()
            if skip:
                dict_3[inner] = _finalize_extracted_without_review(extracted)
            else:
                reviewed = KnowledgeReviewAgent(
                    chunk_text=text, extracted_json=extracted
                ).review()
                dict_3[inner] = reviewed
    return dict_3


def _run_parallel_jobs(
    chunk_jobs: list[tuple[int, str, Any]],
    *,
    progress_path: Path | None = None,
    checkpoint_path: Path | None = None,
    pdf_stem: str = "",
    max_chunks: int = 0,
    title_sha256: str = "",
) -> dict[int, dict[Any, Any]]:
    """并发跑切片；支持断点文件 knowledge_build_checkpoint.json（每片完成即落盘）。"""
    if not chunk_jobs:
        return {}

    total = len(chunk_jobs)
    loaded: dict[int, dict[Any, Any]] = {}
    if checkpoint_path is not None and _checkpoint_enabled() and title_sha256:
        loaded = _load_knowledge_checkpoint(
            checkpoint_path,
            pdf_stem=pdf_stem,
            max_chunks=max_chunks,
            total_chunks=total,
            title_sha256=title_sha256,
        )

    async def run_jobs() -> dict[int, dict[Any, Any]]:
        by_count: dict[int, dict[Any, Any]] = dict(loaded)
        pending = [(c, t, q) for c, t, q in chunk_jobs if c not in by_count]
        done_count = len(by_count)

        if progress_path is not None:
            msg = (
                f"断点恢复：已载入 {done_count}/{total} 片，待处理 {len(pending)} 片"
                if done_count
                else "开始并发处理切片"
            )
            _write_progress_file(
                progress_path,
                status="running",
                done=done_count,
                total=total,
                message=msg,
            )
        if done_count and _checkpoint_enabled():
            log.info(
                "知识点断点：已载入 %s/%s 片，待处理 %s 片",
                done_count,
                total,
                len(pending),
            )

        if not pending:
            if progress_path is not None:
                _write_progress_file(
                    progress_path,
                    status="merging",
                    done=total,
                    total=total,
                    message="已从断点集齐切片，正在写入 knowledge.json",
                )
            return dict(by_count)

        sem = asyncio.Semaphore(_concurrency())
        prog_lock = asyncio.Lock()

        async def one_job(c: int, txt: str, q: Any) -> tuple[int, dict[Any, Any]]:
            nonlocal done_count
            async with sem:
                result = await asyncio.to_thread(_process_chunk, txt, q)
            async with prog_lock:
                by_count[c] = result
                done_count += 1
                if checkpoint_path is not None and _checkpoint_enabled():
                    _atomic_write_json(
                        checkpoint_path,
                        _build_checkpoint_payload(
                            pdf_stem=pdf_stem,
                            max_chunks=max_chunks,
                            total_chunks=total,
                            title_sha256=title_sha256,
                            by_count=by_count,
                        ),
                    )
                if progress_path is not None:
                    tail = "，已写断点" if checkpoint_path and _checkpoint_enabled() else ""
                    _write_progress_file(
                        progress_path,
                        status="running",
                        done=done_count,
                        total=total,
                        last_chunk=c,
                        message=f"已完成 {done_count}/{total} 片（最近完成索引 {c}{tail}）",
                    )
                if checkpoint_path and _checkpoint_enabled():
                    log.info(
                        "知识点进度 %s/%s（切片 %s，已持久化断点）",
                        done_count,
                        total,
                        c,
                    )
                else:
                    log.info(
                        "知识点进度 %s/%s（切片 %s）",
                        done_count,
                        total,
                        c,
                    )
            return (c, result)

        loop = asyncio.get_running_loop()
        shutdown = asyncio.Event()

        def _request_shutdown() -> None:
            shutdown.set()

        main = threading.current_thread() is threading.main_thread()
        sigs: list[int] = [signal.SIGINT]
        if hasattr(signal, "SIGTERM"):
            sigs.append(signal.SIGTERM)
        if main:
            for sig in sigs:
                try:
                    loop.add_signal_handler(sig, _request_shutdown)
                except (NotImplementedError, ValueError, RuntimeError):
                    break

        workers = [
            asyncio.create_task(one_job(c, txt, q)) for c, txt, q in pending
        ]

        async def _cancel_on_shutdown() -> None:
            await shutdown.wait()
            for w in workers:
                w.cancel()

        shutdown_task = asyncio.create_task(_cancel_on_shutdown())
        try:
            results = await asyncio.gather(*workers, return_exceptions=True)
        finally:
            shutdown_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await shutdown_task
            if main:
                for sig in sigs:
                    try:
                        loop.remove_signal_handler(sig)
                    except (NotImplementedError, ValueError, RuntimeError):
                        break

        n_pending = len(pending)
        ok_count = sum(1 for r in results if type(r) is tuple)
        had_cancel = any(isinstance(r, asyncio.CancelledError) for r in results)
        if shutdown.is_set() and (had_cancel or ok_count < n_pending):
            prev_done = 0
            if progress_path is not None and progress_path.exists():
                try:
                    prev_done = int(
                        json.loads(progress_path.read_text(encoding="utf-8")).get(
                            "done", 0
                        )
                    )
                except Exception:
                    prev_done = 0
            if progress_path is not None:
                _write_progress_file(
                    progress_path,
                    status="cancelled",
                    done=prev_done,
                    total=total,
                    message="已终止；进度与断点文件已尽量保存，可重新运行续跑",
                )
            log.warning("知识点构建已终止，已完成 %s/%s 片", prev_done, total)
            raise KnowledgeBuildCancelled("用户中断")

        for r in results:
            if isinstance(r, BaseException):
                raise r

        if progress_path is not None:
            _write_progress_file(
                progress_path,
                status="merging",
                done=total,
                total=total,
                message="正在写入 knowledge.json",
            )
        return dict(by_count)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run_jobs())
    with ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(lambda: asyncio.run(run_jobs())).result()


def _build_knowledge_json_async(
    *,
    json_data: dict[str, Any],
    out: Path,
    pdf_name: str,
    knowledge_path: Path,
    max_chunks: int,
) -> None:
    """切片级并发：asyncio + to_thread，并发度由 KNOWLEDGE_CONCURRENCY 控制。"""

    chunk_jobs: list[tuple[int, str, Any]] = []
    count = 1
    reached_limit = False
    for book in json_data:
        for n in json_data[book]:
            for p in n:
                for q in n[p]:
                    if max_chunks and count > max_chunks:
                        reached_limit = True
                        break
                    md_chunk_path = out / pdf_name / "auto" / "md_file" / f"{count}.md"
                    with open(md_chunk_path, "r", encoding="utf-8") as mf:
                        text = mf.read()
                    chunk_jobs.append((count, text, q))
                    count += 1
                if reached_limit:
                    break
            if reached_limit:
                break
        if reached_limit:
            break

    progress_path: Path | None = None
    if _progress_enabled():
        progress_path = knowledge_path.parent / "knowledge_build_progress.json"

    title_path = knowledge_path.parent / "title.json"
    title_sha256 = _title_sha256(title_path)
    checkpoint_path: Path | None = None
    if _checkpoint_enabled():
        checkpoint_path = knowledge_path.parent / "knowledge_build_checkpoint.json"

    try:
        by_count = _run_parallel_jobs(
            chunk_jobs,
            progress_path=progress_path,
            checkpoint_path=checkpoint_path,
            pdf_stem=pdf_name,
            max_chunks=max_chunks,
            title_sha256=title_sha256,
        )

        local_json_data: dict[str, Any] = {}
        count = 1
        reached_limit = False
        for book in json_data:
            chapters: list[dict[str, Any]] = []
            for n in json_data[book]:
                dict_2: dict[str, Any] = {}
                for p in n:
                    dict_3: dict[Any, Any] = {}
                    for q in n[p]:
                        if max_chunks and count > max_chunks:
                            reached_limit = True
                            break
                        dict_3.update(by_count[count])
                        count += 1
                    dict_2[p] = dict_3
                    if reached_limit:
                        break
                chapters.append(dict_2)
                if reached_limit:
                    break
            local_json_data[book] = chapters
            if reached_limit:
                break

        with open(knowledge_path, "w", encoding="utf-8") as f:
            json.dump(local_json_data, f, ensure_ascii=False, indent=4)

        if checkpoint_path is not None:
            checkpoint_path.unlink(missing_ok=True)

        if progress_path is not None and chunk_jobs:
            _write_progress_file(
                progress_path,
                status="done",
                done=len(chunk_jobs),
                total=len(chunk_jobs),
                message=f"knowledge.json 已写入：{knowledge_path.name}",
            )
            log.info(
                "知识点全部完成 %s/%s，已写入 %s",
                len(chunk_jobs),
                len(chunk_jobs),
                knowledge_path,
            )
    except KnowledgeBuildCancelled:
        raise
    except KeyboardInterrupt:
        if progress_path is not None and chunk_jobs:
            prev_done = 0
            if progress_path.exists():
                try:
                    prev_done = int(
                        json.loads(progress_path.read_text(encoding="utf-8")).get(
                            "done", 0
                        )
                    )
                except Exception:
                    prev_done = 0
            _write_progress_file(
                progress_path,
                status="cancelled",
                done=prev_done,
                total=len(chunk_jobs),
                message="已终止（KeyboardInterrupt）",
            )
        raise
    except Exception as e:
        if progress_path is not None and chunk_jobs:
            prev_done = 0
            if progress_path.exists():
                try:
                    prev_done = int(json.loads(progress_path.read_text(encoding="utf-8")).get("done", 0))
                except Exception:
                    prev_done = 0
            _write_progress_file(
                progress_path,
                status="error",
                done=prev_done,
                total=len(chunk_jobs),
                message=str(e)[:800],
            )
        raise


def build_knowledge_json(pdf_path: str, out_dir: str | Path | None = None) -> None:
    s = get_settings()
    out = Path(out_dir) if out_dir is not None else s.output_dir
    pdf_name = Path(pdf_path).resolve().stem
    title_path = out / pdf_name / "auto" / "title.json"
    knowledge_path = out / pdf_name / "auto" / "knowledge.json"

    with open(title_path, "r", encoding="utf-8") as f:
        json_data = json.load(f)

    max_chunks_raw = os.environ.get("KNOWLEDGE_MAX_CHUNKS", "").strip()
    max_chunks = int(max_chunks_raw) if max_chunks_raw.isdigit() else 0

    # 默认并发抽取+审稿；若 KNOWLEDGE_CONCURRENCY=1 则等价为顺序（仍走同一套逻辑）。
    _build_knowledge_json_async(
        json_data=json_data,
        out=out,
        pdf_name=pdf_name,
        knowledge_path=knowledge_path,
        max_chunks=max_chunks,
    )


def knowledge_builder(path: str, outdir: str | Path | None = None) -> None:
    """兼容旧函数名。"""
    build_knowledge_json(path, outdir)
