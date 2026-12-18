# ZZGate 生产部署补充说明

> **补充日期**: 2026-12-18  
> **作者**: Claude Code AI 审查  
> **状态**: P0 优先级 - 立即执行

---

## 1. 生产环境环境变量清单

### 1.1 必填环境变量（生产环境）

| 变量名 | 说明 | 示例 | 安全要求 |
|--------|------|------|----------|
| `ZZ_DB_URL` | 数据库连接字符串 | `postgresql+psycopg://zzgate:xxx@prod-db:5432/zzgate` | 从 Vault/KMS 注入 |
| `ZZ_MASTER_KEY` | 主密钥（32字节十六进制） | `prod-$(openssl rand -hex 32)` | 从 Vault/KMS 注入 |
| `ZZ_GJP_DSN` | 管家婆 SQL Server 连接字符串 | `DRIVER={ODBC Driver 17 for SQL Server};SERVER=...;UID=...;PWD=...` | 从 Vault/KMS 注入 |
| `ZZ_REDIS_URL` | Redis 连接字符串（可选） | `redis://prod-redis:6379/0` | 可选，用于缓存 |
| `ZZ_ENV` | 环境标识 | `prod` | 明文 |
| `ZZ_API_HOST` | API 监听地址 | `0.0.0.0` | 明文 |
| `ZZ_API_PORT` | API 监听端口 | `8000` | 明文 |

### 1.2 可选环境变量

| 变量名 | 说明 | 默认值 | 示例 |
|--------|------|--------|------|
| `ZZ_RATE_LIMIT_PER_MINUTE` | 每分钟请求限制 | `600` | `1000` |
| `ZZ_DAILY_QUOTA` | 每日配额 | `100000` | `1000000` |
| `ZZ_VERSION` | 版本标识（建议使用 git commit） | `$(git rev-parse --short HEAD)` | `v1.0.0` |
| `ZZ_CRYPTO_BACKEND` | 加密后端 | `fernet` | `fernet` 或 `aesgcm` |

### 1.3 环境变量设置示例

```bash
# 生产环境环境变量设置（必须从 Vault/KMS 注入，禁止写入文件）
export ZZ_DB_URL="postgresql+psycopg://zzgate:xxx@prod-db:5432/zzgate"
export ZZ_MASTER_KEY="prod-$(openssl rand -hex 32)"
export ZZ_GJP_DSN="DRIVER={ODBC Driver 17 for SQL Server};SERVER=...;UID=...;PWD=..."
export ZZ_REDIS_URL="redis://prod-redis:6379/0"
export ZZ_ENV="prod"
```

---

## 2. 生产部署指南

### 2.1 环境准备

#### 2.1.1 服务器要求

| 项目 | 要求 | 说明 |
|------|------|------|
| 操作系统 | Ubuntu 22.04 LTS / CentOS 7 | 64 位 |
| CPU | 4 核以上 | 建议 8 核 |
| 内存 | 8GB 以上 | 建议 16GB |
| 磁盘 | 100GB 以上 | 建议 SSD |
| 网络 | 外网访问 | 8000 端口开放 |

#### 2.1.2 依赖安装

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装 Python 3.9
sudo apt install -y python3.9 python3.9-venv python3.9-dev

# 安装 PostgreSQL 16
sudo apt install -y postgresql-16 postgresql-client-16

# 安装 ODBC Driver for SQL Server（管家婆同步）
sudo apt install -y unixodbc unixodbc-dev freetds-dev freetds-bin

# 安装 Redis（可选，用于缓存）
sudo apt install -y redis-server

# 安装 Nginx（用于反向代理和 TLS 终止）
sudo apt install -y nginx
```

### 2.2 部署步骤

#### 2.2.1 步骤 1：克隆代码

```bash
cd /opt
git clone <repository_url> zzgate
cd zzgate
```

#### 2.2.2 步骤 2：创建虚拟环境

```bash
python3.9 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### 2.2.3 步骤 3：配置数据库

