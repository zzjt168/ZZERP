# ZZERP 技术架构文档

> **文档版本**: v1.1  
> **最后更新**: 2026-12-14  
> **作者**: OpenClaw Agent

---

## 1. 总体架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          ZZERP 企业平台 (VPS)                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        ZZCoder 编程中心                               │   │
│  │                                                                       │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │   │
│  │  │   统一会话中心 │  │   任务管理系统 │  │   模型管理中心 │               │   │
│  │  │  (WebSocket) │  │   (Task Manager)│  │  (Model Hub) │               │   │
│  │  └──────────────┘  └──────────────┘  └──────────────┘               │   │
│  │                              │                                        │   │
│  │                      ┌───────┴───────┐                               │   │
│  │                      │  Redis Cache  │                               │   │
│  │                      └───────┬───────┘                               │   │
│  │                              │                                        │   │
│  │              ┌───────────────┴───────────────┐                      │   │
│  │              │  MySQL Database (持久化)        │                      │   │
│  │              └────────────────────────────────┘                      │   │
│  │                                                                       │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │              智能体调度中心 (Agent Orchestrator)            │   │   │
│  │  │  - 多智能体协作                                              │   │   │
│  │  │  - 自动任务拆分                                              │   │   │
│  │  │  - 长期记忆系统                                              │   │   │
│  │  │  - 模型路由                                                  │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                   ↓ WebSocket
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Mac 本地节点 (Local Node)                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │              本地服务 (Local Agent Daemon)                          │   │
│  │  - 节点注册和在线检测                                              │   │
│  │  - 任务执行调度                                                    │   │
│  │  - 终端命令执行                                                    │   │
│  │  - 文件系统访问                                                    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                                │
│              ┌───────────────┴───────────────┐                              │
│              │  编程引擎 (Programming Engine) │                              │
│              └───────────────┬───────────────┘                              │
│                              │                                                │
│        ┌─────────────────────┼─────────────────────┐                       │
│        │                     │                     │                       │
│  ┌─────▼─────┐         ┌─────▼─────┐         ┌─────▼─────┐                │
│  │ OpenCode  │         │OpenChamber│         │  本地工具  │                │
│  │ 编程引擎   │         │交互界面   │         │Git/MCP等  │                │
│  └───────────┘         └───────────┘         └───────────┘                │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                   多模型中心 (Model Hub)                            │   │
│  │  - Claude / GPT / Gemini / DeepSeek                                │   │
│  │  - Qwen / Kimi / GLM                                               │   │
│  │  - Ollama / LM Studio (本地模型)                                   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. 技术栈

### 2.1 后端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Node.js | Latest | Web 服务器 |
| Express | ^5.3.0 | HTTP API 框架 |
| WebSocket | ^8.23.2 | 实时通信 |
| Redis | ^6.4.0 | 缓存和会话存储 |
| MySQL | ^3.26.6 | 数据持久化 |
| UUID | ^14.0.3 | 唯一标识符生成 |

### 2.2 前端技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| Vue | ^3.5.47 | 前端框架 |
| Vue Router | ^5.7.1 | 路由管理 |
| Pinia | ^4.1.0 | 状态管理 |
| Element Plus | ^2.3.2 | UI 组件库 |
| Monaco Editor | - | 代码编辑器 |

### 2.3 本地编程引擎

| 工具 | 用途 |
|------|------|
| OpenCode | 自主编程核心引擎 |
| OpenChamber | 编程交互界面 |
| Codex | 辅助编程工具 |
| Claude Code | 编程辅助工具 |

---

## 3. 核心模块设计

### 3.1 统一会话中心 (Session Center)

**职责**:
- 管理所有设备的会话连接
- 多端消息同步和历史恢复
- 会话状态管理

**API 设计**:
```javascript
// 连接会话
POST /api/session/connect
{
  "nodeId": "mac-studio-001",
  "deviceId": "iphone-15-pro",
  "deviceName": "iPhone 15 Pro"
}

// 发送消息
POST /api/session/message
{
  "sessionId": "sess_123",
  "from": "device_001",
  "to": "node_001",
  "type": "command",
  "content": "git status"
}

// 同步历史
GET /api/session/history?sessionId=sess_123&limit=100
```

### 3.2 任务管理系统 (Task Manager)

**职责**:
- 任务创建、分配、执行
- 任务状态跟踪
- 任务暂停/恢复/取消
- 任务结果返回

**数据库表**:
```sql
-- 任务表
CREATE TABLE tasks (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  project_id BIGINT NOT NULL,
  title VARCHAR(255) NOT NULL,
  description TEXT,
  status ENUM('pending', 'running', 'paused', 'completed', 'failed') DEFAULT 'pending',
  priority TINYINT DEFAULT 0,
  created_by BIGINT,
  assigned_to VARCHAR(255),
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  started_at TIMESTAMP,
  completed_at TIMESTAMP,
  metadata JSON
);

-- 任务日志表
CREATE TABLE task_logs (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  task_id BIGINT NOT NULL,
  log_type ENUM('info', 'warning', 'error', 'success'),
  message TEXT,
  created_at TIMESTAMP
);
```

### 3.3 本地节点管理 (Local Node Manager)

**职责**:
- 节点注册和发现
- 在线状态检测
- 节点健康检查

