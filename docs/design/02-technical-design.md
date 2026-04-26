# SmartEdu 技术方案设计文档

| 项 | 内容 |
|----|------|
| 文档版本 | v2.0 |
| 编写日期 | 2026-04-26 |
| 依赖文档 | [架构设计](./01-architecture-design.md) |

---

## 1. 模块设计

### 1.1 模块划分图

```
smartedu/
├── app/
│   ├── api/                    # API 路由层
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI 应用入口
│   │   ├── deps.py            # 依赖注入
│   │   └── v1/
│   │       ├── courses.py     # 课程相关 API
│   │       ├── knowledge.py   # 知识点相关 API
│   │       └── learning.py    # 学习推荐 API
│   ├── services/              # 服务层
│   │   ├── __init__.py
│   │   ├── course_service.py
│   │   ├── knowledge_service.py
│   │   └── learning_service.py
│   ├── repositories/          # 数据访问层
│   │   ├── __init__.py
│   │   ├── base.py            # 基础 Repository
│   │   ├── course_repo.py
│   │   ├── knowledge_repo.py
│   │   └── learner_repo.py
│   ├── algorithms/            # 算法模块
│   │   ├── __init__.py
│   │   ├── mastery.py         # 掌握度计算
│   │   ├── recommendation.py  # 推荐算法
│   │   └── path_planner.py    # 路径规划
│   ├── models/                # 数据模型
│   │   ├── __init__.py
│   │   ├── schemas.py         # Pydantic 模型
│   │   └── database.py        # SQLAlchemy 模型（如需要）
│   └── core/                  # 核心基础设施
│       ├── __init__.py
│       ├── config.py          # 配置管理
│       ├── database.py        # 数据库连接
│       └── exceptions.py      # 异常定义
├── scripts/                   # 脚本工具
│   ├── init_db.py            # 数据库初始化
│   └── migrate.py            # 数据迁移
├── tests/                     # 测试
│   ├── unit/                 # 单元测试
│   └── integration/          # 集成测试
├── webui/                     # 前端（保持原状）
├── docs/                      # 文档
├── main.py                    # 启动入口
└── pyproject.toml             # 项目配置
```

### 1.2 模块职责说明

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `api.v1` | HTTP 接口、请求校验、响应包装 | REST API |
| `services` | 业务逻辑编排、事务管理 | Service 类 |
| `repositories` | 数据库 CRUD、无业务逻辑 | Repository 类 |
| `algorithms` | 推荐算法、掌握度计算 | 纯函数/类 |
| `models.schemas` | API 请求/响应模型 | Pydantic 模型 |
| `core` | 配置、数据库连接、工具 | 工具函数/上下文 |

---

## 2. API 接口设计

### 2.1 接口总览

| 模块 | 路径前缀 | 说明 |
|------|----------|------|
| 课程管理 | `/api/v1/courses` | 课程 CRUD、PDF 上传 |
| 知识图谱 | `/api/v1/knowledge` | 知识点、依赖查询 |
| 学习者 | `/api/v1/learners` | 学习者管理、进度查询 |
| 学习推荐 | `/api/v1/learning` | 推荐、路径、自测 |

### 2.2 课程管理接口

#### 创建课程
```http
POST /api/v1/courses
Content-Type: application/json

{
  "teacherId": 1,
  "courseName": "高等数学",
  "description": "大学理工科基础课程",
  "objectives": "掌握微积分基础",
  "requirements": "高中数学基础",
  "coverUrl": ""
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "courseName": "高等数学",
    "createdAt": "2026-04-26T10:00:00Z"
  }
}
```

#### 上传 PDF 并解析
```http
POST /api/v1/courses/{courseId}/upload-pdf
Content-Type: application/json

{
  "filePath": "/data/pdf/calc101.pdf",
  "pdfUrl": "https://example.com/calc101.pdf"
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "status": "processing",
    "estimatedTime": 120
  }
}
```

#### 获取课程列表
```http
GET /api/v1/courses?teacherId=1

Response:
{
  "code": 0,
  "message": "success",
  "data": [
    {
      "courseId": 100,
      "courseName": "高等数学",
      "chapterCount": 12,
      "knowledgeCount": 156
    }
  ]
}
```

### 2.3 知识图谱接口

#### 获取课程知识图谱
```http
GET /api/v1/knowledge/graph/{courseId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "nodes": [
      {
        "id": 1001,
        "label": "极限的定义",
        "group": "chapter1",
        "mastery": 0.8
      }
    ],
    "edges": [
      {
        "from": 1001,
        "to": 1002,
        "relation": "prerequisite"
      }
    ]
  }
}
```

#### 获取知识点详情
```http
GET /api/v1/knowledge/{knowledgeId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "knowledgeId": 1001,
    "title": "极限的定义",
    "content": "...",
    "chapterId": 1,
    "sectionId": 1,
    "difficulty": 0.6,
    "importance": 0.9,
    "prerequisites": [999, 1000],
    "quizzes": [...]
  }
}
```

### 2.4 学习者接口

#### 创建学习者
```http
POST /api/v1/learners
Content-Type: application/json

{
  "name": "张三"
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "name": "张三",
    "createdAt": "2026-04-26T10:00:00Z"
  }
}
```

#### 获取学习者进度
```http
GET /api/v1/learners/{learnerId}/progress?courseId=100

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "courseId": 100,
    "totalKnowledge": 156,
    "completedCount": 45,
    "inProgressCount": 23,
    "avgMastery": 0.52,
    "states": [
      {
        "knowledgeId": 1001,
        "mastery": 0.85,
        "viewCount": 5,
        "correctCount": 8,
        "wrongCount": 2,
        "lastViewAt": "2026-04-25T20:30:00Z"
      }
    ]
  }
}
```