```bash
# 创建数据库
sudo -u postgres createuser -P zzgate
sudo -u postgres createdb -O zzgate zzgate

# 运行迁移
cd db
alembic upgrade head
```

#### 2.2.4 步骤 4：配置环境变量

```bash
# 创建环境变量文件（禁止提交到 Git）
cat > .env <<EOF
ZZ_DB_URL=postgresql+psycopg://zzgate:xxx@127.0.0.1:5432/zzgate
ZZ_MASTER_KEY=prod-$(openssl rand -hex 32)
ZZ_GJP_DSN=DRIVER={ODBC Driver 17 for SQL Server};SERVER=...;UID=...;PWD=...
ZZ_ENV=prod
EOF

# 加载环境变量
source .env
```

#### 2.2.5 步骤 5：运行迁移

```bash
cd db
alembic upgrade head
```

#### 2.2.6 步骤 6：启动服务

```bash
# 后台启动
nohup uvicorn zzgate.api.app:create_app --factory --host 0.0.0.0 --port 8000 > /var/log/zzgate/app.log 2>&1 &

# 记录 PID
echo $! > /var/run/zzgate.pid
```

### 2.3 TLS/SSL 配置

#### 2.3.1 使用 Nginx 作为反向代理

```nginx
# /etc/nginx/sites-available/zzgate
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL 证书
    ssl_certificate /etc/ssl/certs/your-domain.com.crt;
    ssl_certificate_key /etc/ssl/private/your-domain.com.key;

    # SSL 配置
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers on;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    # HSTS 头
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    # 反向代理
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 30s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    # 健康检查
    location /api/v1/health {
        proxy_pass http://127.0.0.1:8000;
        access_log off;
    }
}
```

#### 2.3.2 启用配置

```bash
# 创建符号链接
sudo ln -s /etc/nginx/sites-available/zzgate /etc/nginx/sites-enabled/

# 测试配置
sudo nginx -t

# 重新加载 Nginx
sudo systemctl reload nginx
```

### 2.4 高可用配置

#### 2.4.1 使用 Systemd 管理服务

```ini
# /etc/systemd/system/zzgate.service
[Unit]
Description=ZZGate AI Data Gateway
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/zzgate
Environment="PATH=/opt/zzgate/.venv/bin"
Environment="ZZ_DB_URL=postgresql+psycopg://zzgate:xxx@127.0.0.1:5432/zzgate"
Environment="ZZ_MASTER_KEY=xxx"
Environment="ZZ_GJP_DSN=xxx"
Environment="ZZ_ENV=prod"
ExecStart=/opt/zzgate/.venv/bin/uvicorn zzgate.api.app:create_app --factory --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### 2.4.2 启用服务

```bash
# 重新加载 Systemd
sudo systemctl daemon-reload

# 启用服务
sudo systemctl enable zzgate

# 启动服务
sudo systemctl start zzgate

# 查看状态
sudo systemctl status zzgate
```

---

## 3. 健康检查

### 3.1 API 健康检查

```bash
# 本地测试
curl http://127.0.0.1:8000/api/v1/health

