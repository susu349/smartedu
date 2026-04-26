# SmartEdu API 文档

**版本**: v2.0  
**基础路径**: `/api/v1`

> 注意：也可以通过 `/docs` 访问交互式 Swagger 文档。

---

## 目录

1. [通用约定](#1-通用约定)
2. [课程管理接口](#2-课程管理接口)
3. [知识点接口](#3-知识点接口)
4. [学习者接口](#4-学习者接口)
5. [学习推荐接口](#5-学习推荐接口)

---

## 1. 通用约定

### 1.1 统一响应格式

所有接口（除特殊说明外）都返回以下格式：

```json
{
  "code": 0,
  "message": "success",
  "data": {},
  "requestId": "req_abc123xyz"
}
```

### 1.2 状态码

| HTTP 状态码 | 说明 |
|------------|------|
| 200 | 请求成功 |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 500 | 服务器内部错误 |

### 1.3 业务错误码

| code | 说明 |
|------|------|
| 0 | 成功 |
| 1001 | 参数错误 |
| 1002 | 资源不存在 |
| 1003 | 资源已存在 |
| 2001 | 数据库错误 |
| 2002 | 算法计算错误 |

---

## 2. 课程管理接口

### 2.1 创建课程

```http
POST /api/v1/courses
Content-Type: application/json

{
  "teacherId": 1,
  "courseName": "高等数学（上）",
  "description": "大学理工科必修基础课程",
  "objectives": "掌握微积分基础概念和计算方法",
  "requirements": "高中数学基础",
  "coverUrl": ""
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "courseName": "高等数学（上）",
    "teacherId": 1,
    "createdAt": "2026-04-26T10:00:00Z"
  }
}
```

### 2.2 获取课程列表

```http
GET /api/v1/courses?teacherId=1&page=1&pageSize=20

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "total": 10,
    "page": 1,
    "pageSize": 20,
    "items": [
      {
        "courseId": 100,
        "courseName": "高等数学（上）",
        "chapterCount": 12,
        "knowledgeCount": 156,
        "createdAt": "2026-04-26T10:00:00Z"
      }
    ]
  }
}
```

### 2.3 获取课程详情

```http
GET /api/v1/courses/{courseId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "courseName": "高等数学（上）",
    "description": "大学理工科必修基础课程",
    "objectives": "...",
    "requirements": "...",
    "coverUrl": "",
    "chapters": [
      {
        "chapterId": 1,
        "title": "第一章 函数与极限",
        "sections": [
          {
            "sectionId": 1,
            "title": "1.1 函数的概念"
          }
        ]
      }
    ],
    "createdAt": "2026-04-26T10:00:00Z"
  }
}
```

### 2.4 上传 PDF 并解析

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
    "jobId": "job_abc123",
    "estimatedTime": 120
  }
}
```

### 2.5 查询解析状态

```http
GET /api/v1/courses/{courseId}/parse-status/{jobId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "jobId": "job_abc123",
    "status": "completed",  // pending | processing | completed | failed
    "progress": 100,
    "chapterCount": 12,
    "knowledgeCount": 156,
    "message": ""
  }
}
```

---

## 3. 知识点接口

### 3.1 获取课程知识图谱

```http
GET /api/v1/knowledge/graph/{courseId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "courseId": 100,
    "nodes": [
      {
        "id": 1001,
        "label": "极限的定义",
        "group": "chapter1",
        "difficulty": 0.6,
        "importance": 0.9,
        "mastery": 0.0
      }
    ],
    "edges": [
      {
        "from": 1001,
        "to": 1002,
        "relation": "prerequisite",
        "strength": 0.8
      }
    ]
  }
}
```

### 3.2 获取知识点详情

```http
GET /api/v1/knowledge/{knowledgeId}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "knowledgeId": 1001,
    "courseId": 100,
    "chapterId": 1,
    "sectionId": 1,
    "title": "极限的定义",
    "content": "设函数 f(x) 在点 x0 的某去心邻域内有定义...",
    "difficulty": 0.6,
    "importance": 0.9,
    "prerequisites": [999, 1000],
    "postrequisites": [1002, 1003],
    "quizzes": [
      {
        "id": "q_1001_1",
        "type": "single_choice",
        "question": "极限的 ε-δ 定义中，ε 表示什么？",
        "options": ["任意小的正数", "任意大的正数", "固定值", "函数值"],
        "answer": "A",
        "explanation": "ε 表示任意给定的正数，用来刻画 f(x) 与 A 的接近程度"
      }
    ],
    "createdAt": "2026-04-26T10:00:00Z"
  }
}
```

### 3.3 获取知识点依赖关系

```http
GET /api/v1/knowledge/{knowledgeId}/dependencies

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "knowledgeId": 1001,
    "prerequisites": [
      {
        "knowledgeId": 999,
        "title": "实数系",
        "dependencyType": "prerequisite",
        "strength": 0.9
      }
    ],
    "postrequisites": [
      {
        "knowledgeId": 1002,
        "title": "极限的计算",
        "dependencyType": "prerequisite",
        "strength": 0.95
      }
    ]
  }
}
```

---

## 4. 学习者接口

### 4.1 创建学习者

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

### 4.2 获取学习者信息

```http
GET /api/v1/learners/{learnerId}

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

