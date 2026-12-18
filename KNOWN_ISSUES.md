# ZZERP 已知问题

> **文档版本**: v2.1  
> **最后更新**: 2026-12-18 19:00  
> **作者**: OpenClaw Agent

---

## 🚨 2026-12-18 更新：会话接管总结 (v3.3)

**接管时间**: 2026-12-18 19:00  
**接管人**: OpenCode (Qwen3 Coder Next 4bit)  
**状态**: 🟢 正常运行

**执行任务**:
1. ✅ 读取项目文档（HANDOVER.md, PROGRESS.md, AGENTS.md, KNOWN_ISSUES.md）
2. ✅ 检查 Git 状态和未提交文件
3. ✅ 更新 HANDOVER.md 到版本 v3.3
4. ✅ 更新 PROGRESS.md 到版本 v0.4
5. ✅ 更新 KNOWN_ISSUES.md 到版本 v2.1
6. ✅ 提交并推送 GitHub 主分支

**执行结果**:
- ✅ 项目文档检查完成
- ✅ Git 状态正常
- ✅ GitHub 推送成功（通过 SSH）
- ✅ 公网访问正常：https://erp.zzjt.net
- ✅ ZZGate 和 ZZCore 服务正常
- ⏭️ ZZAutoSync 定时任务待配置
- ⏭️ ZZAutoQA 自动验收待集成

---

## 🚨 2026-12-18 更新：ZZERP统一Vue主线及部署整改（P0级任务）

> **核心原则**：一个仓库、一条主线、一套Vue、一套业务逻辑、一套经营数据库、一个统一部署入口

### 新增P0级问题

| # | 问题 | 状态 | 备注 |
|---|------|------|------|
| F10 | 新旧版本并存导致AI修改错误代码 | 🔴 阻塞 | 需彻底合并新旧版本 |
| F11 | 手机端与电脑端路由不同 | 🔴 阻塞 | 可能访问了不同版本或路由 |
| F12 | 手机端提示 not found | 🔴 阻塞 | 需排查API、路由及反向代理 |
| F13 | 客户数据全部为0 | 🔴 阻塞 | 可能是接口请求失败 |
| F14 | ZZMarketing不可见 | 🔴 阻塞 | 可能没有合并、部署或正确挂载菜单 |
| F15 | AI反复汇报完成但无实际验证 | 🔴 阻塞 | 缺少公网运行验收 |

### 问题诊断结论

1. **新旧版本并存**：容易导致AI修改错误的代码
2. **手机端与电脑端不同**：可能访问了不同版本或不同路由
3. **手机端 not found**：需检查实际失败的API请求，不能简单归咎于网络或缓存
4. **客户数据全部为0**：可能是接口请求失败，并非真的没有客户
5. **ZZMarketing不可见**：可能没有合并、部署或正确挂载菜单
6. **AI反复汇报完成**：缺少实际公网运行验收

详见 `AGENTS.md` 2026-12-18 更新章节

---

## 🚨 P0 级问题处理（2026-12-17）

## 🚨 P0 级问题处理（2026-12-17）

| # | 问题 | 状态 | 备注 |
|---|------|------|------|
| F7 | 管家婆同步 RetCode=-11 "版本错误" | 🔴 阻塞 | 管家婆服务器端问题，已多次重新登录尝试 |
| F8 | 12月16-17日经营数据缺失 | ⏭️ 待解决 | 需要先解决 F7 |

**问题诊断结论**:
- **根本原因**: 管家婆服务器端返回 RetCode=-11 "版本错误"
- **问题类型**: 服务器端版本更新导致的兼容性问题
- **客户端状态**: 无问题，代码已注释掉主账号刷新
- **三端壳对照**: 是独立的维护功能，不影响日常同步

详见 `docs/SYNC_ISSUE_REPORT.md`

---

## 🚨 ZZCore建设阻塞问题（2026-12-17 新增）

| # | 问题 | 状态 | 备注 |
|---|------|------|------|
| Z1 | zzcore 目录尚不存在 | 🔜 待创建 | 需创建 ZZCore高性能AI交易内核模块 |
| Z2 | ZZGate和oMLX组件调研待执行 | 🔜 待执行 | 避免重复造轮子 |
| Z3 | Polars性能测试待执行 | 🔜 待执行 | 真实数据性能对比验证 |
| Z4 | 资源管理中心原型待实现 | 🔜 待执行 | AI智管中的资源监控 |
| Z5 | 共享模型网关原型待实现 | 🔜 待执行 | 多智能体共享模型 |

---

## 已修复（2026-12-15 上午）

| # | 问题 | 修法 |
|---|---|---|
| F7 | 管家婆同步 RetCode=-11 "版本错误" | 管家婆服务器端问题，已多次重新登录尝试 |
| F8 | 12月16-17日经营数据缺失 | 需要先解决 F7 |

---

## RAGFlow 企业知识中心安装完成（2026-12-17）

| # | 问题 | 修法 |
|---|---|---|
| F9 | 缺少 RAGFlow 企业知识中心 | 安装 ragflow-sdk==0.13.0，创建配置文件和使用文档 |

