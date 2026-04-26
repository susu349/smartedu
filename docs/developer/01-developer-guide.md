# SmartEdu 开发者指南

欢迎加入 SmartEdu 开发！本文档将帮助你快速上手开发。

---

## 目录

1. [开发环境搭建](#1-开发环境搭建)
2. [项目结构详解](#2-项目结构详解)
3. [开发工作流](#3-开发工作流)
4. [代码规范](#4-代码规范)
5. [测试指南](#5-测试指南)

---

## 1. 开发环境搭建

### 1.1 系统要求

- **操作系统**: macOS / Linux / Windows (WSL2)
- **Python**: 3.11+
- **Node.js**: 18+ (可选，仅前端开发需要)
- **Docker**: 20.10+ (推荐)

### 1.2 快速开始

#### 步骤 1：克隆代码

```bash
git clone <repository-url>
cd smartedu
```

#### 步骤 2：启动开发环境

```bash
# 1. 启动数据库
docker-compose up -d

# 2. 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖（开发模式）
pip install -e ".[dev]"

# 4. 初始化数据库
python scripts/init_db.py

# 5. 启动开发服务器
python main.py --reload
```

#### 步骤 3：验证

打开浏览器访问：
- 应用首页: http://localhost:8000
- API 文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

### 1.3 开发工具配置

#### 配置 VS Code

推荐安装以下扩展：

- Python (ms-python.python)
- Pylance (ms-python.vscode-pylance)
- Ruff (charliermarsh.ruff)

`.vscode/settings.json` 配置示例：

```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/venv/bin/python",
  "python.linting.enabled": true,
  "python.linting.ruffEnabled": true,
  "python.formatting.provider": "ruff",
  "[python]": {
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
      "source.organizeImports": true
    }
  }
}
```

---

## 2. 项目结构详解

### 2.1 完整目录树

```
smartedu/
├── app/                          # 应用代码
│   ├── api/                      # API 层
│   │   ├── main.py               # FastAPI 应用入口
│   │   ├── deps.py               # 依赖注入
│   │   └── v1/                   # API v1 路由
│   │       ├── courses.py
│   │       ├── knowledge.py
│   │       └── learning.py
│   ├── services/                 # 服务层
│   │   ├── course_service.py
│   │   ├── knowledge_service.py
│   │   └── learning_service.py
│   ├── repositories/             # 数据访问层
│   │   ├── base.py
│   │   ├── course_repo.py
│   │   ├── knowledge_repo.py
│   │   └── learner_repo.py
│   ├── algorithms/               # 算法模块
│   │   ├── mastery.py
│   │   ├── recommendation.py
│   │   └── path_planner.py
│   ├── models/                   # 数据模型
│   │   ├── schemas.py            # Pydantic 模型
│   │   └── database.py           # SQLAlchemy 模型
│   └── core/                     # 核心基础设施
│       ├── config.py
│       ├── database.py
│       └── exceptions.py
├── agent/                        # LLM Agent（保持原状）
├── tool/                         # 工具模块（保持原状）
├── scripts/                      # 脚本工具
│   ├── init_db.py
│   └── migrate.py
├── tests/                        # 测试
│   ├── conftest.py
│   ├── unit/
│   └── integration/
├── webui/                        # 前端（保持原状）
├── db/                           # 数据库相关
│   └── schema.sql
├── docs/                         # 文档
│   ├── design/
│   ├── user/
│   ├── developer/
│   └── operations/
├── data/                         # 数据目录
├── logs/                         # 日志目录
├── main.py                       # 启动入口
├── pyproject.toml                # 项目配置
├── requirements.txt              # 依赖列表
├── docker-compose.yml            # Docker 编排
├── Dockerfile                    # Docker 镜像
├── .env.example                  # 环境变量示例
├── .gitignore
└── README.md                     # 项目首页
```

### 2.2 各模块职责

| 目录 | 职责 |
|------|------|
| `app/api` | HTTP 接口定义、请求校验、响应包装 |
| `app/services` | 业务逻辑编排、事务边界 |
| `app/repositories` | 数据库 CRUD、无业务逻辑 |
| `app/algorithms` | 推荐算法、掌握度计算等纯逻辑 |
| `app/models` | Pydantic 模型、数据库 ORM 模型 |
| `app/core` | 配置、数据库连接、异常定义等 |
| `scripts` | 数据库初始化、迁移等运维脚本 |
| `tests` | 单元测试、集成测试 |
| `webui` | 前端静态文件 |

---

## 3. 开发工作流

### 3.1 分支策略

我们使用简化的 Git Flow：

```
main (稳定)
  └── develop (开发)
        ├── feature/add-xxx
        ├── fix/xxx-bug
        └── refactor/xxx
```

- **main**: 生产环境代码，始终可部署
- **develop**: 集成分支，新功能从这里切出
- **feature/***: 功能开发分支
- **fix/***: Bug 修复分支

### 3.2 提交信息规范

使用 Conventional Commits 格式：

```
<type>(<scope>): <subject>

<body>

<footer>
```

Type 类型：

- `feat`: 新功能
- `fix`: Bug 修复
- `docs`: 文档更新
- `style`: 代码格式调整
- `refactor`: 重构
- `test`: 测试相关
- `chore`: 构建/工具相关

示例：

```bash
git commit -m "feat(learning): add mastery update endpoint"
git commit -m "fix(api): correct course list pagination"
git commit -m "docs: add developer guide"
```

### 3.3 开发一个新功能

#### 步骤 1：创建功能分支

```bash
git checkout develop
git pull origin develop
git checkout -b feature/my-new-feature
```

#### 步骤 2：编写代码

按照分层架构实现：

1. **Model**: 先定义数据模型（`app/models/schemas.py`）
2. **Repository**: 实现数据访问（`app/repositories/`）
3. **Service**: 实现业务逻辑（`app/services/`）
4. **API**: 暴露 HTTP 接口（`app/api/v1/`）

#### 步骤 3：编写测试

```bash
# 运行测试
pytest tests/unit/
pytest tests/integration/
```

#### 步骤 4：提交代码

```bash
# 格式化代码
ruff format .
ruff check . --fix

# 提交
git add .
git commit -m "feat: my new feature"
git push origin feature/my-new-feature
```

---

## 4. 代码规范

### 4.1 Python 代码规范

我们使用以下工具保证代码质量：

| 工具 | 用途 | 配置文件 |
|------|------|----------|
| Ruff | Linting + 格式化 | `pyproject.toml` |
| mypy | 类型检查 | `pyproject.toml` |

#### 运行代码检查

```bash
# 格式化
ruff format .

# Lint 检查
ruff check .

# Lint 并自动修复
ruff check . --fix

# 类型检查
mypy app/
```

#### 代码风格示例

```python
# 好的示例
from typing import Optional
from pydantic import BaseModel, Field

class User(BaseModel):
    id: int = Field(..., description="用户 ID")
    name: str = Field(..., min_length=2, max_length=50)
    email: Optional[str] = None

class UserService:
    def __init__(self, user_repo: UserRepository):
        self.user_repo = user_repo

    async def get_user(self, user_id: int) -> Optional[User]:
        """获取用户信息"""
        return await self.user_repo.get_by_id(user_id)
```

### 4.2 API 设计规范

#### RESTful 命名

```
# 查询列表
GET /api/v1/courses
GET /api/v1/courses/{course_id}/chapters

# 查询单个
GET /api/v1/courses/{course_id}

# 创建
POST /api/v1/courses

# 更新
PUT /api/v1/courses/{course_id}
PATCH /api/v1/courses/{course_id}

# 删除
DELETE /api/v1/courses/{course_id}
```

#### 统一响应格式

```python
# 成功响应
{
    "code": 0,
    "message": "success",
    "data": { ... }
}

# 错误响应
{
    "code": 1001,
    "message": "Course not found",
    "requestId": "req_abc123"
}
```

---

## 5. 测试指南

### 5.1 测试分类

| 类型 | 目录 | 说明 | 运行命令 |
|------|------|------|----------|
| 单元测试 | `tests/unit/` | 单个函数/类的测试 | `pytest tests/unit/` |
| 集成测试 | `tests/integration/` | API 测试、数据库测试 | `pytest tests/integration/` |
| E2E 测试 | `tests/e2e/` | 端到端测试 | `pytest tests/e2e/` |

### 5.2 编写测试

#### 单元测试示例

```python
# tests/unit/algorithms/test_mastery.py
import pytest
from app.algorithms.mastery import MasteryCalculator

def test_calculate_mastery():
    calc = MasteryCalculator()
    mastery = calc.calculate(
        view_count=5,
        correct_count=8,
        wrong_count=2,
        recent_activity=True
    )
    assert 0.7 <= mastery <= 1.0
```

#### API 测试示例

```python
# tests/integration/test_courses.py
from httpx import AsyncClient

async def test_create_course(client: AsyncClient):
    response = await client.post(
        "/api/v1/courses",
        json={
            "teacherId": 1,
            "courseName": "测试课程",
            "description": "测试描述"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 0
    assert data["data"]["courseId"] is not None
```

### 5.3 运行测试

```bash
# 运行所有测试
pytest

# 运行特定文件
pytest tests/unit/test_example.py

# 并行运行
pytest -n auto

# 生成覆盖率报告
pytest --cov=app --cov-report=html
open htmlcov/index.html
```

---

## 附录

### A. 有用的命令

```bash
# 安装 pre-commit hooks
pre-commit install

# 手动运行 pre-commit
pre-commit run --all-files

# 查看项目依赖树
pip list
pipdeptree

# 清理缓存
find . -type d -name __pycache__ -prune -exec rm -rf {} \;
find . -type d -name .pytest_cache -prune -exec rm -rf {} \;
```

### B. 调试技巧

#### 使用 print

```python
# 在代码中添加
import logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

logger.debug("debug message")
logger.info("info message")
```

#### 使用 VS Code 调试器

创建 `.vscode/launch.json`：

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Python: FastAPI",
      "type": "python",
      "request": "launch",
      "module": "uvicorn",
      "args": [
        "main:app",
        "--reload",
        "--host", "0.0.0.0",
        "--port", "8000"
      ],
      "jinja": true,
      "justMyCode": true
    }
  ]
}
```

---

## 获取帮助

如果你在开发中遇到问题：

1. 查看 [架构设计文档](../design/01-architecture-design.md)
2. 查看 [技术方案文档](../design/02-technical-design.md)
3. 提交 Issue 询问

祝你开发愉快！
