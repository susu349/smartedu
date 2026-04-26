"""启动时确保 pipeline 相关表存在（含 course_knowledge_detail）。"""

from __future__ import annotations

import asyncio

import asyncmy

from env.settings import mysql_config_dict

_lock = asyncio.Lock()
_done = False

# 与 db/schema.sql 中 pipeline 部分一致，并补充 courses 主表
_DDL_STATEMENTS: tuple[str, ...] = (
    """
CREATE TABLE IF NOT EXISTS `courses` (
  `course_id` BIGINT NOT NULL AUTO_INCREMENT,
  `teacher_id` BIGINT NULL DEFAULT NULL,
  `course_name` VARCHAR(512) NOT NULL,
  `description` TEXT NULL,
  `objectives` TEXT NULL,
  `requirements` TEXT NULL,
  `score` INT NOT NULL DEFAULT 0,
  `is_deleted` TINYINT NOT NULL DEFAULT 0,
  `cover_url` VARCHAR(1024) NULL DEFAULT NULL,
  `pdf_source_path` VARCHAR(2048) NULL DEFAULT NULL COMMENT '最近一次解析的 PDF 路径或来源',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`course_id`),
  KEY `idx_courses_teacher` (`teacher_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS `course_chapters` (
  `course_id`   BIGINT       NOT NULL COMMENT '课程 ID',
  `chapter_id`  INT          NOT NULL COMMENT '章序号（业务内递增）',
  `title`       VARCHAR(512) NOT NULL COMMENT '章标题',
  `sort_order`  INT          NOT NULL COMMENT '排序',
  `created_at`  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`course_id`, `chapter_id`),
  KEY `idx_course_chapters_course` (`course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS `course_sections` (
  `course_id`   BIGINT        NOT NULL,
  `chapter_id`  INT           NOT NULL,
  `section_id`  INT           NOT NULL COMMENT '节序号（章内递增）',
  `title`       VARCHAR(512)  NOT NULL,
  `video_path`  VARCHAR(1024) NULL DEFAULT NULL,
  `file_path`   VARCHAR(2048) NULL DEFAULT NULL,
  `sort_order`  INT           NOT NULL,
  `created_at`  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`course_id`, `chapter_id`, `section_id`),
  KEY `idx_course_sections_course` (`course_id`),
  KEY `idx_course_sections_chapter` (`course_id`, `chapter_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS `course_knowledge` (
  `id`          BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `course_id`   BIGINT          NOT NULL,
  `chapter_id`  INT             NOT NULL,
  `section_id`  INT             NOT NULL,
  `title`       VARCHAR(512)    NOT NULL,
  `content`     MEDIUMTEXT      NOT NULL,
  `created_at`  TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_course_knowledge_lookup` (`course_id`, `chapter_id`, `section_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS `course_knowledge_detail` (
  `knowledge_id` BIGINT UNSIGNED NOT NULL,
  `detail_json`    JSON         NOT NULL,
  `updated_at`     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`knowledge_id`),
  CONSTRAINT `fk_ckd_knowledge`
    FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS `course_knowledge_meta` (
  `knowledge_id`    BIGINT UNSIGNED NOT NULL,
  `book_title`      VARCHAR(512)    NOT NULL DEFAULT '' COMMENT 'knowledge.json 顶层书名键',
  `chapter_title`   VARCHAR(512)    NOT NULL DEFAULT '' COMMENT '章标题',
  `section_title`   VARCHAR(512)    NOT NULL DEFAULT '' COMMENT '节标题',
  `section_version` VARCHAR(64)     NOT NULL DEFAULT '' COMMENT '节级 schema 版本，如 v2',
  `meta_json`       JSON            NULL COMMENT '节级其它键等扩展',
  `updated_at`      TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`knowledge_id`),
  CONSTRAINT `fk_ckmeta_knowledge`
    FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
)


async def ensure_pipeline_tables() -> None:
    """
    每次调用都会执行 course_knowledge_meta 的 CREATE IF NOT EXISTS（轻量），
    避免进程在合并该表 DDL 之前已把 _done 置位、导致永远不建元数据表。
    其余表仅在进程内首次执行一遍。
    """
    global _done
    async with _lock:
        cfg = mysql_config_dict()
        conn = await asyncmy.connect(**cfg)
        try:
            async with conn.cursor() as cur:
                await cur.execute(_DDL_STATEMENTS[-1].strip())
                if not _done:
                    for stmt in _DDL_STATEMENTS:
                        await cur.execute(stmt.strip())
                    _done = True
            await conn.commit()
        finally:
            conn.close()
