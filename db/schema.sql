-- SmartEdu 课程流水线所需表结构
-- 使用方式（示例）：
--   mysql -u root -p < db/schema.sql
-- 或在客户端中执行本文件。库名默认 smart，与 .env 中 MYSQL_DATABASE 一致。

CREATE DATABASE IF NOT EXISTS `smart`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `smart`;

-- 课程主表（与接口文档 CoursesDO 对应；pipeline 入库前需先有 course_id）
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 章（与 course_sections / course_knowledge 中的 chapter_id 对应）
CREATE TABLE IF NOT EXISTS `course_chapters` (
  `course_id`   BIGINT       NOT NULL COMMENT '课程 ID',
  `chapter_id`  INT          NOT NULL COMMENT '章序号（业务内递增）',
  `title`       VARCHAR(512) NOT NULL COMMENT '章标题',
  `sort_order`  INT          NOT NULL COMMENT '排序',
  `created_at`  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`course_id`, `chapter_id`),
  KEY `idx_course_chapters_course` (`course_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 节（小节），file_path 指向 md 切片等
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 知识点（同一节可多条）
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 知识点扩展信息（v2 全量 JSON：结论、证据、自测等；与 course_knowledge 1:1）
CREATE TABLE IF NOT EXISTS `course_knowledge_detail` (
  `knowledge_id` BIGINT UNSIGNED NOT NULL,
  `detail_json`    JSON         NOT NULL COMMENT '知识点结构化扩展（与 knowledge.json 中单条一致）',
  `updated_at`     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`knowledge_id`),
  CONSTRAINT `fk_ckd_knowledge`
    FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge` (`id`)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 知识点元数据（knowledge.json 结构：书名/章/节/版本等，与 course_knowledge 1:1）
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
