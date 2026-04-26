# SmartEdu 数据库设计文档

| 项 | 内容 |
|----|------|
| 文档版本 | v2.0 |
| 编写日期 | 2026-04-26 |
| 数据库 | MySQL 8.0+ |
| 字符集 | utf8mb4_unicode_ci |

---

## 1. 数据库命名规范

### 1.1 命名约定

| 对象类型 | 规范 | 示例 |
|---------|------|------|
| 数据库 | 小写，下划线分隔 | `smartedu` |
| 表名 | 小写，复数，下划线分隔 | `courses`, `learners` |
| 字段名 | 小写，下划线分隔 | `course_id`, `created_at` |
| 主键 | `id` 或 `xxx_id` | `id`, `course_id` |
| 外键 | `xxx_id` | `course_id` |
| 索引 | `idx_xxx_yyy` | `idx_courses_teacher` |
| 唯一键 | `uk_xxx_yyy` | `uk_learner_knowledge` |

### 1.2 通用字段约定

| 字段名 | 类型 | 说明 |
|--------|------|------|
| `created_at` | TIMESTAMP | 创建时间，默认 CURRENT_TIMESTAMP |
| `updated_at` | TIMESTAMP | 更新时间，自动更新 |
| `is_deleted` | TINYINT | 软删除标记，0=未删除，1=已删除 |

---

## 2. 表结构设计

### 2.1 课程相关表

#### 表：`courses`（课程表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `course_id` | BIGINT | NO | AUTO_INCREMENT | 课程 ID（主键） |
| `teacher_id` | BIGINT | YES | NULL | 教师 ID |
| `course_name` | VARCHAR(512) | NO | | 课程名称 |
| `description` | TEXT | YES | NULL | 课程描述 |
| `objectives` | TEXT | YES | NULL | 课程目标 |
| `requirements` | TEXT | YES | NULL | 前置要求 |
| `cover_url` | VARCHAR(1024) | YES | NULL | 封面图片 URL |
| `pdf_source_path` | VARCHAR(2048) | YES | NULL | PDF 源文件路径 |
| `is_deleted` | TINYINT | NO | 0 | 软删除标记 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`course_id`)
- INDEX `idx_courses_teacher` (`teacher_id`)

---

#### 表：`course_chapters`（章表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `course_id` | BIGINT | NO | | 课程 ID |
| `chapter_id` | INT | NO | | 章序号（课程内递增） |
| `title` | VARCHAR(512) | NO | | 章标题 |
| `sort_order` | INT | NO | | 排序 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |

**索引**：
- PRIMARY KEY (`course_id`, `chapter_id`)
- INDEX `idx_chapters_course` (`course_id`)

---

#### 表：`course_sections`（节表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `course_id` | BIGINT | NO | | 课程 ID |
| `chapter_id` | INT | NO | | 章 ID |
| `section_id` | INT | NO | | 节序号（章内递增） |
| `title` | VARCHAR(512) | NO | | 节标题 |
| `video_path` | VARCHAR(1024) | YES | NULL | 视频路径 |
| `file_path` | VARCHAR(2048) | YES | NULL | 内容文件路径（md） |
| `sort_order` | INT | NO | | 排序 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |

**索引**：
- PRIMARY KEY (`course_id`, `chapter_id`, `section_id`)
- INDEX `idx_sections_course` (`course_id`)
- INDEX `idx_sections_chapter` (`course_id`, `chapter_id`)

---

#### 表：`course_knowledge`（知识点表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `id` | BIGINT UNSIGNED | NO | AUTO_INCREMENT | 知识点 ID（主键） |
| `course_id` | BIGINT | NO | | 课程 ID |
| `chapter_id` | INT | NO | | 章 ID |
| `section_id` | INT | NO | | 节 ID |
| `title` | VARCHAR(512) | NO | | 知识点标题 |
| `content` | MEDIUMTEXT | NO | | 知识点内容 |
| `difficulty` | DECIMAL(3,2) | NO | 0.50 | 难度 0.00-1.00 |
| `importance` | DECIMAL(3,2) | NO | 0.50 | 重要性 0.00-1.00 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`id`)
- INDEX `idx_knowledge_course` (`course_id`)
- INDEX `idx_knowledge_lookup` (`course_id`, `chapter_id`, `section_id`)

