# ZZCoder 编程中心 - 架构设计文档

## 1. 架构概览

### 1.1 目标
将 ZZCoder 打造成 ZZERP 的**持续自主开发中心**，支持通过手机自然语言指令管理整个公司的软件系统开发、维护和升级。

### 1.2 原则
- ✅ 复用成熟组件，禁止重复造轮子
- ✅ iframe 仅作为短期过渡方案
- ✅ 在 ZZERP 和 OpenCode 之间建立统一服务接口
- ✅ 保持现有 ERP 架构稳定

### 1.3 技术栈
```
ZZERP (企业平台)
├── 后端
│   ├── Node.js + Express (API 服务)
│   ├── WebSocket (实时通信)
│   ├── Redis (会话和缓存)
│   └── MySQL (数据存储)
├── 前端
│   ├── Vue 3 + Element Plus
│   └── Monaco Editor
└── 本地节点
    ├── OpenCode/OpenChamber (编程引擎)
    ├── Node.js (本地服务)
    └── Git (版本控制)
```

---

## 2. 新架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        ZZERP 企业平台 (VPS)                          │
├─────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │   统一会话中心 │  │   任务管理系统 │  │   模型管理中心 │               │
│  │  (WebSocket) │  │   (Task Manager)│  │  (Model Hub) │               │
│  └──────────────┘  └──────────────┘  └──────────────┘               │
│                              │                                        │
│                      ┌───────┴───────┐                               │
│                      │  Redis Cache  │                               │
│                      └───────┬───────┘                               │
│                              │                                        │
│              ┌───────────────┴───────────────┐                      │
│              │  MySQL Database (持久化)        │                      │
│              └────────────────────────────────┘                      │
└─────────────────────────────────────────────────────────────────────┘
                            ↓ WebSocket
┌─────────────────────────────────────────────────────────────────────┐
│                      Mac 本地节点 (Local Node)                       │
├─────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              本地服务 (Local Agent Daemon)                    │   │
│  │  - 节点注册和在线检测                                          │   │
│  │  - 任务执行调度                                                │   │
│  │  - 终端命令执行                                                │   │
│  │  - 文件系统访问                                                │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                              │                                        │
│              ┌───────────────┴───────────────┐                      │
│              │  编程引擎 (Programming Engine) │                      │
│              └───────────────┬───────────────┘                      │
│                              │                                        │
│        ┌─────────────────────┼─────────────────────┐               │
│        │                     │                     │               │
│  ┌─────▼─────┐         ┌─────▼─────┐         ┌─────▼─────┐        │
│  │ OpenCode  │         │OpenChamber│         │  本地工具  │        │
│  │ 编程引擎   │         │交互界面   │         │Git/MCP等  │        │
│  └───────────┘         └───────────┘         └───────────┘        │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                   多模型中心 (Model Hub)                      │   │
│  │  - Claude / GPT / Gemini / DeepSeek                          │   │
│  │  - Qwen / Kimi / GLM                                         │   │
│  │  - Ollama / LM Studio (本地模型)                             │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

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
  assigned_to VARCHAR(255),  -- 可以是设备ID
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

### 3.4 模型管理中心 (Model Hub)

**职责**:
- 多模型供应商接入
- 模型账号管理
- 额度和配额管理
- 自动切换策略

**数据结构**:
```json
{
  "models": [
    {
      "id": "openai-gpt-4",
      "provider": "openai",
      "name": "GPT-4 Turbo",
      "apiKey": "sk-xxx",
      "quota": 1000000,
      "used": 500000,
      "remaining": 500000,
      "autoSwitch": true,
      "fallbackModel": "openai-gpt-3.5"
    },
    {
      "id": "ollama-qwen",
      "provider": "ollama",
      "name": "Qwen2 7B",
      "url": "http://localhost:11434",
      "model": "qwen2:7b"
    }
  ]
}
```

---

## 4. 通信协议设计

### 4.1 WebSocket 协议

```javascript
// 连接
ws://localhost:8770/ws?nodeId=mac-studio-001&token=xxx   // 公网：wss://erp.zzjt.net/zzcoder-api/ws?nodeId=...

// 消息格式
{
  "type": "message|task|command|response|heartbeat",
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

## 6. 实施计划

### Phase 1: 基础架构（2周）

| 任务 | 预计时间 | 里程碑 |
|------|----------|--------|
| WebSocket 服务端 | 2天 | M1-1 |
| WebSocket 客户端 | 1天 | M1-1 |
| 会话管理 | 2天 | M1-2 |
| 节点注册 | 1天 | M1-3 |
| 任务管理 | 3天 | M1-4 |
| 权限系统 | 2天 | M1-5 |
| 手机端原型 | 2天 | M1-6 |

**M1 目标**: 完成 WebSocket 通信 + 节点注册 + 任务管理 + 权限系统

### Phase 2: 编程能力（2周）

| 任务 | 预计时间 | 里程碑 |
|------|----------|--------|
| Monaco Editor | 2天 | M2-1 |
| 文件浏览器 | 2天 | M2-2 |
| 终端封装 | 2天 | M2-3 |
| Git 操作 | 2天 | M2-4 |
| 差异对比 | 1天 | M2-5 |
| 完整测试 | 2天 | M2-6 |

**M2 目标**: 完成 Monaco Editor + 文件浏览器 + Git + 终端

### Phase 3: AI 能力（2周）

| 任务 | 预计时间 | 里程碑 |
|------|----------|--------|
| 多模型接入 | 3天 | M3-1 |
| 额度管理 | 2天 | M3-2 |
| 本地模型 | 2天 | M3-3 |
| 自动切换 | 1天 | M3-4 |
| 完整测试 | 2天 | M3-5 |

**M3 目标**: 完成多模型接入 + 额度管理 + 自动切换

### Phase 4: 高级功能（2周）

| 任务 | 预计时间 | 里程碑 |
|------|----------|--------|
| 多 Agent | 3天 | M4-1 |
| 需求分析 | 2天 | M4-2 |
| 代码审查 | 2天 | M4-3 |
| 自动测试 | 3天 | M4-4 |
| MCP 工具 | 2天 | M4-5 |
| Skills 管理 | 2天 | M4-6 |

**M4 目标**: 完成多 Agent + 需求分析 + 代码审查 + 自动测试

---

## 7. 当前状态

✅ **批准通过**: 2026-12-14
⚠️ **当前阶段**: Phase 1 基础架构开发中
⏳ **预计完成**: 2027-01-04 (M1)

---

## 8. 下一步行动

1. ✅ 创建开发看板
2. ✅ 编写架构设计文档
3. 🔄 **正在执行**: 搭建 WebSocket 基础架构
4. ⏳ 开发会话中心
5. ⏳ 实现节点注册
6. ⏳ 完成任务管理系统

---

**文档版本**: v1.0  
**最后更新**: 2026-12-14  
**作者**: OpenClaw Agent