**API 设计**:
```javascript
// 节点注册
POST /api/node/register
{
  "nodeId": "mac-studio-001",
  "nodeName": "Mac Studio 本地开发机",
  "platform": "darwin",
  "cpu": "Apple M2 Pro",
  "memory": "32GB",
  "location": "office"
}

// 在线检测
GET /api/node/status?nodeId=mac-studio-001

// 心跳
POST /api/node/heartbeat
{
  "nodeId": "mac-studio-001",
  "timestamp": 1702560000000
}
```

### 3.4 智能体调度中心 (Agent Orchestrator)

**职责**:
- 多智能体协作
- 自动任务拆分
- 长期记忆系统
- 模型路由

**功能特性**:
- 支持多个 AI 智能体并行工作
- 自动将大任务拆分成小任务
- 交换和共享长期记忆
- 智能选择模型（成本优化）

---

## 4. 通信协议设计

### 4.1 WebSocket 协议

```javascript
// 连接
ws://localhost:8770/ws?nodeId=mac-studio-001&token=xxx   // 公网：wss://erp.zzjt.net/zzcoder-api/ws?nodeId=...

// 消息格式
{
  "type": "message|task|command|response|heartbeat|auth|auth_success|auth_failed",
  "sessionId": "sess_123",
  "from": "device_001",
  "to": "node_001",
  "timestamp": 1702560000000,
  "content": {
    // 具体内容
  }
}

// 示例：手机发送命令
{
  "type": "command",
  "sessionId": "sess_123",
  "from": "mobile-iphone",
  "to": "mac-studio-001",
  "content": {
    "command": "git status",
    "workdir": "/Users/kk/projects/zzerp"
  }
}

// 示例：Mac 返回结果
{
  "type": "response",
  "sessionId": "sess_123",
  "from": "mac-studio-001",
  "to": "mobile-iphone",
  "content": {
    "success": true,
    "output": "On branch main\nYour branch is up to date with 'origin/main'.\n\nnothing to commit, working tree clean\n",
    "duration": 500
  }
}
```

### 4.2 任务协议

```javascript
// 创建任务
{
  "type": "task_create",
  "content": {
    "title": "修复登录页 bug",
    "description": "修复用户登录后跳转错误的问题",
    "priority": 1,
    "assignedTo": "mac-studio-001"
  }
}

// 更新任务状态
{
  "type": "task_update",
  "content": {
    "taskId": 123,
    "status": "running",
    "progress": 50
  }
}
```

---

## 5. 安全设计

### 5.1 认证授权

```javascript
// 登录
POST /api/auth/login
{
  "username": "admin",
  "password": "xxx"
}

// 获取 token
{
  "token": "jwt_token_here",
  "expiresIn": 86400
}

// 验证 token
GET /api/auth/verify
Headers: { "Authorization": "Bearer xxx" }
```

### 5.2 权限控制

```javascript
// 权限定义
const PERMISSIONS = {
  'task:create': '创建任务',
  'task:read': '查看任务',
  'task:update': '更新任务',
  'task:delete': '删除任务',
  'node:connect': '连接节点',
  'model:use': '使用模型',
  'file:read': '读取文件',
  'file:write': '写入文件',
  'git:commit': '提交代码',
  'git:push': '推送代码',
  'system:deploy': '部署系统'
};

// 角色定义
const ROLES = {
  'admin': ['*'],  // 所有权限
  'developer': [
    'task:create',
    'task:read',
    'task:update',
    'node:connect',
    'model:use',
    'file:read',
    'file:write',
    'git:commit'
  ],
  'viewer': [
    'task:read',
    'model:read'
  ]
};
```

### 5.3 安全红线（必须遵守）

1. ❌ 不允许本地终端暴露到公网
2. ❌ 不允许 API Key 暴露给前端
3. ❌ 开发/测试/生产环境必须隔离
4. ❌ 所有代码修改必须有版本记录
5. ❌ 高风险操作必须经过授权（部署、删除数据库等）
6. ❌ 不得擅自开通收费服务
7. ✅ 所有敏感操作记录审计日志

---

## 6. 部署方案

### 6.1 本地开发环境

```bash
# 安装依赖
cd /Users/kk/AI_Workspace/zezong-zhiguan/web
npm install

# 启动开发服务器
npm run dev

# 启动 ZZCoder 服务器
node web/src/server/index.js
```

### 6.2 VPS 生产环境

使用 `scripts/deploy_zzerp_dual.sh` 部署脚本：

```bash
# 部署到 VPS
./scripts/deploy_zzerp_dual.sh

# 访问地址
# 主站: https://cn.zzjt.net:8443
# ZZCoder: https://cn.zzjt.net:8443/coder
```

---

## 7. 下一步计划

### Phase 1: 完善 ZZCoder 基础架构

| 任务 | 预计时间 | 状态 |
|------|----------|------|
| 创建 API 路由 | 1天 | 待办 |
| 创建前端 API 包装器 | 1天 | 待办 |
| 创建前端 Composables | 1天 | 待办 |
| 创建数据库 Schema | 1天 | 待办 |
| 本地 Agent Daemon | 2天 | 待办 |
| 完整测试 | 2天 | 待办 |

### Phase 2: 智能体调度中心

| 任务 | 预计时间 | 状态 |
|------|----------|------|
| 研究 Ruflo 架构 | 2天 | 待办 |
| 提取核心模块 | 2天 | 待办 |
| 实现 Agent Worker Pool | 2天 | 待办 |
| 实现 Task Decomposition Engine | 2天 | 待办 |
| 实现 Long-term Memory | 2天 | 待办 |

---

**文档版本**: v1.1  
**最后更新**: 2026-12-14  
**作者**: OpenClaw Agent
