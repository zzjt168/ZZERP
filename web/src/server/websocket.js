/**
 * WebSocket 管理器
 * =================================
 * 职责：
 * - WebSocket 连接管理
 * - 消息路由
 * - 发送消息
 */

export function createWebSocketManager(wss) {
  // 连接存储 (connectionId -> { socket, sessionId, nodeId })
  const connections = new Map();

  // 连接 ID 自增序号（ws v8 没有 upgradeReq，不能再从 URL 里取）
  let connectionSeq = 0;
  
  // 管理器引用
  let managers = {};
  
  /**
   * 设置管理器
   * @param {object} managersObj - 管理器对象
   */
  function setManagers(managersObj) {
    managers = managersObj;
  }
  
  /**
   * 处理新连接
   * @param {object} socket - WebSocket 连接
   * @param {string} nodeId - 节点 ID
   * @param {string} sessionId - 会话 ID
   */
  function handleConnection(socket, nodeId, sessionId) {
    // ws v8 已移除 socket.upgradeReq：连接 ID 由服务端自增生成，nodeId / sessionId 走 URL query
    const connectionId = `conn-${++connectionSeq}-${Date.now().toString(36)}`;

    // 注册节点
    if (nodeId) {
      managers.node?.registerNode(nodeId);
      managers.node?.updateNodeStatus(nodeId, 'online');
    }

    // 创建或恢复会话：只有带 nodeId 的连接才建会话（纯前端连 WS 不该污染会话列表）
    let session = null;
    if (sessionId) {
      session = managers.session?.getSession(sessionId);
      if (session) {
        managers.session?.reconnectSession(sessionId, connectionId);
      } else {
        session = managers.session?.createSession(nodeId, connectionId);
      }
    } else if (nodeId) {
      session = managers.session?.createSession(nodeId, connectionId);
    }

    // 存储连接
    connections.set(connectionId, {
      socket,
      sessionId: session ? session.id : null,
      nodeId: nodeId || null,
      createdAt: Date.now()
    });
    
    console.log(`[WebSocket] 新连接: ${connectionId}`);
    console.log(`  - 节点: ${nodeId || '（匿名）'}`);
    console.log(`  - 会话: ${session ? session.id : '（未建会话）'}`);
    
    // 监听消息
    socket.on('message', (data) => {
      handleMessage(connectionId, data);
    });
    
    // 监听关闭
    socket.on('close', () => {
      handleClose(connectionId);
    });
    
    // 监听错误
    socket.on('error', (error) => {
      console.error(`[WebSocket] 连接错误: ${connectionId}`, error);
      handleClose(connectionId);
    });
    
    // 发送欢迎消息
    sendMessageToConnection(connectionId, {
      type: 'welcome',
      timestamp: Date.now(),
      content: {
        connectionId,
        sessionId: session ? session.id : null,
        nodeId: nodeId || null
      }
    });
    
    return session;
  }
  
  /**
   * 处理消息
   * @param {string} connectionId - 连接 ID
   * @param {Buffer|string} data - 消息数据
   */
  function handleMessage(connectionId, data) {
    let message;
    try {
      message = JSON.parse(data.toString());
    } catch (e) {
      console.error(`[WebSocket] 消息解析失败: ${connectionId}`, e);
      return;
    }
    
    // 根据消息类型路由
    switch (message.type) {
      case 'heartbeat':
        handleHeartbeat(connectionId, message);
        break;
      case 'command':
        handleCommand(connectionId, message);
        break;
      case 'task_create':
        handleTaskCreate(connectionId, message);
        break;
      case 'task_update':
        handleTaskUpdate(connectionId, message);
        break;
      case 'auth':
        handleAuth(connectionId, message);
        break;
      default:
        console.log(`[WebSocket] 未知消息类型: ${message.type}`, message);
    }
  }
  
  /**
   * 处理心跳
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 心跳消息
   */
  function handleHeartbeat(connectionId, message) {
    const conn = connections.get(connectionId);
    if (!conn) return;
    
    // 更新节点心跳
    if (conn.nodeId) {
      managers.node?.handleHeartbeat(conn.nodeId, message.content);
    }
    
    // 更新会话活跃时间
    if (conn.sessionId) {
      managers.session?.updateActivity(conn.sessionId);
    }
    
    // 发送心跳响应
    sendMessageToConnection(connectionId, {
      type: 'heartbeat',
      timestamp: Date.now(),
      content: { status: 'ok' }
    });
  }
  
  /**
   * 处理命令
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 命令消息
   */
  function handleCommand(connectionId, message) {
    const conn = connections.get(connectionId);
    if (!conn) return;
    
    // 记录消息到会话历史
    if (conn.sessionId) {
      managers.session?.addMessage(conn.sessionId, {
        type: 'command',
        from: conn.nodeId || connectionId,
        to: 'server',
        content: message.content
      });
    }
    
    // 转发到其他设备
    if (conn.sessionId) {
      managers.session?.broadcastMessage(conn.sessionId, {
        type: 'command',
        sessionId: conn.sessionId,
        from: conn.nodeId || connectionId,
        to: 'all',
        content: message.content
      });
    }
    
    // 执行命令 (实际应该转发给 OpenCode/OpenChamber)
    console.log(`[Command] 执行命令:`, message.content);
  }
  
  /**
   * 处理任务创建
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 任务创建消息
   */
  function handleTaskCreate(connectionId, message) {
    const task = managers.task?.createTask(message.content);
    
    // 广播任务创建
    if (task) {
      managers.session?.broadcastMessage(null, {
        type: 'task_create',
        content: task
      });
    }
  }
  
  /**
   * 处理任务更新
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 任务更新消息
   */
  function handleTaskUpdate(connectionId, message) {
    const { taskId, updates } = message.content;
    const task = managers.task?.updateTask(taskId, updates);
    
    if (task) {
      // 广播任务更新
      managers.session?.broadcastMessage(null, {
        type: 'task_update',
        content: task
      });
    }
  }
  
  /**
   * 处理认证
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 认证消息
   */
  function handleAuth(connectionId, message) {
    const { token } = message.content;
    const user = managers.auth?.verifyToken(token);
    
    if (user) {
      sendMessageToConnection(connectionId, {
        type: 'auth_success',
        timestamp: Date.now(),
        content: { user }
      });
    } else {
      sendMessageToConnection(connectionId, {
        type: 'auth_failed',
        timestamp: Date.now(),
        content: { reason: 'Invalid token' }
      });
    }
  }
  
  /**
   * 处理连接关闭
   * @param {string} connectionId - 连接 ID
   */
  function handleClose(connectionId) {
    const conn = connections.get(connectionId);
    if (!conn) return;
    
    // 更新节点状态
    if (conn.nodeId) {
      managers.node?.updateNodeStatus(conn.nodeId, 'offline');
    }
    
    // 断开会话
    if (conn.sessionId) {
      managers.session?.disconnectSession(conn.sessionId);
    }
    
    connections.delete(connectionId);
    console.log(`[WebSocket] 连接关闭: ${connectionId}`);
  }
  
  /**
   * 发送消息到连接
   * @param {string} connectionId - 连接 ID
   * @param {object} message - 消息对象
   * @returns {boolean}
   */
  function sendMessageToConnection(connectionId, message) {
    const conn = connections.get(connectionId);
    if (!conn || !conn.socket || conn.socket.readyState !== 1) { // 1 = OPEN
      return false;
    }
    
    try {
      conn.socket.send(JSON.stringify(message));
      return true;
    } catch (e) {
      console.error(`[WebSocket] 发送消息失败: ${connectionId}`, e);
      return false;
    }
  }
  
  /**
   * 发送消息到会话
   * @param {string} sessionId - 会话 ID
   * @param {object} message - 消息对象
   * @returns {boolean}
   */
  function sendMessageToSession(sessionId, message) {
    let sent = false;
    connections.forEach((conn, connectionId) => {
      if (conn.sessionId === sessionId && conn.socket?.readyState === 1) {
        sent = sendMessageToConnection(connectionId, message) || sent;
      }
    });
    return sent;
  }
  
  /**
   * 广播消息
   * @param {string} excludeSessionId - 排除的会话 ID
   * @param {object} message - 消息对象
   * @returns {number} 发送数量
   */
  function broadcastMessage(excludeSessionId, message) {
    let count = 0;
    connections.forEach((conn, connectionId) => {
      if (conn.sessionId !== excludeSessionId && conn.socket?.readyState === 1) {
        if (sendMessageToConnection(connectionId, message)) {
          count++;
        }
      }
    });
    return count;
  }
  
  /**
   * 关闭所有连接
   */
  function closeAllConnections() {
    connections.forEach((conn) => {
      if (conn.socket) {
        conn.socket.close();
      }
    });
    connections.clear();
  }
  
  return {
    handleConnection,
    handleMessage,
    setManagers,
    sendMessageToConnection,
    sendMessageToSession,
    broadcastMessage,
    closeAllConnections
  };
}