---

#### 表：`course_knowledge_detail`（知识点扩展表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `knowledge_id` | BIGINT UNSIGNED | NO | | 知识点 ID（主键） |
| `detail_json` | JSON | NO | | 结构化扩展（结论、证据、自测等） |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`knowledge_id`)
- FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE CASCADE

---

#### 表：`course_knowledge_meta`（知识点元数据表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `knowledge_id` | BIGINT UNSIGNED | NO | | 知识点 ID（主键） |
| `book_title` | VARCHAR(512) | NO | '' | 书名 |
| `chapter_title` | VARCHAR(512) | NO | '' | 章标题 |
| `section_title` | VARCHAR(512) | NO | '' | 节标题 |
| `section_version` | VARCHAR(64) | NO | '' | 节级 schema 版本 |
| `meta_json` | JSON | YES | NULL | 其他元数据扩展 |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`knowledge_id`)
- FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE CASCADE

---

### 2.2 学习者相关表

#### 表：`learners`（学习者表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `id` | BIGINT | NO | AUTO_INCREMENT | 学习者 ID（主键） |
| `name` | VARCHAR(255) | NO | | 学习者名称 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`id`)

---

#### 表：`learner_knowledge_states`（学习状态表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `id` | BIGINT | NO | AUTO_INCREMENT | 主键 |
| `learner_id` | BIGINT | NO | | 学习者 ID |
| `knowledge_id` | BIGINT UNSIGNED | NO | | 知识点 ID |
| `mastery` | DECIMAL(3,2) | NO | 0.00 | 掌握度 0.00-1.00 |
| `view_count` | INT | NO | 0 | 查看次数 |
| `correct_count` | INT | NO | 0 | 正确次数 |
| `wrong_count` | INT | NO | 0 | 错误次数 |
| `last_view_at` | TIMESTAMP | YES | NULL | 最后查看时间 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |

**索引**：
- PRIMARY KEY (`id`)
- UNIQUE KEY `uk_learner_knowledge` (`learner_id`, `knowledge_id`)
- INDEX `idx_states_learner` (`learner_id`)
- INDEX `idx_states_knowledge` (`knowledge_id`)
- FOREIGN KEY (`learner_id`) REFERENCES `learners`(`id`) ON DELETE CASCADE
- FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE CASCADE

---

#### 表：`learning_events`（学习事件表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `id` | BIGINT | NO | AUTO_INCREMENT | 主键 |
| `learner_id` | BIGINT | NO | | 学习者 ID |
| `event_type` | VARCHAR(50) | NO | | 事件类型：view/quiz_correct/quiz_wrong |
| `knowledge_id` | BIGINT UNSIGNED | YES | NULL | 知识点 ID |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 事件时间 |

