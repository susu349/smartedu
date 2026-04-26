# 模块一：PDF 解析分块

**版本**: v1.0  
**状态**: 已实现  
**最后更新**: 2026-04-26

---

## 模块概述

模块一负责将 PDF 转换为可检索的分块文档。使用 MinerU 进行 OCR 解析，经过健壮性和稳定性增强，提供端到端处理。

## 模块架构

```
app/modules/pdf_parser/
├── __init__.py          # 导出接口
├── models.py            # 数据模型 (Chunk, ChapterInfo, ParseResult)
├── mineru_wrapper.py    # MinerU 封装，重试/超时/日志
├── chunk_processor.py   # Markdown 分块处理，章节解析
└── pdf_parser.py        # 主类 PDFParser，端到端处理
```

## 核心组件

### 1. 数据模型

| 类 | 说明 |
|---|---|
| `Chunk` | 分块数据结构，含内容、章节、元数据 |
| `ChunkType` | 分块类型枚举 (TEXT, IMAGE, TABLE 等) |
| `ChapterInfo` | 章节结构信息，支持嵌套 |
| `ParseResult` | 完整解析结果 |
| `PDFParseError` | 解析异常 |

### 2. MinerUWrapper

健壮的 MinerU 封装：

- **重试机制**: 最多 3 次，递增等待
- **超时控制**: 默认 30 分钟
- **日志记录**: 输出 stdout/stderr 到日志文件
- **残留清理**: 重试前自动清理

### 3. MarkdownChunkProcessor

Markdown 分块和章节解析：

- **章节识别**: Markdown 标题 + 中文模式 ("第X章")
- **智能分块**: 按章节分组，支持最大大小和重叠
- **类型判断**: 自动识别表格、标题等类型

### 4. PDFParser

端到端解析的主类，整合所有组件。

## 使用方式

### 命令行方式

```bash
# 基本使用
python scripts/parse_pdf.py /path/to/book.pdf

# 带课程 ID
python scripts/parse_pdf.py /path/to/book.pdf --course-id 123

# 跳过 OCR（复用已有）
python scripts/parse_pdf.py /path/to/book.pdf --skip-ocr
```

### Python API

```python
from app.modules.pdf_parser import PDFParser

# 创建解析器
parser = PDFParser(output_base_dir="data/out")

# 解析 PDF
result = parser.parse("path/to/book.pdf", course_id=123)

if result.success:
    print(f"成功! 输出: {result.output_dir}")
    print(f"分块数: {result.total_chunks}")
    for chunk in result.chunks[:5]:
        print(f"  - {chunk.id}: {chunk.content[:50]}")
```

## 输出文件结构

```
data/out/{pdf_stem}/
├── auto/
│   └── {pdf_stem}.md         # MinerU 输出的 Markdown
├── parse_summary.json        # 解析摘要
├── chunks.jsonl              # 分块数据 (JSONL)
└── chapters.json             # 章节结构
```

### chunks.jsonl 格式

每一行一个分块 JSON：

```json
{
  "id": "chunk_0_a1b2c3d4",
  "content": "这是分块内容...",
  "chunk_type": "text",
  "page_num": 1,
  "section_path": ["第一章", "1.1节"],
  "created_at": "2026-04-26T10:00:00"
}
```

## 配置选项

```python
PDFParser(
    output_base_dir="data/out",  # 输出目录
    max_chunk_size=1000,         # 分块最大字符数
    chunk_overlap=100,           # 分块重叠
    mineru_timeout=1800,         # MinerU 超时（秒）
)
```

## 模块边界

| 项 | 说明 |
|---|---|
| **输入** | PDF 文件路径，可选 course_id |
| **输出** | 解析分块结果（内存 + 持久化文件） |
| **后续模块** | 模块二（知识抽取）可从 chunks.jsonl 读取 |
| **依赖** | MinerU（外部命令/模块） |

## 健壮性特性

| 特性 | 说明 |
|---|---|
| 重试机制 | 失败自动重试，最多 3 次 |
| 超时控制 | 防止无限挂起 |
| 异常处理 | 清晰的错误类型和信息 |
| 结果验证 | 检查输出文件存在 |
| 目录清理 | 重试前清理残留 |
| 进度回调 | 可追踪解析进度 |

## 后续模块规划

| 模块 | 说明 |
|---|---|
| 模块二 | 知识抽取 - 从分块提取知识点 |
| 模块三 | 练习题生成与解答 - 基于知识点 |

## 测试

```bash
# 运行测试
pytest tests/test_pdf_parser.py -v
```
