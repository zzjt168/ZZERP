# ZZCoder 编程中心 - 下一步执行计划

## 📋 执行总结

### 2026-12-14 11:00 - 审计完成
- 分析了当前 ZZCoder 的代码结构
- 识别了 iframe 架构的问题
- 发现缺失的 P0-P3 功能

### 2026-12-14 11:30 - 架构重构完成
- 创建了新的架构设计文档
- 定义了 4 个阶段的开发计划
- 制定了详细的任务看板

### 2026-12-14 11:45 - 批准执行
- 老板批准了新架构方案
- 立即启动 Phase 1 开发

---

## 🚀 Phase 1 开发任务

### 任务 1: WebSocket 基础架构 (预计 3 天)

#### 后端 (Node.js + Express)
```
web/src/server/
├── index.js              # Express 应用
├── websocket.js          # WebSocket 服务
├── session.js            # 会话管理
├── node.js               # 节点管理
└── task.js               # 任务管理
```

#### 前端 (Vue 3)
```
web/src/composables/
├── useWebSocket.js       # WebSocket hook
├── useSession.js         # 会话 hook
├── useNode.js            # 节点 hook
└── useTask.js            # 任务 hook

web/src/api/
├── session.js            # 会话 API
├── node.js               # 节点 API
└── task.js               # 任务 API
```

#### 功能清单
- [ ] 创建 WebSocket 服务器
- [ ] 实现会话管理 (注册、连接、断开)
- [ ] 实现节点管理 (注册、在线检测、心跳)
- [ ] 实现消息路由 (设备 ↔ 节点 ↔ 云端)
- [ ] 实现 Redis 缓存
- [ ] 实现 MySQL 持久化

#### API 设计
```javascript
// WebSocket 连接
ws://localhost:8770/ws?nodeId={nodeId}&token={token}   // 公网经反代：wss://<域名>/zzcoder-api/ws?nodeId=...

// 会话管理
POST /api/session/connect          // 连接会话
POST /api/session/disconnect       // 断开会话
GET  /api/session/list             // 列出会话
GET  /api/session/history          // 获取历史

// 节点管理
POST /api/node/register            // 节点注册
GET  /api/node/status              // 节点状态
POST /api/node/heartbeat           // 心跳

// 任务管理
POST /api/task/create              // 创建任务
GET  /api/task/list                // 任务列表
PUT  /api/task/update              // 更新任务
DELETE /api/task/remove            // 删除任务
```

---

### 任务 2: 会话中心 (预计 2 天)

#### 功能清单
- [ ] 会话创建和销毁
- [ ] 多端消息同步
- [ ] 历史消息恢复
- [ ] 在线状态管理

#### 测试用例
1. 手机连接 → 自动同步历史
2. 电脑连接 → 接收手机消息
3. 断线重连 → 自动恢复会话
4. 多设备同时在线 → 消息广播

---

### 任务 3: 节点管理 (预计 2 天)

#### 功能清单
- [ ] 节点注册 API
- [ ] 在线状态检测
- [ ] 心跳机制
- [ ] 节点健康检查

#### 客户端实现
```javascript
// Mac 本地服务 (Local Agent Daemon)
// 文件: scripts/local-agent.js

const express = require('express');
const http = require('http');
const { WebSocketServer } = require('ws');
const redis = require('redis');
const mysql = require('mysql2');

// 节点注册
app.post('/api/node/register', (req, res) => {
  // 验证 token
  // 保存节点信息到 MySQL
  // 发送注册成功消息
});

// 心跳检查
app.post('/api/node/heartbeat', (req, res) => {
  // 更新节点在线状态
  // 发送心跳响应
});
```

---

### 任务 4: 任务管理系统 (预计 4 天)

#### 功能清单
- [ ] 任务创建 API
- [ ] 任务状态跟踪
- [ ] 任务暂停/恢复/取消
- [ ] 任务结果返回
- [ ] 任务日志记录

#### 数据库表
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

---

### 任务 5: 手机端原型 (预计 2 天)

#### 功能清单
- [ ] WebSocket 连接
- [ ] 发送自然语言指令
- [ ] 查看任务状态
- [ ] 审批权限请求
- [ ] 接收任务完成通知

---

## 📅 时间计划

| 阶段 | 任务 | 预计时间 | 里程碑 |
|------|------|----------|--------|
| Phase 1 | WebSocket + 会话中心 + 节点管理 + 任务管理 | 3+2+2+4+2=13天 | M1 |
| Phase 2 | Monaco Editor + 文件浏览器 + Git + 终端 | 2+2+2+2+1+2=11天 | M2 |
| Phase 3 | 多模型接入 + 额度管理 + 自动切换 | 3+2+2+1+2=10天 | M3 |
| Phase 4 | Agent + 需求分析 + 代码审查 + 自动测试 | 3+2+2+3+2+2=14天 | M4 |

**预计完成日期**: 2027-01-04 (40天)

---

## 🎯 M1 里程碑 (2026-12-27)

### 必须完成的功能
1. ✅ WebSocket 通信 (服务器 + 客户端)
2. ✅ 会话管理 (注册、连接、断开)
3. ✅ 节点管理 (注册、在线检测、心跳)
4. ✅ 任务管理 (创建、状态跟踪、结果返回)
5. ✅ 权限系统 (登录、授权、审批)
6. ✅ 手机端原型 (自然语言指令、任务查看)

### 验收标准
1. 手机可以发送自然语言指令到 Mac
2. Mac 执行任务并返回结果
3. 手机可以审批权限请求
4. 断线重连后自动恢复任务
5. 多设备之间消息同步

---

## 🛡️ 安全红线

1. ❌ 不允许本地终端暴露到公网
2. ❌ 不允许 API Key 暴露给前端
3. ❌ 开发/测试/生产环境必须隔离
4. ❌ 所有代码修改必须有版本记录
5. ❌ 高风险操作必须经过授权
6. ❌ 不得擅自开通收费服务
7. ✅ 所有敏感操作记录审计日志

---

## 📊 每日站会报告格式

### 日期: 2026-12-15

#### 昨日完成
- [任务 1] WebSocket 服务器基础框架搭建
- [任务 2] 会话管理 API 设计

#### 今日计划
- [任务 3] 实现节点注册 API
- [任务 4] 实现消息路由

#### 遇到的问题
- 无

#### 预计完成时间
- 2026-12-17

---

## 📞 联系方式

- **开发**: OpenClaw Agent
- **批准**: 老板
- **最后更新**: 2026-12-14

---

**记住**: 我们的最终目标是**将 ZZCoder 打造成 ZZERP 的持续自主开发中心**，通过手机自然语言指令管理整个公司的软件系统开发、维护和升级。

**立即开始 Phase 1 开发！**