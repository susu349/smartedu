# SmartEdu - 智能 PDF 学习系统

<div align="center">

**版本**: v2.0 | **更新**: 2026-04-26

[快速开始](#-快速开始) • [文档](#-文档) • [功能](#-核心功能)

</div>

---

## 📚 项目简介

SmartEdu 是一个基于 PDF 教材的智能知识提取与自适应学习系统。它可以：

- 📄 **自动解析 PDF 教材**：一键上传，自动提取知识点
- 🕸️ **构建知识图谱**：可视化展示知识点之间的关联
- 🧠 **个性化学习推荐**：根据掌握情况推荐下一步学习内容
- 📝 **自测练习系统**：自动出题，即时反馈

---

## 🚀 快速开始

### 流水线脚本（最简单）

如果你有一本 PDF 教材想要处理：

```bash
python scripts/run_pipeline.py /path/to/your/book.pdf
```

这个脚本会依次运行：
1. PDF 解析分块 → 2. 知识抽取 → 3. 练习题生成

详细说明请查看 [快速开始](./QUICKSTART.md)。

### 使用 Web UI（Docker）

```bash
# 启动服务
docker-compose up -d

# 访问应用: http://localhost:8000
```

### 本地开发

```bash
# 1. 安装依赖
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. 启动数据库
docker-compose up -d mysql

# 3. 启动应用
python main.py
```

详细步骤请查看 [快速开始指南](./docs/user/01-quickstart.md)。

---

## 📖 文档

### 用户文档

- [快速开始指南](./docs/user/01-quickstart.md) - 5 分钟上手
- [用户使用手册](./docs/user/02-user-manual.md) - 完整功能说明

### 开发者文档

- [架构设计](./docs/design/01-architecture-design.md) - 系统架构与技术选型
- [技术方案](./docs/design/02-technical-design.md) - 模块设计与 API 规范
- [数据库设计](./docs/design/03-database-design.md) - 表结构与 ER 图
- [开发者指南](./docs/developer/01-developer-guide.md) - 开发工作流与规范
- [API 文档](./docs/developer/api.md) - 接口详细文档

### 运维文档

- [部署指南](./docs/operations/01-deployment-guide.md) - 各种环境的部署方式
- [故障排查](./docs/operations/02-troubleshooting.md) - 常见问题解决

---

## 🎯 核心功能

### 1. PDF 智能解析

- 自动提取教材内容与知识点
- 识别章节结构
- 构建知识点关联

### 2. 知识图谱可视化

- 交互式知识图谱
- 节点颜色表示掌握度
- 边表示依赖关系
- 支持缩放、拖拽、筛选

### 3. 自适应学习推荐

- **掌握度计算**：综合查看次数、正确率、近期活动
- **贪心算法**：高效的路径规划
- **个性化推荐**：根据你的状态推荐下一步学习内容

### 4. 自测练习

- 自动出题
- 即时反馈与解析
- 自动更新掌握度

---

## 📁 项目结构

```
smartedu/
├── app/                      # 应用代码
│   ├── api/                 # API 路由
│   ├── services/            # 业务逻辑
│   ├── repositories/        # 数据访问
│   ├── algorithms/          # 算法模块
│   ├── models/              # 数据模型
│   └── core/                # 基础设施
├── agent/                   # LLM Agent（保持原状）
├── tool/                    # 工具模块（保持原状）
├── webui/                   # 前端页面
├── db/                      # 数据库 schema
├── scripts/                 # 运维脚本
├── tests/                   # 测试
├── docs/                    # 文档
│   ├── design/              # 设计文档
│   ├── user/                # 用户文档
│   ├── developer/           # 开发者文档
│   └── operations/          # 运维文档
├── main.py                  # 启动入口
├── pyproject.toml           # 项目配置
├── docker-compose.yml       # Docker 编排
└── README.md                # 项目首页
```

---

## 🛠️ 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.11+, FastAPI |
| 数据库 | MySQL 8.0 |
| 前端 | 原生 HTML/JS/CSS |
| 可视化 | vis-network |
| 部署 | Docker, Docker Compose |

---

## 📈 项目状态

| 功能 | 状态 |
|------|------|
| PDF 解析 | ✅ 完成 |
| 知识图谱 | ✅ 完成 |
| 学习推荐 | ✅ 完成 |
| 自测系统 | ✅ 完成 |
| 文档体系 | ✅ 完成 |

---

## 🤝 贡献

欢迎贡献代码！请先阅读 [开发者指南](./docs/developer/01-developer-guide.md)。

---

## 📄 许可证

本项目仅供学习与研究使用。

---

## 🙋 支持

如有问题，请：

1. 查看 [故障排查指南](./docs/operations/02-troubleshooting.md)
2. 提交 Issue

---

<div align="center">

**如果这个项目对你有帮助，请给个 Star ⭐**

</div>