**索引**：
- PRIMARY KEY (`id`)
- INDEX `idx_events_learner` (`learner_id`)
- INDEX `idx_events_knowledge` (`knowledge_id`)
- INDEX `idx_events_time` (`created_at`)
- FOREIGN KEY (`learner_id`) REFERENCES `learners`(`id`) ON DELETE CASCADE
- FOREIGN KEY (`knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE SET NULL

---

### 2.3 知识图谱相关表

#### 表：`knowledge_dependencies`（知识依赖表）

| 字段名 | 类型 | 可空 | 默认 | 说明 |
|--------|------|------|------|------|
| `id` | BIGINT | NO | AUTO_INCREMENT | 主键 |
| `from_knowledge_id` | BIGINT UNSIGNED | NO | | 前置知识点 ID |
| `to_knowledge_id` | BIGINT UNSIGNED | NO | | 后续知识点 ID |
| `dependency_type` | VARCHAR(50) | NO | 'prerequisite' | 依赖类型：prerequisite/related |
| `strength` | DECIMAL(3,2) | NO | 0.50 | 关联强度 0.00-1.00 |
| `created_at` | TIMESTAMP | NO | CURRENT_TIMESTAMP | 创建时间 |

**索引**：
- PRIMARY KEY (`id`)
- UNIQUE KEY `uk_dependency` (`from_knowledge_id`, `to_knowledge_id`)
- INDEX `idx_dep_from` (`from_knowledge_id`)
- INDEX `idx_dep_to` (`to_knowledge_id`)
- FOREIGN KEY (`from_knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE CASCADE
- FOREIGN KEY (`to_knowledge_id`) REFERENCES `course_knowledge`(`id`) ON DELETE CASCADE

---

## 3. ER 图

```
┌─────────────┐
│   courses   │
│  course_id  │
└──────┬──────┘
       │ 1
       │
       │ *
┌──────▼─────────┐      ┌──────────────────────┐
│course_chapters │      │ course_sections      │
│ (course_id,   │◀─────│ (course_id,chapter_id,│
│  chapter_id)  │   *  │  section_id)          │
└──────┬─────────┘      └───────────┬──────────┘
       │ 1                           │ 1
       │                             │
       │ *                           │ *
┌──────▼──────────────┐    ┌─────────▼─────────────┐
│  course_knowledge   │    │knowledge_dependencies │
│  (id, course_id,    │    │(from_id, to_id)       │
│   chapter_id, ...)  │◀───┼───────────────────────┘
└──────┬──────────────┘    │
       │ 1                 │
       │                   │
       │ *                 │
┌──────▼──────────────────┐│
│learner_knowledge_states ││
└──────┬──────────────────┘│
       │ *                 │
       │                   │
       │ 1                 │
┌──────▼──────────┐        │
│   learners      │        │
└─────────────────┘        │
                           │
┌───────────────────────┐  │
│  learning_events      │◀─┘
└───────────────────────┘
```

---

## 4. 初始化脚本

### 4.1 创建数据库

```sql
-- 创建数据库
CREATE DATABASE IF NOT EXISTS `smartedu`
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `smartedu`;
```

### 4.2 完整建表 SQL

参见项目根目录：`db/schema.sql`

---

## 5. 数据迁移（从 v1 到 v2）

### 5.1 变更列表

| 变更 | 说明 |
|------|------|
| 表名 `learner` → `learners` | 统一复数命名 |
| 表名 `learner_knowledge_state` → `learner_knowledge_states` | 统一复数命名 |
| 表名 `learning_event` → `learning_events` | 统一复数命名 |
| 表名 `knowledge_dependency` → `knowledge_dependencies` | 统一复数命名 |
| 新增 `difficulty`、`importance` 字段 | 知识点属性增强 |

---

## 6. 附录

### 6.1 查询示例

#### 查询课程的所有知识点及其掌握度（指定学习者）

```sql
SELECT
    ck.id,
    ck.title,
    ck.difficulty,
    ck.importance,
    COALESCE(lks.mastery, 0) AS mastery,
    COALESCE(lks.view_count, 0) AS view_count
FROM course_knowledge ck
LEFT JOIN learner_knowledge_states lks
    ON ck.id = lks.knowledge_id
    AND lks.learner_id = :learner_id
WHERE ck.course_id = :course_id
ORDER BY ck.chapter_id, ck.section_id, ck.id;
```

#### 查询知识点的前置依赖

```sql
SELECT
    kd.from_knowledge_id,
    ck.title,
    kd.dependency_type,
    kd.strength
FROM knowledge_dependencies kd
JOIN course_knowledge ck ON kd.from_knowledge_id = ck.id
WHERE kd.to_knowledge_id = :knowledge_id;
```
