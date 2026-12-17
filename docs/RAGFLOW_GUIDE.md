# RAGFlow 企业知识中心使用指南

> **文档版本**: v1.0  
> **最后更新**: 2026-12-17  
> **作者**: OpenClaw Agent

---

## 目录

1. [安装](#安装)
2. [启动 RAGFlow](#启动-ragflow)
3. [配置](#配置)
4. [使用](#使用)
5. [文档上传](#文档上传)
6. [API 参考](#api-参考)

---

## 安装

### 系统要求

- Python 3.10 或更高版本
- Docker (可选，用于运行 RAGFlow 服务器)

### 安装 RAGFlow SDK

```bash
python3.12 -m pip install --break-system-packages ragflow-sdk==0.13.0
```

### 验证安装

```bash
python3.12 -c "import ragflow_sdk; print('RAGFlow SDK version:', ragflow_sdk.__version__)"
```

---

## 启动 RAGFlow

### 使用 Docker 启动（推荐）

```bash
bash scripts/start_ragflow.sh
```

### 手动启动

```bash
docker run -d \
    --name ragflow \
    -p 80:80 \
    -p 9000:9000 \
    --restart=unless-stopped \
    infiniflow/ragflow
```

### 验证服务器

访问 `http://localhost` 查看 RAGFlow UI。

---

## 配置

### 环境变量

```bash
export RAGFLOW_API_KEY=your_api_key
export RAGFLOW_BASE_URL=http://localhost:80
```

### 配置文件

编辑 `config/zzerp_ragflow_config.json`:

```json
{
  "ragflow": {
    "api_key": "your_api_key",
    "base_url": "http://localhost:80",
    "version": "v1"
  },
  "knowledge_base": {
    "name": "zzerp-knowledge",
    "description": "ZZERP 企业知识中心"
  }
}
```

---

## 使用

### 创建知识库

```python
from ragflow_sdk import RAGFlow

# 初始化客户端
client = RAGFlow("your_api_key", "http://localhost")

# 创建知识库
dataset = client.create_dataset(
    name="zzerp-knowledge",
    description="ZZERP 企业知识中心",
    language="Chinese",
    permission="me",
    chunk_method="naive"
)

print(f"知识库 ID: {dataset.id}")
```

### 检索文档

```python
# 获取知识库
dataset = client.get_dataset("zzerp-knowledge")

# 检索
query = "销售订单列表有哪些列"
chunks = dataset.chunk(query=query, limit=5)

for chunk in chunks:
    print(f"得分: {chunk.similarity}")
    print(f"内容: {chunk.content}")
    print("---")
```

### 创建聊天机器人

```python
# 创建聊天
chat = client.create_chat(
    name="zzerp-assistant",
    description="ZZERP 助手",
    dataset_ids=[dataset.id],
    llm={
        "model_name": None,
        "temperature": 0.1,
        "max_tokens": 1000
    }
)

# 开始对话
session = chat.create_session()

# 发送消息
response = session.ask("如何查询销售订单？")

print(response.answer)
```

---

## 文档上传

### 上传单个文档

```python
dataset = client.get_dataset("zzerp-knowledge")

with open("path/to/document.md", 'rb') as f:
    result = dataset.upload_document(f)
    print(f"上传成功: {result}")
```

### 批量上传文档

```bash
python3 scripts/setup_ragflow.py
```

脚本会自动：
1. 扫描 `docs/` 目录下的 Markdown 文件
2. 上传到知识库
3. 显示上传结果统计

---

## API 参考

### RAGFlow

```python
class RAGFlow:
    def __init__(self, api_key: str, base_url: str, version: str = "v1")
    
    def create_dataset(self, name: str, ...) -> DataSet
    def get_dataset(self, name: str) -> DataSet
    def list_datasets(self, ...) -> List[DataSet]
    def delete_datasets(self, ids: List[str])
    
    def create_chat(self, name: str, ...) -> Chat
    def list_chats(self, ...) -> List[Chat]
    
    def post(path, json=None, ...)
    def get(path, params=None, ...)
    def delete(path, json)
    def put(path, json)
```

### DataSet

```python
class DataSet:
    def upload_document(self, file)
    def list_documents(self, ...) -> List[Document]
    def delete_documents(self, ids: List[str])
    
    def chunk(self, query: str, limit: int = 5) -> List[Chunk]
```

### Chat

```python
class Chat:
    def create_session(self) -> Session
    def list_sessions(self, ...) -> List[Session]
```

### Session

```python
class Session:
    def ask(self, question: str, stream: bool = False)
    def chat(self, question: str, stream: bool = False)
```

---

## 故障排除

### 连接失败

**问题**: 无法连接到 RAGFlow 服务器

**解决方案**:
1. 检查 Docker 是否运行: `docker ps`
2. 检查 RAGFlow 容器: `docker logs ragflow`
3. 检查端口是否被占用: `lsof -i :80`

### API Key 错误

**问题**: `Unauthorized` 错误

**解决方案**:
1. 访问 RAGFlow UI: `http://localhost`
2. 登录获取 API Key
3. 设置环境变量: `export RAGFLOW_API_KEY=your_api_key`

### 文档上传失败

**问题**: 文档上传失败或_chunk 方法未实现

**解决方案**:
1. 检查文档格式是否为 Markdown
2. 检查文件大小是否超过限制
3. 查看服务器日志: `docker logs ragflow`

---

## 下一步

1. **配置文档扫描**: 设置自动扫描和上传文档
2. **建立检索系统**: 创建 ZZERP 专属的检索问答系统
3. **集成到业务**: 将 RAGFlow 集成到 ZZERP 业务流程
4. **建立知识图谱**: 使用 RAGFlow 的知识图谱功能

---

## 参考文档

- [RAGFlow 官方文档](https://ragflow.io/docs)
- [Python API 参考](https://ragflow.io/docs/python_api_reference)
- [GitHub 仓库](https://github.com/infiniflow/ragflow)

---

**最后更新**: 2026-12-17