# 远程测试
curl https://your-domain.com/api/v1/health
```

### 3.2 数据库连接检查

```bash
# 检查数据库连接
curl -s http://127.0.0.1:8000/api/v1/data-health | python3 -m json.tool
```

### 3.3 管家婆同步状态检查

```bash
# 检查同步状态
python -m zzgate sync-status --config config/settings.example.yaml
```

---

## 4. 监控告警

### 4.1 Prometheus 指标

ZZGate 已集成 Prometheus 指标，访问 `/api/v1/metrics` 获取指标数据。

### 4.2 告警阈值建议

| 指标 | 警告阈值 | 严重阈值 | 说明 |
|------|----------|----------|------|
| API 响应时间 | > 1s | > 5s | 平均响应时间 |
| 错误率 | > 1% | > 5% | HTTP 5xx 错误率 |
| 数据库连接数 | > 50 | > 100 | 活跃连接数 |
| Redis 连接数 | > 10 | > 20 | 活跃连接数 |
| 同步延迟 | > 5min | > 15min | 管家婆同步延迟 |

### 4.3 日志轮转

```bash
# /etc/logrotate.d/zzgate
/var/log/zzgate/*.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    create 0644 www-data www-data
    postrotate
        systemctl reload zzgate > /dev/null 2>&1 || true
    endscript
}
```

---

## 5. 备份与恢复

### 5.1 数据库备份

```bash
# 备份命令
pg_dump -h prod-db -U zzgate -d zzgate > /backup/zzgate_$(date +%Y%m%d).sql

# 恢复命令
psql -h prod-db -U zzgate -d zzgate < /backup/zzgate_20261218.sql
```

### 5.2 配置备份

```bash
# 备份环境变量（加密存储）
gpg --encrypt --recipient your-email@example.com .env

# 备份配置文件
tar -czf /backup/zzgate_config_$(date +%Y%m%d).tar.gz config/
```

---

## 6. 安全加固

### 6.1 文件权限

```bash
# 目录权限
chmod -R 755 /opt/zzgate
chmod -R 700 /opt/zzgate/var

# 文件权限
chmod 600 /opt/zzgate/.env
chmod 644 /opt/zzgate/README.md
```

### 6.2 网络安全

```bash
# 防火墙规则
sudo ufw allow 443/tcp
sudo ufw allow 80/tcp
sudo ufw deny 8000/tcp
```

### 6.3 审计日志

```bash
# 查看 API 调用日志
tail -f /var/log/zzgate/app.log | grep "api_call"
```

---

## 7. 故障排查

### 7.1 常见问题

#### 7.1.1 服务启动失败

```bash
# 检查日志
tail -n 100 /var/log/zzgate/app.log

# 检查环境变量
env | grep ZZ_

# 检查数据库连接
psql -h 127.0.0.1 -U zzgate -d zzgate -c "SELECT 1"
```

#### 7.1.2 数据库连接失败

```bash
# 检查 PostgreSQL 服务
sudo systemctl status postgresql

# 检查数据库用户
sudo -u postgres psql -c "SELECT usename FROM pg_user WHERE usename='zzgate';"
```

#### 7.1.3 管家婆同步失败

```bash
# 检查 DSN 连接
python -c "from zzgate.adapters import GjpSqlServerAdapter; print('DSN valid')"

# 查看同步日志
tail -f /tmp/zzgate_daily_sync.out
```

### 7.2 调试模式

```bash
# 启用调试模式
export ZZ_ENV=dev
export LOG_LEVEL=DEBUG

# 重新启动服务
sudo systemctl restart zzgate
```

---

## 8. 版本升级

### 8.1 升级步骤

```bash
# 停止服务
sudo systemctl stop zzgate

# 备份数据库
pg_dump -h prod-db -U zzgate -d zzgate > /backup/zzgate_$(date +%Y%m%d).sql

# 拉取新代码
cd /opt/zzgate
git pull origin main

# 运行迁移
cd db
alembic upgrade head

# 重启服务
sudo systemctl start zzgate
```

### 8.2 回滚步骤

```bash
# 停止服务
sudo systemctl stop zzgate

# 恢复数据库
psql -h prod-db -U zzgate -d zzgate < /backup/zzgate_20261218.sql

# 恢复旧代码
git reset --hard <old-commit-hash>

# 重启服务
sudo systemctl start zzgate
```

---

## 9. 参考链接

- [zzgate/README.md](../README.md) - 主文档
- [deploy/README.md](../deploy/README.md) - 部署辅助脚本
- [docs/OPS_LOGIN_SYNC.md](../../docs/OPS_LOGIN_SYNC.md) - 同步运维手册

---

*本补充说明由 Claude Code AI 审查生成，基于 2026-12-18 审查结果*
