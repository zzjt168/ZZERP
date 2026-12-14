/**
 * 会话管理器
 * =================================
 * 职责：
 * - 会话创建和销毁
 * - 多端消息同步
 * - 历史消息恢复
 * - 在线状态管理
 */

import { v4 as uuidv4 } from 'uuid';

export function createSessionManager(websocketManager) {
  // 会话存储
  const sessions = new Map();
  
  // 设备映射 (deviceId -> sessionId)
  const deviceSessions = new Map();
  
  // 会话历史 (sessionId -> { messages: [], timestamp: number })
  const sessionHistory = new Map();
  
  // 最大历史记录数
  const MAX_HISTORY = 1000;
  
  /**
   * 创建新会话
   * @param {string} nodeId - 节点 ID
   * @param {string} deviceId - 设备 ID
   * @param {string} deviceName - 设备名称
   * @returns {object} 会话对象
   */
  function createSession(nodeId, deviceId, deviceName = 'Unknown') {
    const sessionId = uuidv4();
    const createdAt = Date.now();
    
    const session = {
      id: sessionId,
      nodeId,
      deviceId,
      deviceName,
      createdAt,
      lastActive: createdAt,
      status: 'connected',
      messages: []
    };
    
    sessions.set(sessionId, session);
    deviceSessions.set(deviceId, sessionId);
    
    // 初始化历史记录
    sessionHistory.set(sessionId, {
      messages: [],
      timestamp: createdAt
    });
    
    console.log(`[Session] 创建新会话: ${sessionId}`);
    console.log(`  - 节点: ${nodeId}`);
    console.log(`  - 设备: ${deviceId} (${deviceName})`);
    
    return session;
  }
  
  /**
   * 断开会话
   * @param {string} sessionId - 会话 ID
   */
  function disconnectSession(sessionId) {
    const session = sessions.get(sessionId);
    if (session) {
      session.status = 'disconnected';
      session.lastActive = Date.now();
      sessions.set(sessionId, session);
      
      console.log(`[Session] 断开会话: ${sessionId}`);
    }
  }
  
  /**
   * 重新连接会话
   * @param {string} sessionId - 会话 ID
   * @param {string} deviceId - 设备 ID
   */
  function reconnectSession(sessionId, deviceId) {
    const session = sessions.get(sessionId);
    if (session) {
      session.deviceId = deviceId;
      session.status = 'connected';
      session.lastActive = Date.now();
      sessions.set(sessionId, session);
      
      console.log(`[Session] 重连会话: ${sessionId}`);
    }
  }
  
  /**
   * 获取会话
   * @param {string} sessionId - 会话 ID
   * @returns {object|null}
   */
  function getSession(sessionId) {
    return sessions.get(sessionId) || null;
  }
  
  /**
   * 通过设备 ID 获取会话
   * @param {string} deviceId - 设备 ID
   * @returns {object|null}
   */
  function getSessionByDevice(deviceId) {
    const sessionId = deviceSessions.get(deviceId);
    return sessionId ? sessions.get(sessionId) : null;
  }
  
  /**
   * 获取所有会话
   * @returns {Array}
   */
  function getAllSessions() {
    return Array.from(sessions.values());
  }
  
  /**
   * 添加消息到会话
   * @param {string} sessionId - 会话 ID
   * @param {object} message - 消息对象
   */
  function addMessage(sessionId, message) {
    const history = sessionHistory.get(sessionId);
    if (!history) return;
    
    // 添加消息
    history.messages.push({
      ...message,
      timestamp: Date.now()
    });
    
    // 限制历史记录数量
    if (history.messages.length > MAX_HISTORY) {
      history.messages = history.messages.slice(-MAX_HISTORY);
    }
    
    // 更新时间戳
    history.timestamp = Date.now();
    sessionHistory.set(sessionId, history);
  }
  
  /**
   * 获取会话历史
   * @param {string} sessionId - 会话 ID
   * @param {number} limit - 限制数量
   * @returns {Array}
   */
  function getHistory(sessionId, limit = 100) {
    const history = sessionHistory.get(sessionId);
    if (!history) return [];
    
    return history.messages.slice(-limit).reverse();
  }
  
  /**
   * 获取在线节点
   * @returns {Array}
   */
  function getOnlineNodes() {
    const nodes = new Set();
    sessions.forEach(session => {
      if (session.status === 'connected') {
        nodes.add(session.nodeId);
      }
    });
    return Array.from(nodes);
  }
  
  /**
   * 发送消息到会话
   * @param {string} sessionId - 会话 ID
   * @param {object} message - 消息对象
   */
  function sendMessage(sessionId, message) {
    const session = sessions.get(sessionId);
    if (!session) {
      console.error(`[Session] 会话不存在: ${sessionId}`);
      return false;
    }
    
    // 添加到历史
    addMessage(sessionId, message);
    
    // 发送到 WebSocket
    websocketManager.sendMessageToSession(sessionId, message);
    
    return true;
  }
  
  /**
   * 广播消息
   * @param {string} excludeSessionId - 排除的会话 ID
   * @param {object} message - 消息对象
   */
  function broadcastMessage(excludeSessionId, message) {
    sessions.forEach((session, sessionId) => {
      if (sessionId !== excludeSessionId && session.status === 'connected') {
        sendMessage(sessionId, message);
      }
    });
  }
  
  /**
   * 更新会话活跃时间
   * @param {string} sessionId - 会话 ID
   */
  function updateActivity(sessionId) {
    const session = sessions.get(sessionId);
    if (session) {
      session.lastActive = Date.now();
      sessions.set(sessionId, session);
    }
  }
  
  /**
   * 清理过期会话
   * @param {number} maxInactivityMs - 最大不活跃时间 (毫秒)
   */
  function cleanupInactiveSessions(maxInactivityMs = 3600000) {
    const now = Date.now();
    sessions.forEach((session, sessionId) => {
      if (now - session.lastActive > maxInactivityMs) {
        disconnectSession(sessionId);
        console.log(`[Session] 清理过期会话: ${sessionId}`);
      }
    });
  }
  
  // 定期清理过期会话 (每5分钟)
  setInterval(() => {
    cleanupInactiveSessions(3600000); // 1小时
  }, 300000);
  
  return {
    createSession,
    disconnectSession,
    reconnectSession,
    getSession,
    getSessionByDevice,
    getAllSessions,
    addMessage,
    getHistory,
    getOnlineNodes,
    sendMessage,
    broadcastMessage,
    updateActivity,
    cleanupInactiveSessions
  };
}
