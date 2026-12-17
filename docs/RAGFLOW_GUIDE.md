# RAGFlow 知识库系统使用指南

**项目**: 泽众智管 (ZZERP)  
**文档版本**: v1.0  
**更新日期**: 2026-12-18  
**作者**: OpenClaw AI Agent

---

## 📚 目录

1. [快速入门](#快速入门)
2. [安装验证](#安装验证)
3. [服务管理](#服务管理)
4. [使用方法](#使用方法)
5. [ZZERP 集成](#zzerp-集成)
6. [故障排除](#故障排除)
7. [常见问题](#常见问题)

---

## 🚀 快速入门

### 前置条件

- ✅ Mac Studio M3 Ultra 96GB
- ✅ Docker Desktop ARM64 v4.103.0
- ✅ RAGFlow 镜像已拉取 (`infiniflow/ragflow:v0.13.0`)

### 启动 RAGFlow

```bash
cd /Users/kk/AI_Workspace/zezong-zhiguan
docker compose -f docker-compose.ragflow.yml up -d
```

### 访问 RAGFlow

- **Web UI**: http://localhost:18080
- **API 端点**: http://localhost:18080/api/v1

---

## ✅ 安装验证

### 验证 Docker Desktop

```bash
# 检查 Docker 版本
docker --version

# 检查 Docker 守护进程
docker info

# 检查 Docker Compose
docker compose version
```

### 验证 RAGFlow 服务

```bash
# 检查容器状态
docker ps | grep ragflow

# 查看容器日志
docker logs ragflow

# 检查 API 健康状态
curl http://localhost:18080/api/v1/health
```

---

## 🛠️ 服务管理

### 启动服务

```bash
docker compose -f docker-compose.ragflow.yml up -d
```

### 停止服务

```bash
docker compose -f docker-compose.ragflow.yml down
```

### 重启服务

```bash
docker compose -f docker-compose.ragflow.yml restart
```

### 查看日志

```bash
# 实时查看日志
docker logs -f ragflow

# 查看最近 100 行日志
docker logs --tail 100 ragflow
```

### 进入容器

```bash
docker exec -it ragflow /bin/bash
```

---

## 💡 使用方法

### 1. Web UI 使用

1. 打开浏览器访问: http://localhost:18080
2. 首次登录需要初始化管理员账号
3. 创建知识库 → 上传文档 → 训练模型 → 开始问答

### 2. API 使用

#### 健康检查

```bash
curl http://localhost:18080/api/v1/health
```

#### 创建知识库

```bash
curl -X POST http://localhost:18080/api/v1/kb \
  -H "Content-Type: application/json" \
  -d '{
    "kb_name": "my_knowledge_base",
    "kb_info": "My knowledge base for ZZERP"
  }'
```

#### 上传文档

```bash
curl -X POST http://localhost:18080/api/v1/doc \
  -H "Content-Type: application/json" \
  -d '{
    "kb_name": "my_knowledge_base",
    "file_path": "/path/to/document.pdf"
  }'
```

#### 查询知识库

```bash
curl -X POST http://localhost:18080/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "如何使用 ZZERP?",
    "kb_name": "my_knowledge_base"
  }'
```

### 3. 配置文件

配置文件位于: `/Users/kk/AI_Workspace/zezong-zhiguan/ragflow_config`

主要配置项:
- `ragflow_api_host`: API 监听地址 (默认: 0.0.0.0)
- `ragflow_api_port`: API 端口 (默认: 80)
- `ragflow_embedding_model`: 嵌入模型 (默认: flag-embedding)

---

## 🔗 ZZERP 集成

### 1. 连接配置

在 ZZERP 中添加以下配置:

```json
{
  "ragflow": {
    "url": "http://localhost:18080",
    "api_key": "your_api_key",
    "default_kb": "ZZERP_Knowledge_Base"
  }
}
```

### 2. oMLX 模型集成

ZZERP 可以配置使用本地 oMLX 模型:

```json
{
  "omlx": {
    "url": "http://localhost:8000",
    "model": "your_model_name"
  }
}
```

### 3. 数据同步

- 知识库文档自动同步到 ZZERP
- 用户问答记录同步分析
- 反馈学习机制

---

## 🐛 故障排除

### 问题 1: Docker 初始化失败

**症状**: `Failed to initialize: protocol not available`

**解决方案**:
1. 通过 GUI 启动 Docker Desktop
2. 完成首次配置向导
3. 等待 Docker Desktop 完全启动

### 问题 2: RAGFlow 容器无法启动

**症状**: `docker ps | grep ragflow` 无输出

**检查步骤**:
```bash
# 检查容器状态
docker ps -a | grep ragflow

# 查看容器日志
docker logs ragflow

# 检查端口占用
lsof -i :18080
```

**解决方案**:
1. 停止服务: `docker compose down`
2. 清理数据卷: `docker volume prune`
3. 重新启动: `docker compose up -d`

### 问题 3: API 端点无法访问

**症状**: `curl http://localhost:18080` 返回连接超时

**检查步骤**:
```bash
# 检查容器状态
docker ps | grep ragflow

# 检查端口映射
docker inspect ragflow | grep -A 10 "Ports"

# 检查防火墙设置
sudo ufw status
```

**解决方案**:
1. 重启容器: `docker compose restart ragflow`
2. 检查端口是否被占用
3. 检查 Docker 网络设置

---

## ❓ 常见问题

### Q1: RAGFlow 占用多少内存？

**A**: RAGFlow 默认配置占用约 4-8GB 内存，根据知识库大小和并发量调整。

### Q2: 如何备份知识库？

**A**: 备份数据卷:
```bash
docker run --rm -v ragflow_data:/data -v $(pwd):/backup alpine tar czf /backup/ragflow_data.tar.gz /data
```

### Q3: 如何更新 RAGFlow？

**A**: 拉取新镜像并重启:
```bash
docker pull infiniflow/ragflow:latest
docker compose -f docker-compose.ragflow.yml up -d
```

### Q4: 如何重置 RAGFlow？

**A**: 完全重置（清除所有数据）:
```bash
docker compose -f docker-compose.ragflow.yml down -v
```

---

## 📚 参考资料

- [RAGFlow 官方文档](https://docs.ragflow.io/)
- [Docker Compose 文档](https://docs.docker.com/compose/)
- [ZZERP 开发文档](./ZZERP_DEVELOPMENT.md)

---

## 📞 技术支持

如有问题，请检查以下资源:
1. RAGFlow GitHub Issues: https://github.com/infiniflow/ragflow/issues
2. Docker Community Forums: https://forums.docker.com/
3. ZZERP 技术支持团队

---

**文档版本**: v1.0  
**生成日期**: 2026-12-18  
**维护者**: OpenClaw AI Agent
