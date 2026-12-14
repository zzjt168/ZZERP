/**
 * 会话路由
 * =================================
 * 功能：
 * - 会话创建/断开
 * - 历史消息查询
 * - 在线状态管理
 */

import { Router } from 'express';

const router = Router();

// 从服务器获取会话管理器（需要在 index.js 中注入）
let sessionManager = null;

// 注入会话管理器
export function setSessionManager(manager) {
  sessionManager = manager;
}

// 创建会话
router.post('/connect', (req, res) => {
  const { nodeId, deviceId, deviceName } = req.body;
  
  if (!nodeId || !deviceId) {
    return res.status(400).json({
      success: false,
      message: 'nodeId 和 deviceId 为必填项'
    });
  }
  
  const session = sessionManager?.createSession(nodeId, deviceId, deviceName);
  
  if (session) {
    res.json({
      success: true,
      data: session
    });
  } else {
    res.status(500).json({
      success: false,
      message: '会话创建失败'
    });
  }
});

// 断开会话
router.post('/disconnect', (req, res) => {
  const { sessionId } = req.body;
  
  if (!sessionId) {
    return res.status(400).json({
      success: false,
      message: 'sessionId 为必填项'
    });
  }
  
  sessionManager?.disconnectSession(sessionId);
  
  res.json({
    success: true,
    message: '会话已断开'
  });
});

// 获取会话列表
router.get('/list', (req, res) => {
  const sessions = sessionManager?.getAllSessions();
  
  res.json({
    success: true,
    data: sessions || []
  });
});

// 获取会话历史
router.get('/history', (req, res) => {
  const { sessionId, limit = 100 } = req.query;
  
  if (!sessionId) {
    return res.status(400).json({
      success: false,
      message: 'sessionId 为必填项'
    });
  }
  
  const history = sessionManager?.getHistory(sessionId, parseInt(limit));
  
  res.json({
    success: true,
    data: history || []
  });
});

// 更新会话活跃时间
router.post('/activity', (req, res) => {
  const { sessionId } = req.body;
  
  if (!sessionId) {
    return res.status(400).json({
      success: false,
      message: 'sessionId 为必填项'
    });
  }
  
  sessionManager?.updateActivity(sessionId);
  
  res.json({
    success: true,
    message: '活跃时间已更新'
  });
});

// 获取在线节点
router.get('/online-nodes', (req, res) => {
  const nodes = sessionManager?.getOnlineNodes();
  
  res.json({
    success: true,
    data: nodes || []
  });
});

export default router;
