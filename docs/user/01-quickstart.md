# SmartEdu 快速开始指南

欢迎使用 SmartEdu！本指南将帮助你在 5 分钟内启动并运行 SmartEdu。

---

## 前提条件

在开始之前，请确保你已安装：

- **Python 3.11** 或更高版本
- **Docker** 和 **Docker Compose**（推荐，用于运行 MySQL）
- **Git**（可选，用于克隆代码）

---

## 第一步：获取代码

如果你还没有 SmartEdu 代码，请先获取：

```bash
cd /path/to/your/workspace
# 如果有 Git 仓库
# git clone <repository-url>
cd smartedu
```

（或者直接进入你已有的项目目录）

---

## 第二步：配置环境

### 2.1 创建配置文件

复制示例配置文件：

```bash
cp .env.example .env
```

### 2.2 编辑配置文件

打开 `.env` 文件，根据你的环境修改配置：

```env
# ===== 数据库配置 =====
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=123456
MYSQL_DATABASE=smartedu

# ===== 应用配置 =====
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=true

# ===== 数据目录 =====
DATA_DIR=./data
PDF_UPLOAD_DIR=./data/pdf
```

> **注意**：`MYSQL_PASSWORD` 需要与下面 `docker-compose.yml` 中的配置一致。

---

## 第三步：启动数据库

### 3.1 使用 Docker Compose（推荐）

在项目根目录下运行：

```bash
docker-compose up -d
```

这将启动一个 MySQL 8.0 容器，并自动初始化数据库表结构。

### 3.2 验证数据库

检查容器是否正常运行：

```bash
docker-compose ps
```

你应该看到 `smartedu-mysql` 容器状态为 `Up`。

---

## 第四步：安装 Python 依赖

### 4.1 创建虚拟环境（推荐）

```bash
# Linux/Mac
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 4.2 安装依赖

```bash
pip install -r requirements.txt
```

或者使用 `pyproject.toml`：

```bash
pip install -e .
```

---

## 第五步：启动应用

### 5.1 启动服务

```bash
python main.py
```

你会看到类似这样的输出：

```
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [12345]
INFO:     Started server process [12346]
```

### 5.2 验证启动

打开浏览器，访问：

```
http://localhost:8000
```

如果看到重定向到 `/docs` 或 `/ui/`，说明启动成功！

---

## 第六步：开始使用

### 6.1 访问 Web UI

在浏览器中打开：

```
http://localhost:8000/ui/
```

你将看到 SmartEdu 的主页面。

### 6.2 查看 API 文档

访问自动生成的 API 文档：

```
http://localhost:8000/docs
```

在这里你可以看到所有可用的 API 接口，并直接在浏览器中测试它们。

---

## 常见问题

### Q: Docker 无法启动怎么办？

**A**: 如果你不想使用 Docker，可以直接在本地安装 MySQL 8.0，然后：

1. 创建数据库：`CREATE DATABASE smartedu CHARACTER SET utf8mb4;`
2. 执行 `db/schema.sql` 初始化表结构
3. 修改 `.env` 中的数据库连接信息

### Q: Python 依赖安装失败？

**A**: 尝试升级 pip 后重试：

```bash
pip install --upgrade pip
```

如果仍然失败，检查你的 Python 版本是否 >= 3.11。

### Q: 端口 8000 被占用了？

**A**: 修改 `.env` 中的 `API_PORT`，或者在启动时指定：

```bash
python main.py --port 8080
```

---

## 下一步

现在你已经成功启动了 SmartEdu！接下来可以：

- 阅读 [用户使用手册](./02-user-manual.md) 了解完整功能
- 查看 [API 文档](../developer/api.md) 进行集成开发
- 阅读 [开发者指南](../developer/01-developer-guide.md) 参与开发

---

## 获取帮助

如果遇到问题：

1. 查看 `logs/` 目录下的日志文件
2. 查阅完整的 [问题排查指南](./99-troubleshooting.md)
3. 提交 Issue 获得帮助

祝你使用愉快！