### 4.3 获取学习者进度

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
    "notStartedCount": 88,
    "avgMastery": 0.52,
    "states": [
      {
        "knowledgeId": 1001,
        "title": "极限的定义",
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

### 4.4 重置学习进度

```http
POST /api/v1/learners/{learnerId}/reset-progress?courseId=100

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "courseId": 100,
    "resetCount": 156
  }
}
```

---

## 5. 学习推荐接口

### 5.1 获取下一步推荐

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
    "courseId": 100,
    "recommendations": [
      {
        "knowledgeId": 1100,
        "title": "导数的几何意义",
        "reason": "前置知识点掌握度较高，准备度充分",
        "priority": 0.92,
        "readiness": 0.88,
        "prerequisites": [1098, 1099]
      },
      {
        "knowledgeId": 1101,
        "title": "导数的四则运算",
        "reason": "可以开始学习，建议先复习前置知识",
        "priority": 0.75,
        "readiness": 0.65,
        "prerequisites": [1100]
      }
    ]
  }
}
```

### 5.2 获取完整学习路径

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
      },
      {
        "knowledgeId": 1002,
        "title": "极限的计算",
        "order": 2,
        "estimatedTime": 20,
        "isReady": true,
        "mastery": 0.45
      }
    ],
    "totalEstimatedTime": 1800,
    "remainingEstimatedTime": 1260
  }
}
```

### 5.3 记录学习事件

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
    "learnerId": 10001,
    "knowledgeId": 1100,
    "eventType": "view",
    "previousMastery": 0.65,
    "updatedMastery": 0.68
  }
}
```

### 5.4 批量记录学习事件

```http
POST /api/v1/learning/events/batch
Content-Type: application/json

{
  "learnerId": 10001,
  "events": [
    {
      "eventType": "quiz_correct",
      "knowledgeId": 1100
    },
    {
      "eventType": "quiz_wrong",
      "knowledgeId": 1101
    }
  ]
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "updatedCount": 2,
    "states": [
      {
        "knowledgeId": 1100,
        "updatedMastery": 0.72
      }
    ]
  }
}
```

### 5.5 获取自测题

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
    "title": "导数的几何意义",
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
      },
      {
        "id": "q_1100_2",
        "type": "true_false",
        "question": "导数为 0 的点一定是极值点。",
        "answer": "false",
        "explanation": "导数为 0 只是必要条件，不是充分条件。例如 y=x³ 在 x=0 处导数为 0，但不是极值点。"
      }
    ]
  }
}
```

### 5.6 提交自测答案

```http
POST /api/v1/learning/quiz/submit
Content-Type: application/json

{
  "learnerId": 10001,
  "knowledgeId": 1100,
  "answers": [
    {
      "questionId": "q_1100_1",
      "answer": "A"
    },
    {
      "questionId": "q_1100_2",
      "answer": "false"
    }
  ]
}

Response:
{
  "code": 0,
  "message": "success",
  "data": {
    "learnerId": 10001,
    "knowledgeId": 1100,
    "totalCount": 2,
    "correctCount": 2,
    "wrongCount": 0,
    "score": 100,
    "results": [
      {
        "questionId": "q_1100_1",
        "yourAnswer": "A",
        "correctAnswer": "A",
        "isCorrect": true,
        "explanation": "..."
      }
    ],
    "updatedMastery": 0.82
  }
}
```

---

## 附录

### A. 数据模型

#### Course

```typescript
interface Course {
  courseId: number;
  teacherId?: number;
  courseName: string;
  description?: string;
  objectives?: string;
  requirements?: string;
  coverUrl?: string;
  createdAt: string;
}
```

#### Knowledge

```typescript
interface Knowledge {
  knowledgeId: number;
  courseId: number;
  chapterId: number;
  sectionId: number;
  title: string;
  content: string;
  difficulty: number;  // 0-1
  importance: number;  // 0-1
  prerequisites: number[];
  createdAt: string;
}
```

#### LearningState

```typescript
interface LearningState {
  knowledgeId: number;
  title?: string;
  mastery: number;  // 0-1
  viewCount: number;
  correctCount: number;
  wrongCount: number;
  lastViewAt?: string;
}
```

### B. 事件类型

| eventType | 说明 |
|-----------|------|
| `view` | 查看知识点 |
| `quiz_correct` | 做对题目 |
| `quiz_wrong` | 做错题目 |
