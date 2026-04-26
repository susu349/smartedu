"""
知识抽取模块 - 主类
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from app.core.config import get_settings

from .llm_client import HeuristicExtractor, LLMClient
from .models import (
    ExtractResult,
    KnowledgeGraph,
    KnowledgePoint,
    KnowledgeRelation,
    KnowledgeType,
    RelationType,
)
from .prompts import PromptManager

logger = logging.getLogger(__name__)


class KnowledgeExtractor:
    """知识抽取器"""

    def __init__(
        self,
        output_base_dir: Path | str | None = None,
        *,
        concurrency: int | None = None,
        use_llm: bool = True,
    ):
        """
        初始化知识抽取器

        Args:
            output_base_dir: 输出目录（默认从配置读取）
            concurrency: 并发数
            use_llm: 是否使用 LLM（false 则使用启发式）
        """
        settings = get_settings()
        if output_base_dir is None:
            self.output_base_dir = settings.DATA_DIR / "knowledge"
        else:
            self.output_base_dir = Path(output_base_dir)

        self.output_base_dir.mkdir(parents=True, exist_ok=True)

        self.concurrency = concurrency or _get_env_int("KNOWLEDGE_CONCURRENCY", 6, min_v=1, max_v=32)
        self.use_llm = use_llm
        self.llm_client = LLMClient()
        self.heuristic_extractor = HeuristicExtractor()
        self.prompt_manager = PromptManager()

    def extract_from_chunks(
        self,
        chunks: list[dict],
        output_dir: Path | str | None = None,
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> ExtractResult:
        """
        从分块列表中抽取知识点

        Args:
            chunks: 分块列表（每个是 dict）
            output_dir: 输出目录
            progress_callback: 进度回调 (stage, done, total)

        Returns:
            抽取结果
        """
        result = ExtractResult(
            source_dir=Path("."),
            output_dir=Path(output_dir) if output_dir else self.output_base_dir,
            extract_start_time=datetime.now(),
            total_chunks=len(chunks),
        )

        try:
            logger.info(f"开始从 {len(chunks)} 个分块中抽取知识")

            # 抽取知识点
            if self.use_llm and self.llm_client.is_available():
                logger.info("使用 LLM 进行抽取")
                points = self._extract_with_llm(chunks, progress_callback)
            else:
                logger.info("使用启发式规则进行抽取（LLM 不可用）")
                points = self._extract_with_heuristic(chunks, progress_callback)

            result.knowledge_graph.points = points
            result.extracted_points = len(points)

            # 关系推断
            if len(points) >= 2:
                logger.info("推断知识点关系")
                relations = self._infer_relations(points)
                result.knowledge_graph.relations = relations

            result.success = True
            logger.info(f"抽取完成: {len(points)} 个知识点, {len(relations)} 个关系")

        except Exception as e:
            logger.exception("抽取失败")
            result.success = False
            result.error_message = str(e)

        result.extract_end_time = datetime.now()
        result.save()
        return result

    def extract_from_dir(
        self,
        source_dir: Path | str,
        output_dir: Path | str | None = None,
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> ExtractResult:
        """
        从模块一的输出目录中抽取（读取 chunks.jsonl）

        Args:
            source_dir: 模块一的输出目录
            output_dir: 输出目录
            progress_callback: 进度回调

        Returns:
            抽取结果
        """
        source_dir = Path(source_dir)
        chunks_file = source_dir / "chunks.jsonl"

        if not chunks_file.exists():
            raise FileNotFoundError(f"未找到 chunks.jsonl: {chunks_file}")

        chunks = []
        with open(chunks_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    chunks.append(json.loads(line))

        logger.info(f"读取到 {len(chunks)} 个分块")

        result = self.extract_from_chunks(chunks, output_dir=output_dir, progress_callback=progress_callback)
        result.source_dir = source_dir
        return result

    def _extract_with_llm(
        self,
        chunks: list[dict],
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> list[KnowledgePoint]:
        """使用 LLM 抽取"""
        all_points: list[KnowledgePoint] = []

        def process_chunk(idx: int, chunk: dict) -> list[KnowledgePoint]:
            content = chunk.get("content", "")
            chunk_id = chunk.get("id", f"chunk_{idx}")
            section_path = chunk.get("section_path", [])

            prompt = self.prompt_manager.knowledge_extraction(content)
            llm_result = self.llm_client.extract_json(prompt)

            points = llm_result.get("points", [])
            knowledge_points = []
            for p in points:
                kp = KnowledgePoint(
                    id=_generate_point_id(chunk_id, p.get("title", "")),
                    title=p.get("title", ""),
                    content=p.get("content", ""),
                    knowledge_type=KnowledgeType(p.get("type", "concept")),
                    difficulty=float(p.get("difficulty", 0.5)),
                    importance=float(p.get("importance", 0.5)),
                    source_chunk_id=chunk_id,
                    section_path=section_path.copy(),
                )
                knowledge_points.append(kp)
            return knowledge_points

        with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
            futures = {executor.submit(process_chunk, i, c): i for i, c in enumerate(chunks)}

            completed = 0
            for future in as_completed(futures):
                completed += 1
                try:
                    points = future.result()
                    all_points.extend(points)
                    if progress_callback:
                        progress_callback("extracting", completed, len(chunks))
                except Exception as e:
                    logger.error(f"处理分块失败: {e}")

        return all_points

    def _extract_with_heuristic(
        self,
        chunks: list[dict],
        progress_callback: Callable[[str, int, int], None] | None = None,
    ) -> list[KnowledgePoint]:
        """使用启发式抽取"""
        all_points: list[KnowledgePoint] = []

        for idx, chunk in enumerate(chunks):
            content = chunk.get("content", "")
            chunk_id = chunk.get("id", f"chunk_{idx}")
            section_path = chunk.get("section_path", [])

            extracted = self.heuristic_extractor.extract_from_chunk(content)

            for p in extracted:
                kp = KnowledgePoint(
                    id=_generate_point_id(chunk_id, p.get("title", "")),
                    title=p.get("title", ""),
                    content=p.get("content", ""),
                    knowledge_type=KnowledgeType(p.get("type", "concept")),
                    difficulty=float(p.get("difficulty", 0.5)),
                    importance=float(p.get("importance", 0.5)),
                    source_chunk_id=chunk_id,
                    section_path=section_path.copy(),
                )
                all_points.append(kp)

            if progress_callback:
                progress_callback("extracting", idx + 1, len(chunks))

        return all_points

    def _infer_relations(self, points: list[KnowledgePoint]) -> list[KnowledgeRelation]:
        """推断关系（简化版本，主要基于章节路径）"""
        relations: list[KnowledgeRelation] = []

        # 1. 同一章节的知识点是 related
        section_groups: dict[str, list[KnowledgePoint]] = {}
        for p in points:
            section_key = " | ".join(p.section_path) if p.section_path else "root"
            if section_key not in section_groups:
                section_groups[section_key] = []
            section_groups[section_key].append(p)

        # 为同一章节的知识点建立 related 关系
        for section, section_points in section_groups.items():
            for i in range(len(section_points)):
                for j in range(i + 1, len(section_points)):
                    a = section_points[i]
                    b = section_points[j]
                    if a.id != b.id:
                        relations.append(KnowledgeRelation(
                            id=f"rel_{a.id}_{b.id}",
                            from_id=a.id,
                            to_id=b.id,
                            relation_type=RelationType.RELATED,
                            strength=0.6,
                            description="同章节内容相关",
                        ))

        # 2. 简单的前置关系（基于顺序）
        if len(section_groups) == 1:
            section_points = list(section_groups.values())[0]
            for i in range(len(section_points) - 1):
                prev = section_points[i]
                curr = section_points[i + 1]
                if prev.section_path == curr.section_path:
                    relations.append(KnowledgeRelation(
                        id=f"rel_seq_{prev.id}_{curr.id}",
                        from_id=prev.id,
                        to_id=curr.id,
                        relation_type=RelationType.PREREQUISITE,
                        strength=0.3,
                        description="学习顺序假设",
                    ))

        return relations


# 辅助函数
def _generate_point_id(chunk_id: str, title: str) -> str:
    """生成知识点 ID"""
    hash_input = f"{chunk_id}|{title}".encode("utf-8")
    hash_str = hashlib.md5(hash_input).hexdigest()[:8]
    return f"kp_{hash_str}"


def _get_env_int(name: str, default: int, min_v: int = 1, max_v: int = 100) -> int:
    import os
    raw = os.environ.get(name, "")
    if raw.isdigit():
        v = int(raw)
        return max(min_v, min(v, max_v))
    return default
