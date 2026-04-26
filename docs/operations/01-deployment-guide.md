# SmartEdu 部署指南

本文档说明如何在各种环境中部署 SmartEdu。

---

## 目录

1. [环境要求](#1-环境要求)
2. [配置说明](#2-配置说明)
3. [Docker Compose 部署](#3-docker-compose-部署)
4. [传统部署](#4-传统部署)
5. [生产环境最佳实践](#5-生产环境最佳实践)

---

## 1. 环境要求

### 1.1 硬件要求

| 环境 | CPU | 内存 | 磁盘 |
|------|-----|------|------|
| 开发/测试 | 2 核 | 4 GB | 20 GB |
| 生产（小规模） | 4 核 | 8 GB | 50 GB |
| 生产（中大规模） | 8+ 核 | 16+ GB | 100+ GB |

### 1.2 软件要求

- **操作系统**: Linux (推荐 Ubuntu 22.04 LTS) / macOS / Windows Server
- **Python**: 3.11+
- **数据库**: MySQL 8.0+
- **Docker**: 20.10+ (可选)
- **Nginx**: 1.18+ (生产环境推荐)

---

## 2. 配置说明

### 2.1 环境变量

SmartEdu 使用 `.env` 文件管理配置。复制示例文件：

```bash
cp .env.example .env
```

### 2.2 配置项详解

#### 数据库配置

```env
# MySQL 连接配置
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_secure_password_here
MYSQL_DATABASE=smartedu
MYSQL_POOL_SIZE=10
MYSQL_POOL_RECYCLE=3600
```

#### 应用配置

```env
# 应用基本配置
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=false
ENV=production  # development / staging / production

# 密钥配置（生产环境务必修改）
SECRET_KEY=your-secret-key-here-change-in-production

# 日志配置
LOG_LEVEL=INFO
LOG_DIR=./logs
```

#### 文件存储配置

```env
# 数据目录
DATA_DIR=/var/lib/smartedu/data
PDF_UPLOAD_DIR=/var/lib/smartedu/data/pdf
```

---

## 3. Docker Compose 部署

这是最简单的部署方式，适合开发、测试和小规模生产环境。

### 3.1 准备 docker-compose.yml

```yaml
version: '3.8'

services:
  mysql:
    image: mysql:8.0
    container_name: smartedu-mysql
    restart: unless-stopped
    environment:
      MYSQL_ROOT_PASSWORD: ${MYSQL_PASSWORD:-123456}
      MYSQL_DATABASE: ${MYSQL_DATABASE:-smartedu}
      TZ: Asia/Shanghai
    ports:
      - "127.0.0.1:3306:3306"
    volumes:
      - mysql-data:/var/lib/mysql
      - ./db/schema.sql:/docker-entrypoint-initdb.d/01-schema.sql:ro
    command:
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
      - --default-authentication-plugin=mysql_native_password
    networks:
      - smartedu-network

  app:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: smartedu-app
    restart: unless-stopped
    ports:
      - "8000:8000"
    environment:
      MYSQL_HOST: mysql
      MYSQL_PORT: 3306
      MYSQL_USER: root
      MYSQL_PASSWORD: ${MYSQL_PASSWORD:-123456}
      MYSQL_DATABASE: ${MYSQL_DATABASE:-smartedu}
      DEBUG: "false"
      ENV: production
    depends_on:
      - mysql
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
    networks:
      - smartedu-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

  nginx:
    image: nginx:1.25-alpine
    container_name: smartedu-nginx
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./webui:/app/webui:ro
      - ./logs/nginx:/var/log/nginx
    depends_on:
      - app
    networks:
      - smartedu-network

volumes:
  mysql-data:

networks:
  smartedu-network:
    driver: bridge
```

### 3.2 准备 Dockerfile

```dockerfile
FROM python:3.11-slim-bookworm

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 创建必要的目录
RUN mkdir -p /app/data /app/logs

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动应用
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

### 3.3 准备 Nginx 配置

创建 `nginx.conf`：

```nginx
events {
    worker_connections 1024;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    log_format  main  '$remote_addr - $remote_user [$time_local] "$request" '
                      '$status $body_bytes_sent "$http_referer" '
                      '"$http_user_agent" "$http_x_forwarded_for"';

    access_log  /var/log/nginx/access.log  main;

    sendfile        on;
    keepalive_timeout  65;

    upstream app_server {
        server app:8000;
    }

    server {
        listen 80;
        server_name your-domain.com;
        client_max_body_size 50M;

        # 静态文件
        location /ui/ {
            alias /app/webui/;
            expires 30d;
            add_header Cache-Control "public, immutable";
        }

        # API 代理
        location / {
            proxy_pass http://app_server;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            # WebSocket 支持
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";

            # 超时设置
            proxy_connect_timeout 60s;
            proxy_send_timeout 60s;
            proxy_read_timeout 60s;
        }

        # 健康检查端点
        location /health {
            proxy_pass http://app_server/health;
            access_log off;
        }
    }
}
```

### 3.4 启动服务

```bash
# 1. 设置环境变量
cp .env.example .env
# 编辑 .env，修改密码等敏感信息

# 2. 启动所有服务
docker-compose up -d

# 3. 查看状态
docker-compose ps

# 4. 查看日志
docker-compose logs -f app
```

### 3.5 验证部署

访问以下地址验证：

- 应用首页: http://your-server
- API 文档: http://your-server/docs
- 健康检查: http://your-server/health

---

## 4. 传统部署

如果你不想使用 Docker，可以按照以下步骤部署。

### 4.1 安装 Python 3.11

```bash
# Ubuntu 22.04
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv python3.11-dev

# 创建虚拟环境
python3.11 -m venv /opt/smartedu/venv
source /opt/smartedu/venv/bin/activate
```

### 4.2 安装 MySQL 8.0

```bash
# Ubuntu 22.04
sudo apt-get install -y mysql-server-8.0

# 启动 MySQL
sudo systemctl start mysql
sudo systemctl enable mysql

# 创建数据库
sudo mysql -u root
```

```sql
CREATE DATABASE smartedu CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'smartedu'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON smartedu.* TO 'smartedu'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

```bash
# 导入表结构
mysql -u smartedu -p smartedu < db/schema.sql
```

### 4.3 部署应用代码

```bash
# 创建目录
sudo mkdir -p /opt/smartedu
sudo chown -R $USER:$USER /opt/smartedu

# 复制代码
cd /opt/smartedu
git clone <repository-url> .

# 安装依赖
source venv/bin/activate
pip install -r requirements.txt

# 创建数据目录
mkdir -p /opt/smartedu/data /opt/smartedu/logs

# 配置环境变量
cp .env.example .env
# 编辑 .env
```

### 4.4 使用 Systemd 管理服务

创建 `/etc/systemd/system/smartedu.service`：

```ini
[Unit]
Description=SmartEdu Application
After=network.target mysql.service

[Service]
Type=notify
User=www-data
Group=www-data
WorkingDirectory=/opt/smartedu
Environment="PATH=/opt/smartedu/venv/bin"
EnvironmentFile=/opt/smartedu/.env
ExecStart=/opt/smartedu/venv/bin/uvicorn \
    main:app \
    --host 127.0.0.1 \
    --port 8000 \
    --workers 4 \
    --access-log /opt/smartedu/logs/access.log \
    --error-log /opt/smartedu/logs/error.log
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

启动服务：

```bash
sudo systemctl daemon-reload
sudo systemctl start smartedu
sudo systemctl enable smartedu

# 查看状态
sudo systemctl status smartedu
```

### 4.5 配置 Nginx 反向代理

安装 Nginx：

```bash
sudo apt-get install -y nginx
```

创建 `/etc/nginx/sites-available/smartedu`：

```nginx
server {
    listen 80;
    server_name your-domain.com;
    client_max_body_size 50M;

    access_log /var/log/nginx/smartedu-access.log;
    error_log /var/log/nginx/smartedu-error.log;

    location /ui/ {
        alias /opt/smartedu/webui/;
        expires 30d;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

启用站点：

```bash
sudo ln -s /etc/nginx/sites-available/smartedu /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

---

## 5. 生产环境最佳实践

### 5.1 安全加固

#### 修改默认密码

务必修改以下默认密码：

- MySQL root 密码
- `.env` 中的 `SECRET_KEY`
- 数据库用户密码

#### 配置 HTTPS

使用 Let's Encrypt 免费证书：

```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

Certbot 会自动配置 Nginx 的 HTTPS。

#### 配置防火墙

```bash
# Ubuntu UFW
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### 5.2 数据库备份

创建备份脚本 `/opt/smartedu/scripts/backup-db.sh`：

```bash
#!/bin/bash
BACKUP_DIR="/opt/smartedu/backups"
DATE=$(date +%Y%m%d_%H%M%S)
MYSQL_USER="smartedu"
MYSQL_PASSWORD="your-password"
MYSQL_DATABASE="smartedu"

mkdir -p $BACKUP_DIR

mysqldump -u$MYSQL_USER -p$MYSQL_PASSWORD $MYSQL_DATABASE \
    | gzip > $BACKUP_DIR/smartedu_$DATE.sql.gz

# 保留最近 30 天的备份
find $BACKUP_DIR -name "smartedu_*.sql.gz" -mtime +30 -delete
```

添加到 crontab：

```bash
# 每天凌晨 2 点备份
0 2 * * * /opt/smartedu/scripts/backup-db.sh
```

### 5.3 日志轮转

创建 `/etc/logrotate.d/smartedu`：

```
/opt/smartedu/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    missingok
    notifempty
    create 0640 www-data www-data
    sharedscripts
    postrotate
        systemctl reload smartedu
    endscript
}
```

### 5.4 监控

#### 进程监控

使用 Monit 或 Supervisor 监控进程。

#### 日志监控

配置 ELK (Elasticsearch + Logstash + Kibana) 或使用云服务。

---

## 附录

### A. 常用命令

```bash
# Docker Compose
docker-compose up -d         # 启动服务
docker-compose down          # 停止服务
docker-compose logs -f app   # 查看应用日志
docker-compose restart       # 重启服务

# Systemd
sudo systemctl start smartedu
sudo systemctl stop smartedu
sudo systemctl restart smartedu
sudo systemctl status smartedu
sudo journalctl -u smartedu -f
```

### B. 故障排查

参见 [故障排查指南](./02-troubleshooting.md)
