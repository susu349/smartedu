-- 跨书跨课程知识库（MySQL 结构化层）
-- 使用：mysql -u root -p smart < db/kb_schema.sql
-- 依赖：已存在 `smart` 库（见 db/schema.sql）

USE `smart`;

-- ---------- 资源 ----------
CREATE TABLE IF NOT EXISTS `kb_book` (
  `book_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `title` VARCHAR(512) NOT NULL DEFAULT '',
  `authors` VARCHAR(512) NULL DEFAULT NULL,
  `isbn` VARCHAR(32) NULL DEFAULT NULL,
  `source_path` VARCHAR(2048) NOT NULL DEFAULT '',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`book_id`),
  KEY `idx_kb_book_source` (`source_path`(255))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 与现有 course_id 对齐：由业务写入，不自增
CREATE TABLE IF NOT EXISTS `kb_course` (
  `course_id` BIGINT UNSIGNED NOT NULL,
  `name` VARCHAR(256) NOT NULL DEFAULT '',
  `domain_id` BIGINT UNSIGNED NULL DEFAULT NULL COMMENT '主领域（可选）',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`course_id`),
  KEY `idx_kb_course_domain` (`domain_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_domain` (
  `domain_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `parent_id` BIGINT UNSIGNED NULL DEFAULT NULL,
  `name` VARCHAR(256) NOT NULL,
  `path` VARCHAR(512) NOT NULL DEFAULT '' COMMENT '如 electronics/analog',
  `sort_order` INT NOT NULL DEFAULT 0,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`domain_id`),
  KEY `idx_kb_domain_parent` (`parent_id`),
  KEY `idx_kb_domain_path` (`path`(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_course_domain` (
  `course_id` BIGINT UNSIGNED NOT NULL,
  `domain_id` BIGINT UNSIGNED NOT NULL,
  PRIMARY KEY (`course_id`, `domain_id`),
  KEY `idx_kb_course_domain_domain` (`domain_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_section` (
  `section_pk` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `book_id` BIGINT UNSIGNED NOT NULL,
  `course_id` BIGINT UNSIGNED NOT NULL,
  `chapter_id` INT NOT NULL,
  `section_id` INT NOT NULL,
  `title` VARCHAR(512) NOT NULL DEFAULT '',
  `md_path` VARCHAR(2048) NULL DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`section_pk`),
  UNIQUE KEY `uk_kb_section_loc` (`book_id`, `course_id`, `chapter_id`, `section_id`),
  KEY `idx_kb_section_book` (`book_id`),
  KEY `idx_kb_section_course` (`course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_chunk` (
  `chunk_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `section_pk` BIGINT UNSIGNED NOT NULL,
  `chunk_index` INT NOT NULL COMMENT '对应 md_file 编号',
  `text_hash` CHAR(64) NOT NULL DEFAULT '' COMMENT 'sha256 hex',
  `md_path` VARCHAR(2048) NULL DEFAULT NULL,
  `plain_text` MEDIUMTEXT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`chunk_id`),
  UNIQUE KEY `uk_kb_chunk_section_idx` (`section_pk`, `chunk_index`),
  KEY `idx_kb_chunk_hash` (`text_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------- 概念图谱 ----------
CREATE TABLE IF NOT EXISTS `kb_concept` (
  `concept_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `canonical_name` VARCHAR(512) NOT NULL,
  `concept_type` VARCHAR(64) NOT NULL DEFAULT 'concept' COMMENT 'concept/theorem/method/...',
  `domain_id` BIGINT UNSIGNED NULL DEFAULT NULL,
  `definition_md` MEDIUMTEXT NULL,
  `summary_md` MEDIUMTEXT NULL,
  `card_json` JSON NULL COMMENT '完整 v2 卡片或聚合 JSON',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`concept_id`),
  KEY `idx_kb_concept_domain` (`domain_id`),
  KEY `idx_kb_concept_name` (`canonical_name`(191))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_concept_alias` (
  `alias_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `concept_id` BIGINT UNSIGNED NOT NULL,
  `alias` VARCHAR(512) NOT NULL,
  `lang` VARCHAR(16) NOT NULL DEFAULT 'zh',
  `normalized` VARCHAR(512) NOT NULL DEFAULT '' COMMENT '小写去空白等',
  PRIMARY KEY (`alias_id`),
  UNIQUE KEY `uk_kb_alias_norm` (`normalized`(191)),
  KEY `idx_kb_alias_concept` (`concept_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_concept_relation` (
  `rel_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `src_concept_id` BIGINT UNSIGNED NOT NULL,
  `dst_concept_id` BIGINT UNSIGNED NOT NULL,
  `rel_type` VARCHAR(64) NOT NULL COMMENT 'prerequisite/part_of/contrast_with/used_in/...',
  `weight` DOUBLE NULL DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`rel_id`),
  KEY `idx_kb_rel_src` (`src_concept_id`),
  KEY `idx_kb_rel_dst` (`dst_concept_id`),
  KEY `idx_kb_rel_type` (`rel_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------- 证据与抽取批次 ----------
CREATE TABLE IF NOT EXISTS `kb_evidence` (
  `evidence_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `concept_id` BIGINT UNSIGNED NULL DEFAULT NULL,
  `chunk_id` BIGINT UNSIGNED NOT NULL,
  `quote` VARCHAR(2048) NOT NULL,
  `why` VARCHAR(1024) NULL DEFAULT NULL,
  `offset_hint` VARCHAR(256) NULL DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`evidence_id`),
  KEY `idx_kb_evidence_concept` (`concept_id`),
  KEY `idx_kb_evidence_chunk` (`chunk_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_extraction_run` (
  `run_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `book_id` BIGINT UNSIGNED NOT NULL,
  `model` VARCHAR(128) NULL DEFAULT NULL,
  `prompt_version` VARCHAR(64) NULL DEFAULT NULL,
  `started_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `ended_at` TIMESTAMP NULL DEFAULT NULL,
  `status` VARCHAR(32) NOT NULL DEFAULT 'running',
  PRIMARY KEY (`run_id`),
  KEY `idx_kb_run_book` (`book_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_chunk_extraction` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `chunk_id` BIGINT UNSIGNED NOT NULL,
  `run_id` BIGINT UNSIGNED NOT NULL,
  `result_json` JSON NULL,
  `review_json` JSON NULL,
  `quality_score` DOUBLE NULL DEFAULT NULL COMMENT '总体质量 0-1',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_kb_chunk_run` (`chunk_id`, `run_id`),
  KEY `idx_kb_ce_run` (`run_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_section_note` (
  `note_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `section_pk` BIGINT UNSIGNED NOT NULL,
  `run_id` BIGINT UNSIGNED NOT NULL,
  `note_md` MEDIUMTEXT NULL,
  `key_takeaways_json` JSON NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`note_id`),
  KEY `idx_kb_note_section` (`section_pk`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------- 学习者 ----------
CREATE TABLE IF NOT EXISTS `kb_learner` (
  `learner_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(256) NULL DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`learner_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_learner_concept_state` (
  `learner_id` BIGINT UNSIGNED NOT NULL,
  `concept_id` BIGINT UNSIGNED NOT NULL,
  `seen_count` INT NOT NULL DEFAULT 0,
  `mastery` DOUBLE NOT NULL DEFAULT 0.0 COMMENT '0-1',
  `last_seen_at` TIMESTAMP NULL DEFAULT NULL,
  PRIMARY KEY (`learner_id`, `concept_id`),
  KEY `idx_kb_lcs_concept` (`concept_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `kb_learner_event` (
  `event_id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `learner_id` BIGINT UNSIGNED NOT NULL,
  `chunk_id` BIGINT UNSIGNED NULL DEFAULT NULL,
  `concept_id` BIGINT UNSIGNED NULL DEFAULT NULL,
  `event_type` VARCHAR(32) NOT NULL COMMENT 'view/quiz_correct/quiz_wrong',
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`event_id`),
  KEY `idx_kb_le_learner` (`learner_id`),
  KEY `idx_kb_le_concept` (`concept_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
