/**
 * 节点管理器
 * =================================
 * 职责：
 * - 节点注册
 * - 在线检测
 * - 心跳机制
 * - 健康检查
 */

export function createNodeManager() {
  // 节点存储
  const nodes = new Map();
  
  /**
   * 注册节点
   * @param {string} nodeId - 节点 ID
   * @param {object} info - 节点信息
   * @returns {object} 节点对象
   */
  function registerNode(nodeId, info = {}) {
    const node = {
      nodeId,
      nodeName: info.nodeName || `Node-${nodeId}`,
      platform: info.platform || 'unknown',
      cpu: info.cpu || 'unknown',
      memory: info.memory || 'unknown',
      location: info.location || 'unknown',
      status: 'offline',
      lastHeartbeat: null,
      createdAt: Date.now(),
      updatedAt: Date.now()
    };
    
    nodes.set(nodeId, node);
    
    console.log(`[Node] 注册节点: ${nodeId}`);
    console.log(`  - 名称: ${node.nodeName}`);
    console.log(`  - 平台: ${node.platform}`);
    console.log(`  - 位置: ${node.location}`);
    
    return node;
  }
  
  /**
   * 更新节点状态
   * @param {string} nodeId - 节点 ID
   * @param {string} status - 状态: online/offline
   */
  function updateNodeStatus(nodeId, status) {
    const node = nodes.get(nodeId);
    if (node) {
      node.status = status;
      node.updatedAt = Date.now();
      nodes.set(nodeId, node);
      console.log(`[Node] 更新节点状态: ${nodeId} -> ${status}`);
    }
  }
  
  /**
   * 处理心跳
   * @param {string} nodeId - 节点 ID
   * @param {object} data - 心跳数据
   * @returns {boolean} 是否成功
   */
  function handleHeartbeat(nodeId, data = {}) {
    const node = nodes.get(nodeId);
    if (!node) {
      console.error(`[Node] 节点不存在: ${nodeId}`);
      return false;
    }
    
    node.lastHeartbeat = Date.now();
    node.updatedAt = Date.now();
    node.status = 'online';
    
    // 更新额外信息
    if (data.cpu) node.cpu = data.cpu;
    if (data.memory) node.memory = data.memory;
    if (data.platform) node.platform = data.platform;
    
    nodes.set(nodeId, node);
    
    return true;
  }
  
  /**
   * 获取节点
   * @param {string} nodeId - 节点 ID
   * @returns {object|null}
   */
  function getNode(nodeId) {
    return nodes.get(nodeId) || null;
  }
  
  /**
   * 获取所有节点
   * @returns {Array}
   */
  function getAllNodes() {
    return Array.from(nodes.values());
  }
  
  /**
   * 获取在线节点
   * @returns {Array}
   */
  function getOnlineNodes() {
    const onlineNodes = [];
    nodes.forEach(node => {
      if (node.status === 'online' && Date.now() - (node.lastHeartbeat || 0) < 60000) {
        onlineNodes.push(node);
      }
    });
    return onlineNodes;
  }
  
  /**
   * 删除节点
   * @param {string} nodeId - 节点 ID
   * @returns {boolean}
   */
  function deleteNode(nodeId) {
    return nodes.delete(nodeId);
  }
  
  /**
   * 检查节点是否在线
   * @param {string} nodeId - 节点 ID
   * @param {number} timeout - 超时时间 (毫秒)
   * @returns {boolean}
   */
  function isNodeOnline(nodeId, timeout = 60000) {
    const node = nodes.get(nodeId);
    if (!node) return false;
    if (node.status !== 'online') return false;
    
    const now = Date.now();
    return (now - (node.lastHeartbeat || 0)) < timeout;
  }
  
  /**
   * 获取节点健康状态
   * @param {string} nodeId - 节点 ID
   * @returns {object}
   */
  function getNodeHealth(nodeId) {
    const node = nodes.get(nodeId);
    if (!node) {
      return {
        nodeId,
        online: false,
        reason: '节点不存在'
      };
    }
    
    const isOnline = isNodeOnline(nodeId);
    return {
      nodeId,
      online: isOnline,
      status: node.status,
      lastHeartbeat: node.lastHeartbeat,
      platform: node.platform,
      cpu: node.cpu,
      memory: node.memory,
      location: node.location,
      createdAt: node.createdAt,
      updatedAt: node.updatedAt
    };
  }
  
  /**
   * 清理离线节点
   * @param {number} maxOfflineMs - 最大离线时间 (毫秒)
   * @returns {number} 清理数量
   */
  function cleanupOfflineNodes(maxOfflineMs = 3600000) {
    const now = Date.now();
    let count = 0;
    
    nodes.forEach((node, nodeId) => {
      if (node.status === 'offline' || 
          (node.status === 'online' && (now - (node.lastHeartbeat || 0)) > maxOfflineMs)) {
        deleteNode(nodeId);
        count++;
        console.log(`[Node] 清理离线节点: ${nodeId}`);
      }
    });
    
    return count;
  }
  
  // 定期清理离线节点 (每10分钟)
  setInterval(() => {
    cleanupOfflineNodes(600000); // 10分钟
  }, 600000);
  
  return {
    registerNode,
    updateNodeStatus,
    handleHeartbeat,
    getNode,
    getAllNodes,
    getOnlineNodes,
    deleteNode,
    isNodeOnline,
    getNodeHealth,
    cleanupOfflineNodes
  };
}
