# SmartEdu 快速开始

你好！下面是使用 SmartEdu 三个模块的最简单方式。

---

## 一键运行（推荐）

如果你想一次性跑完全流程：

```bash
python scripts/run_pipeline.py /path/to/your/book.pdf --course-id 123
```

这个脚本会依次运行：
1. PDF 解析分块（模块一）
2. 知识抽取（模块二）
3. 练习题生成（模块三）

---

## 分步运行

### 第一步：解析 PDF

```bash
python scripts/parse_pdf.py /path/to/book.pdf
```

输出在：`data/out/{book_name}/`

### 第二步：抽取知识

```bash
python scripts/extract_knowledge.py data/out/{book_name}
```

输出在：`data/knowledge/`

### 第三步：生成题目

```bash
python scripts/generate_quizzes.py data/knowledge/
```

输出在：`data/quiz/`

---

## 输出说明

运行结束后，你会看到：

```
data/
├── out/{book_name}/
│   ├── chunks.jsonl       # 分好的文本块
│   └── chapters.json      # 章节结构
├── knowledge/
│   └── knowledge_points.jsonl  # 知识点列表
└── quiz/
    └── quiz_questions.jsonl    # 练习题列表
```

---

## 常见问题

**问：需要 LLM API Key 吗？**
答：不用。如果没有配置，会用启发式规则抽取知识。

**问：可以只跑前两个模块吗？**
答：可以。每个脚本都可以单独运行。

**问：示例数据有吗？**
答：如果没有 PDF，可以先试试用现有输出目录运行模块二、三。