### 2.5 学习推荐接口

#### 获取下一步推荐
```http
POST /api/v1/learning/recommend-next
Content-Type: application/json

{
  "learnerId": 10001,
  "courseId": 100,
  "topK": 3
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "recommendations": [
      {
        "knowledgeId": 1100,
        "title": "导数的几何意义",
        "reason": "前置知识点掌握度较高，准备度充分",
        "priority": 0.92,
        "prerequisites": [1098, 1099]
      }
    ]
  }
}
```

#### 获取完整学习路径
```http
GET /api/v1/learning/path/{learnerId}/{courseId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "courseId": 100,
    "path": [
      {
        "knowledgeId": 1001,
        "title": "极限的定义",
        "order": 1,
        "estimatedTime": 15,
        "isReady": true,
        "mastery": 0.85
      }
    ],
    "totalEstimatedTime": 1800
  }
}
```

#### 记录学习事件
```http
POST /api/v1/learning/event
Content-Type: application/json

{
  "learnerId": 10001,
  "eventType": "view",  // view | quiz_correct | quiz_wrong
  "knowledgeId": 1100
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "knowledgeId": 1100,
    "updatedMastery": 0.68
  }
}
```

#### 获取自测题
```http
POST /api/v1/learning/quiz
Content-Type: application/json

{
  "learnerId": 10001,
  "knowledgeId": 1100,
  "count": 5
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "knowledgeId": 1100,
    "questions": [
      {
        "id": "q_1100_1",
        "type": "single_choice",
        "question": "导数的几何意义是什么？",
        "options": [
          "切线的斜率",
          "曲线的长度",
          "面积的大小",
          "体积的多少"
        ],
        "answer": "A",
        "explanation": "导数 f'(x0) 表示曲线 y=f(x) 在点 (x0,f(x0)) 处切线的斜率"
      }
    ]
  }
}
```

---

## 3. 核心算法设计

### 3.1 掌握度计算算法

**公式**：

```
mastery = view_score + practice_score + activity_score

其中：
- view_score = min(1.0, view_count / 5.0) * 0.2
- practice_score = accuracy * min(1.0, total_attempts / 3.0) * 0.6
- activity_score = 0.2 (if recent_activity and view_count > 2 else 0)

accuracy = correct_count / (correct_count + wrong_count)
```

**状态阈值**：
- mastery >= 0.7: 已掌握 ✅
- 0.3 <= mastery < 0.7: 学习中 🔄
- mastery < 0.3: 未开始 ⏳

### 3.2 学习路径规划算法

**算法**：贪心算法（Greedy Algorithm）

**输入**：
- 知识点图谱（含依赖关系）
- 学习者当前学习状态

**输出**：
- 有序学习路径列表

**伪代码**：

```python
def plan_learning_path(knowledge_graph, learner_states):
    unlearned = [n for n in knowledge_graph
                 if mastery(n) < 0.7]
    path = []
    ordered = set()

    while unlearned:
        best_node = None
        best_score = -1

        for node in unlearned:
            if node.id in ordered:
                continue

            # 检查前置是否满足
            if not prerequisites_ready(node, ordered, learner_states):
                continue

            # 计算准备度（取前置最低掌握度）
            readiness = calculate_readiness(node, learner_states)

            # 综合评分 = 准备度 * 重要性 * 难度因子
            score = readiness * node.importance * (1.0 - node.difficulty * 0.5 + 0.2)

            if score > best_score:
                best_score = score
                best_node = node

        if best_node is None:
            break  # 无可用节点

        ordered.add(best_node.id)
        unlearned.remove(best_node)
        path.append(best_node)

    return path
```

**复杂度**：O(N²)，N 为知识点数量（MVP 可接受）

---

## 4. 数据流程设计

### 4.1 PDF 解析流程

```
┌─────────┐
│ PDF文件 │
└────┬────┘
     │
     ▼
┌─────────────────┐
│  PDF 文本提取   │ (PyMuPDF / pdfplumber)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  章节结构识别   │ (规则匹配 / LLM)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  知识点提取     │ (LLM 调用)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  依赖关系构建   │ (规则 / LLM)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  入库持久化     │ (MySQL)
└─────────────────┘
```

### 4.2 学习推荐流程

```
┌─────────────────┐
│  学习者请求     │
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  获取学习状态   │ (DB 查询)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  加载知识图谱   │ (DB + 缓存)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  路径规划算法   │ (贪心算法)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  生成推荐结果   │ (排序 + 过滤)
└────┬────────────┘
     │
     ▼
┌─────────────────┐
│  返回响应       │
└─────────────────┘
```

---

## 5. 错误处理设计

### 5.1 错误码规范

| 码段 | 含义 | 示例 |
|------|------|------|
| 0 | 成功 | 0 |
| 1xxx | 客户端错误 | 1001=参数错误, 1002=资源不存在 |
| 2xxx | 服务端错误 | 2001=数据库错误, 2002=算法错误 |
| 3xxx | 第三方错误 | 3001=LLM 调用失败 |

### 5.2 统一错误响应

```json
{
  "code": 1001,
  "message": "courseId is required",
  "requestId": "req_abc123xyz",
  "details": {}
}
```

---

## 6. 附录

### 6.1 相关文档
- [数据库设计](./03-database-design.md)
- [API 完整文档](../developer/api.md)
