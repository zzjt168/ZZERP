/**
 * 节点路由
 * =================================
 * 功能：
 * - 节点注册
 * - 在线状态检测
 * - 心跳处理
 * - 健康检查
 */

import { Router } from 'express';

const router = Router();

// 从服务器获取节点管理器（需要在 index.js 中注入）
let nodeManager = null;

// 注入节点管理器
export function setNodeManager(manager) {
  nodeManager = manager;
}

// 注册节点
router.post('/register', (req, res) => {
  const { nodeId, nodeName, platform, cpu, memory, location } = req.body;
  
  if (!nodeId) {
    return res.status(400).json({
      success: false,
      message: 'nodeId 为必填项'
    });
  }
  
  const node = nodeManager?.registerNode(nodeId, {
    nodeName,
    platform,
    cpu,
    memory,
    location
  });
  
  if (node) {
    res.json({
      success: true,
      data: node
    });
  } else {
    res.status(500).json({
      success: false,
      message: '节点注册失败'
    });
  }
});

// 获取节点状态
router.get('/status/:nodeId', (req, res) => {
  const { nodeId } = req.params;
  
  const node = nodeManager?.getNode(nodeId);
  
  if (node) {
    res.json({
      success: true,
      data: node
    });
  } else {
    res.status(404).json({
      success: false,
      message: '节点不存在'
    });
  }
});

// 更新节点状态
router.post('/status', (req, res) => {
  const { nodeId, status } = req.body;
  
  if (!nodeId || !status) {
    return res.status(400).json({
      success: false,
      message: 'nodeId 和 status 为必填项'
    });
  }
  
  nodeManager?.updateNodeStatus(nodeId, status);
  
  res.json({
    success: true,
    message: '节点状态已更新'
  });
});

// 发送心跳
router.post('/heartbeat', (req, res) => {
  const { nodeId, data = {} } = req.body;
  
  if (!nodeId) {
    return res.status(400).json({
      success: false,
      message: 'nodeId 为必填项'
    });
  }
  
  const success = nodeManager?.handleHeartbeat(nodeId, data);
  
  if (success) {
    res.json({
      success: true,
      message: '心跳已处理'
    });
  } else {
    res.status(404).json({
      success: false,
      message: '节点不存在'
    });
  }
});

// 获取节点列表
router.get('/list', (req, res) => {
  const nodes = nodeManager?.getAllNodes();
  
  res.json({
    success: true,
    data: nodes || []
  });
});

// 获取在线节点
router.get('/online', (req, res) => {
  const onlineNodes = nodeManager?.getOnlineNodes();
  
  res.json({
    success: true,
    data: onlineNodes || []
  });
});

// 获取节点健康状态
router.get('/health/:nodeId', (req, res) => {
  const { nodeId } = req.params;
  
  const health = nodeManager?.getNodeHealth(nodeId);
  
  res.json({
    success: true,
    data: health || { nodeId, online: false, reason: '节点不存在' }
  });
});

// 删除节点
router.delete('/:nodeId', (req, res) => {
  const { nodeId } = req.params;
  
  const success = nodeManager?.deleteNode(nodeId);
  
  if (success) {
    res.json({
      success: true,
      message: '节点已删除'
    });
  } else {
    res.status(404).json({
      success: false,
      message: '节点不存在'
    });
  }
});

export default router;
