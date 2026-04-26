# SmartEdu 模块设计总览

**版本**: v1.0  
**日期**: 2026-04-26

---

## 模块概述

SmartEdu 被分为三个串行处理的模块：

```
PDF 输入 → 模块一：PDF 解析分块 → 模块二：知识抽取 → 模块三：练习题生成 → 最终输出
```

---

## 模块一：PDF 解析分块

| 项 | 说明 |
|---|---|
| **目录** | `app/modules/pdf_parser` |
| **输入** | PDF 文件路径 |
| **输出** | Markdown、分块（chunks.jsonl）、章节结构、解析摘要 |
| **脚本** | `scripts/parse_pdf.py` |

### 核心组件

- `MinerUWrapper` - MinerU 封装，包含重试、超时、日志、清理
- `MarkdownChunkProcessor` - Markdown 解析、分块、章节识别
- `PDFParser` - 端到端协调

### 使用示例

```bash
# 单独运行模块一
python scripts/parse_pdf.py /path/to/book.pdf --course-id 123
```

```python
from app.modules.pdf_parser import PDFParser
parser = PDFParser()
result = parser.parse("/path/to/book.pdf", course_id=123)
print(f"分块数: {result.total_chunks}")
```

### 输出文件

```
data/out/{pdf_stem}/
├── auto/
│   └── {pdf_stem}.md       # 解析后的 Markdown
├── parse_summary.json      # 解析摘要
├── chunks.jsonl           # 分块（每个知识点一个 JSON）
└── chapters.json          # 章节结构
```

---

## 模块二：知识抽取

| 项 | 说明 |
|---|---|
| **目录** | `app/modules/knowledge_extractor` |
| **输入** | 模块一的输出目录（含 chunks.jsonl） |
| **输出** | 知识点列表（knowledge_points.jsonl）、知识图谱 |
| **脚本** | `scripts/extract_knowledge.py` |

### 核心组件

- `KnowledgePoint` - 知识点模型
- `KnowledgeExtractor` - 抽取主类
- `LLMClient` - LLM 封装（可选）
- `HeuristicExtractor` - 启发式抽取（LLM 不可用时）

### 使用示例

```bash
# 从模块一的输出目录抽取
python scripts/extract_knowledge.py data/out/book_name

# 不使用 LLM，只使用启发式
python scripts/extract_knowledge.py data/out/book_name --no-llm
```

```python
from app.modules.knowledge_extractor import KnowledgeExtractor
extractor = KnowledgeExtractor()
result = extractor.extract_from_dir("data/out/book_name")
print(f"知识点: {len(result.knowledge_graph.points)}")
```

### 输出文件

```
data/knowledge/
├── knowledge_points.jsonl    # 知识点列表
└── extract_summary.json     # 抽取摘要
```

---

## 模块三：练习题生成

| 项 | 说明 |
|---|---|
| **目录** | `app/modules/quiz_generator` |
| **输入** | 模块二的输出目录（含 knowledge_points.jsonl） |
| **输出** | 题目列表（quiz_questions.jsonl）、题目集 |
| **脚本** | `scripts/generate_quizzes.py` |

### 核心组件

- `QuizQuestion` - 题目模型
- `QuizGenerator` - 生成器
- 支持题型：单选、多选、判断、简答

### 使用示例

```bash
python scripts/generate_quizzes.py data/knowledge/mybook
```

```python
from app.modules.quiz_generator import QuizGenerator
generator = QuizGenerator()
result = generator.generate_from_dir("data/knowledge/mybook")
print(f"题目数: {len(result.all_questions)}")
```

### 输出文件

```
data/quiz/
├── quiz_questions.jsonl    # 题目列表
├── quiz_sets.json         # 题目集
└── quiz_summary.json      # 摘要
```

---

## 完整流水线运行

三个模块可以串行运行，使用提供的集成脚本：

```bash
# 一键运行所有模块
python scripts/run_pipeline.py /path/to/book.pdf

# 指定课程 ID 和其他选项
python scripts/run_pipeline.py /path/to/book.pdf \
    --course-id 123 \
    --no-llm \
    --questions-per-point 3
```

### 流程说明

1. 模块一：PDF → MinerU → Markdown → 分块 → chunks.jsonl
2. 模块二：chunks.jsonl → 知识抽取 → knowledge_points.jsonl
3. 模块三：knowledge_points.jsonl → 题目生成 → quiz_questions.jsonl

### 流水线输出目录结构

```
data/
├── out/{book_name}/          # 模块一输出
│   ├── chunks.jsonl
│   └── ...
├── knowledge/                # 模块二输出
│   ├── knowledge_points.jsonl
│   └── ...
└── quiz/                     # 模块三输出
    ├── quiz_questions.jsonl
    └── ...
```

---

## 模块间接口契约

### 模块一 → 模块二

模块二读取模块一输出的 `chunks.jsonl`：

```json
{
  "id": "chunk_...",
  "content": "文本内容",
  "section_path": ["第一章", "1.1 节"],
  "page_num": 1
}
```

### 模块二 → 模块三

模块三读取模块二输出的 `knowledge_points.jsonl`：

```json
{
  "id": "kp_...",
  "title": "知识点标题",
  "content": "详细内容",
  "knowledge_type": "concept",
  "difficulty": 0.7,
  "importance": 0.9
}
```

---

## 扩展性

每个模块都是独立的，可单独使用：

- 如果已有分好的文本，可以只使用模块二、三
- 如果已有知识点列表，可以只使用模块三

模块内部组件也可替换：
- 替换 `MinerUWrapper` 使用其他 OCR
- 替换 `LLMClient` 使用其他模型
