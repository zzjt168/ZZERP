/**
 * 消息路由
 * =================================
 * 功能：
 * - 发送消息
 * - 接收消息
 * - 消息广播
 * - 消息历史
 */

import { Router } from 'express';

const router = Router();

// 从服务器获取会话管理器（需要在 index.js 中注入）
let sessionManager = null;

// 注入会话管理器
export function setSessionManager(manager) {
  sessionManager = manager;
}

// 发送消息
router.post('/send', (req, res) => {
  const { sessionId, message } = req.body;
  
  if (!sessionId || !message) {
    return res.status(400).json({
      success: false,
      message: 'sessionId 和 message 为必填项'
    });
  }
  
  const success = sessionManager?.sendMessage(sessionId, message);
  
  if (success) {
    res.json({
      success: true,
      message: '消息已发送'
    });
  } else {
    res.status(404).json({
      success: false,
      message: '会话不存在'
    });
  }
});

// 广播消息
router.post('/broadcast', (req, res) => {
  const { excludeSessionId, message } = req.body;
  
  if (!message) {
    return res.status(400).json({
      success: false,
      message: 'message 为必填项'
    });
  }
  
  const count = sessionManager?.broadcastMessage(excludeSessionId, message);
  
  res.json({
    success: true,
    count: count || 0,
    message: `已广播给 ${count || 0} 个会话`
  });
});

// 获取会话消息历史
router.get('/history/:sessionId', (req, res) => {
  const { sessionId } = req.params;
  const { limit = 100 } = req.query;
  
  const history = sessionManager?.getHistory(sessionId, parseInt(limit));
  
  res.json({
    success: true,
    data: history || []
  });
});

export default router;