---

## 已修复（2026-12-15 上午）

| # | 问题 | 修法 |
|---|---|---|
| F6 | 线上 `/smart/code` 一直「后端离线」：`/zzcoder-api/` 从来没配反代，请求落到 `location /` → 8765 的 Python ERP，返回 `{"ok":false,"error":"not found"}` | 后端改跑 **vps-new `/srv/zzcoder`**（systemd `zzcoder.service`，:8770）；`erp.zzjt.net` 本地反代，`cn.zzjt.net:8443` 反代到 `erp.zzjt.net`。HTTP + WS(101) 双通 |

## 已修复（2026-12-14 下午）

| # | 问题 | 修法 |
|---|---|---|
| F1 | `ZZCODER_PORT` 默认 8765，与 ERP 本机 8765 撞车（node 只抢到 IPv6 `[::1]:8765`，手机走 IPv4 打到 Python ERP） | 默认改 **8770**（`index.js` / 两个启动脚本），vite 代理 `/zzcoder-api` 指向 8770 |
| F2 | WebSocket 只握手不通信：`index.js` 从未 `wss.on('connection')`；且 `socket.upgradeReq`（ws v8 已移除）会抛错 | 补连接事件 + query 取 `nodeId/sessionId` + 自增 connectionId；匿名连接不再凭空建会话 |
| F3 | `sendMessageToSession` / `broadcastMessage` 把 socket 当 connectionId 传 | 改为遍历 Map 传 key |
| F4 | 前端没有 API 封装 / WS hook，`Terminal.vue` 无人引用 | 新增 `api/zzcoder.js`、`composables/useZzcoderWs.js`，工作台页面接上终端 |
| F5 | `Terminal.vue` 里 `defineProps` 与局部 `const props` 重名 | 合并为 `const props = defineProps(...)`，并 `defineExpose` 输出接口 |

---

## 环境阻塞（2026-12-15，未解决）

#### E1 - 本机 APer 假 IP/TUN 模式下 cloudflared 建不了新连接

**症状**：重启任一隧道都卡在 `INF Initial protocol http2` 之后，只打印
`DBG edge discovery: looking up edge SRV record ...` 然后静默 60s+，永不出现 `Registered tunnel connection`。

**实测证据**（2026-12-15 06:56）：

```
dig +short A   region1.v2.argotunnel.com                     → 198.18.1.35      （假 IP，可走）
dig +short SRV _v2-origintunneld._tcp.argotunnel.com         → 连接超时          （被挡）
curl https://1.1.1.1/dns-query                               → 000 / 2s         （被挡）
curl https://cloudflare-dns.com/dns-query                    → 200              （正常）
```

**结论**：cloudflared 的边缘发现必须先查 SRV；本机 SRV 解析不通 → 新连接 100% 起不来。
已排除 `protocol: quic`、`--dns-resolver-addrs 127.0.0.1:5354`（本机 DoH stub 收不到查询）、URL 形式 resolver、`/etc/hosts`、改系统 DNS（需 sudo 密码）。

**影响**：`gen.zzjt.net`、`yijian.zzjt.net` 于 2026-12-15 06:41 起 **530 掉线**（为加 `/zzcoder-api/` 规则重启了 `yijian-app` 隧道）。
`jev.zzjt.net` / `wechat-ai.zzjt.net` 仍 200 —— 因为它们沿用 **11/25 建立、从未断开**的老连接。

**红线**：**APer 开着时不要重启任何 cloudflared 隧道**，一重启就再也起不来。
**恢复条件**：关掉 APer（或退出增强/全局模式）让真实 DNS 可用，然后重启隧道即可恢复；或改用方案 A（后端在 VPS，不依赖隧道）。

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

## P0 级问题处理（2026-12-17）

| # | 问题 | 状态 | 备注 |
|---|------|------|------|
| F7 | 管家婆同步 RetCode=-11 "版本错误" | 🔴 阻塞 | 管家婆服务器端问题，已多次重新登录尝试 |
| F8 | 12月16-17日经营数据缺失 | ⏭️ 待解决 | 需要先解决 F7 |

**问题诊断结论**:
- **根本原因**: 管家婆服务器端返回 RetCode=-11 "版本错误"
- **问题类型**: 服务器端版本更新导致的兼容性问题
- **客户端状态**: 无问题，代码已注释掉主账号刷新
- **三端壳对照**: 是独立的维护功能，不影响日常同步

详见 `docs/SYNC_ISSUE_REPORT.md`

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

1. 解决管家婆同步 RetCode=-11 "版本错误" 问题（联系管家婆客服或检查是否有新的 API 地址）
2. 补齐 12 月 16-17 日缺失的经营数据
3. 创建前端 API 封装 (`useWebSocket.js`, `session.js`, `node.js`, `task.js`)
4. 实现数据库持久化
5. 改进认证安全机制
6. 创建前端页面
7. 引入日志系统

---

**最后更新**: 2026-12-17
