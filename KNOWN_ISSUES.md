# ZZCoder 已知问题

> **文档版本**: v1.0  
> **最后更新**: 2026-12-14  
> **作者**: OpenClaw Agent

---

## 已修复（2026-12-14 下午）

| # | 问题 | 修法 |
|---|---|---|
| F1 | `ZZCODER_PORT` 默认 8765，与 ERP 本机 8765 撞车（node 只抢到 IPv6 `[::1]:8765`，手机走 IPv4 打到 Python ERP） | 默认改 **8770**（`index.js` / 两个启动脚本），vite 代理 `/zzcoder-api` 指向 8770 |
| F2 | WebSocket 只握手不通信：`index.js` 从未 `wss.on('connection')`；且 `socket.upgradeReq`（ws v8 已移除）会抛错 | 补连接事件 + query 取 `nodeId/sessionId` + 自增 connectionId；匿名连接不再凭空建会话 |
| F3 | `sendMessageToSession` / `broadcastMessage` 把 socket 当 connectionId 传 | 改为遍历 Map 传 key |
| F4 | 前端没有 API 封装 / WS hook，`Terminal.vue` 无人引用 | 新增 `api/zzcoder.js`、`composables/useZzcoderWs.js`，工作台页面接上终端 |
| F5 | `Terminal.vue` 里 `defineProps` 与局部 `const props` 重名 | 合并为 `const props = defineProps(...)`，并 `defineExpose` 输出接口 |

---

## 问题列表

### P0 - 关键问题

#### 1. 缺少前端 API 封装
**优先级**: P0  
**状态**: ✅ 已修复（F4）  
**描述**:  
- `web/src/composables/useWebSocket.js` 尚未创建
- `web/src/api/session.js` 尚未创建
- `web/src/api/node.js` 尚未创建
- `web/src/api/task.js` 尚未创建

**影响**:  
- 前端无法调用后端 API
- WebSocket 连接无法建立

**解决方案**:  
- 创建 `useWebSocket.js` 实现 WebSocket 连接和自动重连
- 创建 `session.js`, `node.js`, `task.js` 实现 API 封装

---

### P1 - 重要问题

#### 2. 缺少数据库持久化
**优先级**: P1  
**状态**: ⏭️ 待处理  
**描述**:  
- 当前会话、节点、任务数据仅存储在内存中
- 服务器重启后所有数据丢失

**影响**:  
- 服务器重启后需要重新注册所有节点
- 任务历史丢失

**解决方案**:  
- 创建 MySQL 数据库表
- 实现数据持久化

---

#### 3. 缺少认证安全机制
**优先级**: P1  
**状态**: ⏭️ 待处理  
**描述**:  
- 当前认证仅使用简单的 token 验证
- 缺少 JWT 或 OAuth2 等标准认证机制
- 密码以明文形式存储在代码中

**影响**:  
- 安全性不足
- 不适合生产环境

**解决方案**:  
- 使用 JWT 进行认证
- 密码使用 bcrypt 加密存储
- 实现 refresh token 机制

---

### P2 - 一般问题

#### 4. 缺少前端页面
**优先级**: P2  
**状态**: ⏭️ 待处理  
**描述**:  
- `web/src/views/SessionList.vue` 尚未创建
- `web/src/views/NodeList.vue` 尚未创建
- `web/src/views/TaskList.vue` 尚未创建

**影响**:  
- 无法通过界面管理会话、节点、任务

**解决方案**:  
- 创建 Vue 页面组件
- 实现管理界面

---

#### 5. 缺少日志系统
**优先级**: P2  
**状态**: ⏭️ 待处理  
**描述**:  
- 当前日志仅使用 `console.log`
- 缺少结构化日志和日志持久化

**影响**:  
- 日志难以查询和分析
- 生产环境无法追踪问题

**解决方案**:  
- 引入 pino 或 winston 日志库
- 实现日志轮转和持久化

---

## 历史问题

### 已解决

#### 1. 路由文件缺失
**优先级**: P0  
**状态**: ✅ 已解决  
**描述**:  
- `web/src/server/routes/` 目录不存在
- 所有路由文件缺失

**解决方案**:  
- 创建了完整的路由文件
- 实现了所有 CRUD 接口

---

#### 2. 管理器注入顺序错误
**优先级**: P0  
**状态**: ✅ 已解决  
**描述**:  
```
SyntaxError: The requested module './routes/auth.js' does not provide an export named 'setSessionManager'
```

**解决方案**:  
- 移除 `auth.js` 的 `setSessionManager` 导入
- 将管理器注入移到初始化之后

---

## 问题处理流程

1. **发现问题** → 记录到 `KNOWN_ISSUES.md`
2. **评估优先级** → P0/P1/P2
3. **分配任务** → 创建 GitHub Issue
4. **处理问题** → 提交代码
5. **验证修复** → 运行测试
6. **更新文档** → 标记为已解决

---

## 下一步计划

1. 创建前端 API 封装 (`useWebSocket.js`, `session.js`, `node.js`, `task.js`)
2. 实现数据库持久化
3. 改进认证安全机制
4. 创建前端页面
5. 引入日志系统

---

**最后更新**: 2026-12-14
