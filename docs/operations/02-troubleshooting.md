# SmartEdu 故障排查指南

遇到问题时，请按照本指南进行排查。

---

## 目录

1. [通用排查步骤](#1-通用排查步骤)
2. [启动问题](#2-启动问题)
3. [数据库问题](#3-数据库问题)
4. [API 问题](#4-api-问题)
5. [前端问题](#5-前端问题)
6. [性能问题](#6-性能问题)

---

## 1. 通用排查步骤

当遇到问题时，建议按以下顺序排查：

### 1.1 检查日志

```bash
# 查看应用日志
tail -f logs/app.log

# Docker Compose
docker-compose logs -f app

# Systemd
sudo journalctl -u smartedu -f
```

### 1.2 检查服务状态

```bash
# 检查所有服务
docker-compose ps

# 或者检查进程
ps aux | grep uvicorn
ps aux | grep mysql
```

### 1.3 检查资源使用

```bash
# 检查磁盘空间
df -h

# 检查内存
free -h

# 检查 CPU
top
```

---

## 2. 启动问题

### 2.1 端口被占用

**症状**:

```
OSError: [Errno 98] Address already in use
```

**排查**:

```bash
# 查看端口占用
lsof -i :8000
# 或者
netstat -tlnp | grep 8000
```

**解决**:

```bash
# 方式 1: 杀死占用进程
kill -9 <pid>

# 方式 2: 使用其他端口
python main.py --port 8080
```

### 2.2 数据库连接失败

**症状**:

```
sqlalchemy.exc.OperationalError: (pymysql.err.OperationalError)
Can't connect to MySQL server on 'localhost:3306'
```

**排查**:

```bash
# 检查 MySQL 是否运行
docker-compose ps mysql
# 或者
sudo systemctl status mysql

# 测试连接
mysql -h localhost -u root -p

# 检查 .env 配置
cat .env | grep MYSQL_
```

**解决**:

1. 确认 MySQL 正在运行
2. 检查 `.env` 中的连接信息是否正确
3. 检查防火墙设置

### 2.3 依赖安装失败

**症状**:

```
ERROR: Could not find a version that satisfies the requirement xxx
```

**排查**:

```bash
# 检查 Python 版本
python --version

# 升级 pip
pip install --upgrade pip
```

**解决**:

```bash
# 使用国内镜像
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 3. 数据库问题

### 3.1 表不存在

**症状**:

```
Table 'smartedu.xxx' doesn't exist
```

**解决**:

```bash
# 重新导入 schema
mysql -u root -p smartedu < db/schema.sql

# Docker 方式
docker-compose exec -T mysql mysql -u root -p123456 smartedu < db/schema.sql
```

### 3.2 字符集问题

**症状**: 中文显示为乱码

**解决**:

确认 MySQL 配置：

```sql
SHOW VARIABLES LIKE 'character%';
SHOW VARIABLES LIKE 'collation%';
```

确保使用 `utf8mb4` 字符集。

### 3.3 连接数过多

**症状**:

```
ERROR 1040 (08004): Too many connections
```

**排查**:

```sql
SHOW STATUS LIKE 'Threads_connected';
SHOW PROCESSLIST;
```

**解决**:

1. 减少应用的连接池大小
2. 增加 MySQL 的最大连接数:

```sql
SET GLOBAL max_connections = 200;
```

---

## 4. API 问题

### 4.1 500 内部错误

**排查**:

1. 查看应用日志获取详细堆栈信息
2. 检查数据库连接
3. 检查请求参数

**常见原因**:

- 数据库查询失败
- 空指针异常
- 类型转换错误

### 4.2 404 未找到

**排查**:

```bash
# 检查路由是否正确注册
curl http://localhost:8000/docs
```

**常见原因**:

- URL 拼写错误
- HTTP 方法错误（GET vs POST）
- 路由未正确注册

### 4.3 400 参数错误

**排查**:

查看响应中的 `message` 字段，通常会有详细的参数错误信息。

**常见原因**:

- 必填字段缺失
- 类型不匹配
- 格式错误

---

## 5. 前端问题

### 5.1 静态资源 404

**症状**: CSS/JS 文件加载失败

**排查**:

```bash
# 检查 webui 目录
ls -la webui/

# 检查 Nginx 配置（如果使用）
ls -la /etc/nginx/sites-enabled/
```

**解决**:

1. 确认 `webui/` 目录存在
2. 检查 Nginx 配置中的路径是否正确

### 5.2 API 请求失败

**症状**: 前端显示"网络错误"

**排查**:

打开浏览器开发者工具（F12），查看 Network 标签页：

- 请求是否发送？
- 状态码是什么？
- 响应内容是什么？

**常见原因**:

- API 地址配置错误
- CORS 问题
- 后端服务未启动

### 5.3 知识图谱不显示

**排查**:

1. 检查浏览器控制台是否有 JavaScript 错误
2. 检查 API 返回的数据格式
3. 确认 vis-network 库是否正确加载

---

## 6. 性能问题

### 6.1 API 响应慢

**排查**:

```bash
# 使用 curl 测试
curl -w "Total: %{time_total}s\n" http://localhost:8000/api/v1/courses

# 查看数据库慢查询
tail -f /var/log/mysql/slow.log
```

**优化建议**:

1. 添加数据库索引
2. 启用查询缓存
3. 使用 Redis 缓存热点数据

### 6.2 内存占用高

**排查**:

```bash
# 查看进程内存使用
top -p $(pgrep -f uvicorn)
```

**优化建议**:

1. 减少 worker 数量
2. 限制连接池大小
3. 检查是否有内存泄漏

### 6.3 PDF 解析慢

**排查**:

1. 检查 PDF 文件大小
2. 检查是否使用 OCR（对扫描件）

**优化建议**:

1. 使用异步任务队列（Celery/RQ）
2. 添加进度反馈
3. 对大文件进行分片处理

---

## 附录

### A. 获取帮助

如果按照以上步骤仍无法解决问题，请收集以下信息后提交 Issue：

1. 问题描述（复现步骤、预期结果、实际结果）
2. 错误日志（完整的堆栈信息）
3. 环境信息：
   - 操作系统版本
   - Python 版本
   - MySQL 版本
4. 配置文件（隐藏敏感信息）
5. 截图（如果有）

### B. 重置环境

如果想完全重置环境：

```bash
# Docker 方式
docker-compose down -v
docker-compose up -d

# 传统方式
sudo systemctl stop smartedu
sudo mysql -e "DROP DATABASE IF EXISTS smartedu; CREATE DATABASE smartedu;"
mysql -u root -p smartedu < db/schema.sql
sudo systemctl start smartedu
```
