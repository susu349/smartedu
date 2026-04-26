# SmartEdu 技术方案 - 完整版本

| 项 | 内容 |
|---|---|
| 版本 | v2.0 |
| 日期 | 2026-04-26 |
| 依赖 | [架构设计](./01-architecture-design.md) |

---

## 1. 模块架构总览

SmartEdu 采用**模块化串行流水线**架构：

```
PDF 输入 → 模块一：PDF 解析 → 模块二：知识抽取 → 模块三：练习题生成 → 输出
         (parser)         (extractor)          (quiz_gen)
```

每个模块独立可运行，通过文件系统交换数据（接口契约）。

---

## 2. 模块一：PDF 解析分块（pdf_parser）

### 2.1 模块职责

| 输入 | 输出 | 职责 |
|---|---|---|
| PDF 文件路径 | chunks.jsonl（分块） | PDF OCR → Markdown → 章节识别 → 智能分块 |
| 可选: course_id | chapters.json（章节） | 重试/超时/日志 |
| 可选: skip_ocr | parse_summary.json |  |

### 2.2 内部组件结构

```
pdf_parser/
├── models.py
│   ├── Chunk          # 分块数据模型
│   ├── ChapterInfo    # 章节信息
│   ├── ParseResult    # 解析结果
│   └── PDFParseError  # 异常定义
├── mineru_wrapper.py   # MinerU 封装（健壮性层）
│   ├── 重试机制 (max 3)
│   ├── 超时控制 (30分钟)
│   ├── 残留文件清理
│   └── 日志记录
├── chunk_processor.py  # Markdown 处理（领域层）
│   ├── 章节解析
│   ├── 分块算法
│   └── 小分块合并
└── pdf_parser.py      # 主类（协调层）
    └── 端到端流程协调
```

### 2.3 关键类设计

#### PDFParser（主入口）

```python
class PDFParser:
    def __init__(output_base_dir, max_chunk_size, chunk_overlap):
        self.mineru_wrapper = MinerUWrapper(...)
        self.chunk_processor = MarkdownChunkProcessor(...)

    def parse(pdf_path, skip_ocr, progress_callback, course_id):
        # 1. 确定输出目录
        # 2. 调用 MinerU（或跳过）
        # 3. 调用分块处理
        # 4. 保存结果
        # 5. 返回 ParseResult
```

#### MinerUWrapper（健壮性层）

```python
class MinerUWrapper:
    def parse(pdf_path, output_dir, progress_callback, retry_on_failure=True):
        for attempt in range(max_retries):
            try:
                return self._parse_once(...)
            except Exception:
                self._cleanup_output_dir(...)
                if not retry_on_failure or attempt == last:
                    raise
                wait()  # 递增退避
```

### 2.4 分块策略

- **按章节边界**：优先在章节边界分块
- **字符数约束**：默认 1000 字符，可配置
- **重叠**：前后文 100 字符重叠，保证语义连续
- **自动合并**：过小的分块（< 200 字符）会合并到前一个

### 2.5 文件接口契约

**输入**: PDF 文件路径

**输出目录结构**:
```
output/{pdf_stem}/
├── auto/
│   └── {pdf_stem}.md       # MinerU 输出（Markdown）
├── parse_summary.json       # 解析摘要（包含成功/失败信息）
├── chunks.jsonl            # 分块列表（JSONL）
└── chapters.json          # 章节树结构
```

---

## 3. 模块二：知识抽取（knowledge_extractor）

### 3.1 模块职责

| 输入 | 输出 | 职责 |
|---|---|---|
| chunks.jsonl（模块一输出） | knowledge_points.jsonl | 从分块中提取知识点 |
| 可选: use_llm | knowledge graph | 识别类型/难度/重要性 |

### 3.2 内部组件结构

```
knowledge_extractor/
├── models.py
│   ├── KnowledgePoint   # 知识点
│   ├── KnowledgeRelation # 关系
│   ├── KnowledgeGraph   # 图谱
│   └── ExtractResult    # 结果
├── llm_client.py        # LLM 封装（可选）
├── prompts.py          # Prompt 模板
└── knowledge_extractor.py  # 主类
```

### 3.3 双模式策略

模式一：**LLM 模式**（推荐）
- 更准确的知识提取
- 需要 API Key
- 可配置并发数（默认 6）

模式二：**启发式模式**（无需 API）
- 正则匹配关键句子
- 适合快速验证
- 无需外部调用

```python
class KnowledgeExtractor:
    def extract_from_chunks(chunks):
        if self.use_llm and self.llm_client.is_available():
            return self._extract_with_llm(chunks)
        else:
            return self._extract_with_heuristic(chunks)
```

### 3.4 关系推断策略

