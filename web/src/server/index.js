/**
 * ZZCoder 编程中心服务器
 * =================================
 * 核心功能：
 * - Express Web 服务器
 * - WebSocket 实时通信
 * - 会话管理
 * - 节点管理
 * - 任务管理
 * - 权限认证
 */

import express from 'express';
import { createServer } from 'http';
import { WebSocketServer } from 'ws';
import { fileURLToPath } from 'url';
import path from 'path';
import { dirname } from 'path';

// 获取当前文件目录
const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

// 导入模块
import { createSessionManager } from './session.js';
import { createNodeManager } from './node.js';
import { createTaskManager } from './task.js';
import { createAuthManager } from './auth.js';

// 创建 Express 应用
const app = express();

// 中间件配置
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true }));

// CORS 配置
app.use((req, res, next) => {
  res.header('Access-Control-Allow-Origin', '*');
  res.header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS');
  res.header('Access-Control-Allow-Headers', 'Content-Type, Authorization');
  
  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }
  next();
});

// 静态文件服务
app.use('/web', express.static(path.join(__dirname, '../../../dist')));

// API 路由
import authRoutes from './routes/auth.js';
import sessionRoutes from './routes/session.js';
import nodeRoutes from './routes/node.js';
import taskRoutes from './routes/task.js';
import messageRoutes from './routes/message.js';
import aiSmartRoutes from './routes/aiSmart.js';

app.use('/api/auth', authRoutes);
app.use('/api/session', sessionRoutes);
app.use('/api/node', nodeRoutes);
app.use('/api/task', taskRoutes);
app.use('/api/message', messageRoutes);
app.use('/api/ai', aiSmartRoutes);

// 健康检查
app.get('/health', (req, res) => {
  res.json({ status: 'ok', timestamp: Date.now() });
});

// 创建 HTTP 服务器
const server = createServer(app);

// WebSocket 配置
import { createWebSocketManager } from './websocket.js';

const wss = new WebSocketServer({ server });
const websocketManager = createWebSocketManager(wss);

// 关键：把 ws 的 connection 事件接到管理器上（此前漏了这一步，客户端能握手但收不到任何消息）
wss.on('connection', (socket, req) => {
  let nodeId = null;
  let sessionId = null;
  try {
    const url = new URL(req.url, 'http://localhost');
    nodeId = url.searchParams.get('nodeId');
    sessionId = url.searchParams.get('sessionId');
  } catch (_) { /* 非法 URL 当匿名连接 */ }
  websocketManager.handleConnection(socket, nodeId, sessionId);
});

// 初始化管理器
const sessionManager = createSessionManager(websocketManager);
const nodeManager = createNodeManager();
const taskManager = createTaskManager();
const authManager = createAuthManager();

// 绑定管理器到 WebSocket
websocketManager.setManagers({
  session: sessionManager,
  node: nodeManager,
  task: taskManager,
  auth: authManager
});

// 绑定管理器到路由
import { setSessionManager } from './routes/session.js';
import { setNodeManager } from './routes/node.js';
import { setTaskManager } from './routes/task.js';

setSessionManager(sessionManager);
setNodeManager(nodeManager);
setTaskManager(taskManager);

// 服务器信息
const PORT = process.env.ZZCODER_PORT || 8770;

// 启动服务器
const startServer = async () => {
  server.listen(PORT, () => {
    console.log(`[ZZCoder Server] 启动成功`);
    console.log(`- HTTP: http://localhost:${PORT}`);
    console.log(`- WebSocket: ws://localhost:${PORT}`);
    console.log(`- 健康检查: http://localhost:${PORT}/health`);
  });
  
  // 处理信号
  process.on('SIGINT', () => {
    console.log('\n[ZZCoder Server] 收到 SIGINT，正在关闭...');
    wss.close(() => {
      server.close(() => {
        console.log('[ZZCoder Server] 已关闭');
        process.exit(0);
      });
    });
  });
  
  process.on('SIGTERM', () => {
    console.log('\n[ZZCoder Server] 收到 SIGTERM，正在关闭...');
    wss.close(() => {
      server.close(() => {
        console.log('[ZZCoder Server] 已关闭');
        process.exit(0);
      });
    });
  });
};

// 启动
startServer();

// 导出以供测试
export { app, server, wss, sessionManager, nodeManager, taskManager, authManager };