- **同章节关联**：同一章节的知识点互相关联
- **顺序依赖**：假设先出现的是前置知识（置信度 0.3）
- 可扩展：后续可加入 LLM 深度推断

### 3.5 文件接口契约

**输入**: chunks.jsonl

**输出目录结构**:
```
output/
├── knowledge_points.jsonl  # 知识点列表（JSONL）
└── extract_summary.json   # 摘要
```

---

## 4. 模块三：练习题生成（quiz_generator）

### 4.1 模块职责

| 输入 | 输出 | 职责 |
|---|---|---|
| knowledge_points.jsonl | quiz_questions.jsonl | 为每个知识点生成题目 |
|  | quiz_sets.json | 多种题型支持 |

### 4.2 题型覆盖

| 题型 | 说明 |
|---|---|
| 判断题 (TRUE_FALSE) | 每个知识点 1 题 |
| 单选题 (SINGLE_CHOICE) | 每个知识点 1 题 |
| 简答题 (SHORT_ANSWER) | 每个知识点 1 题 |

### 4.3 组件结构

```
quiz_generator/
├── models.py
│   ├── QuizQuestion   # 单个题目
│   ├── QuizSet        # 题目集
│   └── QuizResult     # 生成结果
└── quiz_generator.py  # 主类
    ├── 生成判断题
    ├── 生成单选题
    ├── 生成简答题
    └── 分组为题目集
```

### 4.4 文件接口契约

**输入**: knowledge_points.jsonl

**输出目录结构**:
```
output/
├── quiz_questions.jsonl  # 所有题目
├── quiz_sets.json        # 题目集（按章节分组）
└── quiz_summary.json     # 摘要
```

---

## 5. 完整数据流转

```
PDF
  ↓
[模块一]
  ├─→ MinerU OCR
  ├─→ Markdown 解析
  ├─→ 章节识别
  ├─→ 分块
  └─→ chunks.jsonl
        ↓
[模块二]
  ├─→ 分块读取
  ├─→ LLM/启发式抽取
  ├─→ 知识点类型标记
  ├─→ 关系推断
  └─→ knowledge_points.jsonl
        ↓
[模块三]
  ├─→ 知识点读取
  ├─→ 题目生成
  ├─→ 答案/解析生成
  └─→ quiz_questions.jsonl
```

---

## 6. 错误处理策略

### 6.1 异常层级

```
SmartEduError (基类)
  ├─ PDFParseError (模块一)
  ├─ ExtractError (模块二)
  └─ QuizGenerateError (模块三)
```

### 6.2 降级策略

- MinerU 失败 → 提示用户重试
- LLM 不可用 → 自动降级到启发式
- 单个知识点处理失败 → 跳过，继续处理其他

### 6.3 日志策略

| 级别 | 内容 |
|---|---|
| ERROR | 失败、异常堆栈 |
| INFO | 进度里程碑、统计信息 |
| DEBUG | 详细步骤、中间结果 |

---

## 7. 性能考虑

### 7.1 并发策略

- **模块二**: LLM 抽取可并发（默认 6，可配置）
- **模块一/三**: 单线程（主要为 I/O 或简单处理）

### 7.2 进度回调

每个模块都支持进度回调，方便 UI 集成：
```python
def progress_callback(stage, current, total):
    print(f"{stage}: {current}/{total}")
```

---

## 8. 配置项总览

| 配置 | 说明 | 默认值 |
|---|---|---|
| 模块一: max_chunk_size | 分块最大字符数 | 1000 |
| 模块一: chunk_overlap | 分块重叠 | 100 |
| 模块一: mineru_timeout | MinerU 超时（秒） | 1800 |
| 模块二: concurrency | LLM 并发数 | 6 |
| 模块二: use_llm | 是否使用 LLM | True |
| 模块三: questions_per_point | 每个知识点的题目数 | 3 |

---

## 9. 扩展性设计

### 9.1 可替换组件

- 替换 `MinerUWrapper`：使用其他 OCR
- 替换 `LLMClient`：支持更多模型
- 替换分块策略：插件式

### 9.2 Pipeline 模式

三个模块可以链式调用：
```python
parser = PDFParser()
parse_result = parser.parse(pdf_path)

extractor = KnowledgeExtractor()
extract_result = extractor.extract_from_dir(parse_result.output_dir)

generator = QuizGenerator()
quiz_result = generator.generate_from_dir(extract_result.output_dir)
```

---

## 10. 安全性注意事项

- PDF 文件路径校验（防止路径遍历）
- LLM API Key 不写日志
- 输出目录权限控制

---

## 11. 测试策略

| 测试类型 | 说明 |
|---|---|
| 单元测试 | 独立组件测试（不需要 PDF） |
| 集成测试 | 完整流程（需要示例 PDF） |
| 降级测试 | LLM 不可用时的表现 |
