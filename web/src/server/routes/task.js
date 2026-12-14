/**
 * 任务路由
 * =================================
 * 功能：
 * - 任务创建/查询
 * - 任务状态跟踪
 * - 任务暂停/恢复/取消
 * - 任务日志管理
 */

import { Router } from 'express';

const router = Router();

// 从服务器获取任务管理器（需要在 index.js 中注入）
let taskManager = null;

// 注入任务管理器
export function setTaskManager(manager) {
  taskManager = manager;
}

// 创建任务
router.post('/', (req, res) => {
  const { title, description, projectId, createdById, assignedTo, workdir, command, priority } = req.body;
  
  const task = taskManager?.createTask({
    title,
    description,
    projectId,
    createdById,
    assignedTo,
    workdir,
    command,
    priority
  });
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(500).json({
      success: false,
      message: '任务创建失败'
    });
  }
});

// 获取任务列表
router.get('/', (req, res) => {
  const { status, projectId, assignedTo, limit = 100, offset = 0, sortBy = 'createdAt', sortOrder = 'desc' } = req.query;
  
  const taskList = taskManager?.getTaskList({
    status,
    projectId,
    assignedTo,
    limit: parseInt(limit),
    offset: parseInt(offset),
    sortBy,
    sortOrder
  });
  
  res.json({
    success: true,
    data: taskList || []
  });
});

// 获取单个任务
router.get('/:taskId', (req, res) => {
  const { taskId } = req.params;
  
  const task = taskManager?.getTask(taskId);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(404).json({
      success: false,
      message: '任务不存在'
    });
  }
});

// 更新任务
router.put('/:taskId', (req, res) => {
  const { taskId } = req.params;
  const updates = req.body;
  
  const task = taskManager?.updateTask(taskId, updates);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(404).json({
      success: false,
      message: '任务不存在'
    });
  }
});

// 删除任务
router.delete('/:taskId', (req, res) => {
  const { taskId } = req.params;
  
  const success = taskManager?.deleteTask(taskId);
  
  if (success) {
    res.json({
      success: true,
      message: '任务已删除'
    });
  } else {
    res.status(404).json({
      success: false,
      message: '任务不存在'
    });
  }
});

// 暂停任务
router.post('/:taskId/pause', (req, res) => {
  const { taskId } = req.params;
  
  const task = taskManager?.pauseTask(taskId);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(400).json({
      success: false,
      message: '任务无法暂停（可能不是运行中状态）'
    });
  }
});

// 恢复任务
router.post('/:taskId/resume', (req, res) => {
  const { taskId } = req.params;
  
  const task = taskManager?.resumeTask(taskId);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(400).json({
      success: false,
      message: '任务无法恢复（可能不是暂停状态）'
    });
  }
});

// 取消任务
router.post('/:taskId/cancel', (req, res) => {
  const { taskId } = req.params;
  
  const task = taskManager?.cancelTask(taskId);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(400).json({
      success: false,
      message: '任务无法取消（可能已完成或已取消）'
    });
  }
});

// 完成任务
router.post('/:taskId/complete', (req, res) => {
  const { taskId } = req.params;
  const { result } = req.body;
  
  const task = taskManager?.completeTask(taskId, result);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(400).json({
      success: false,
      message: '任务无法完成（可能不是运行中状态）'
    });
  }
});

// 任务失败
router.post('/:taskId/fail', (req, res) => {
  const { taskId } = req.params;
  const { error } = req.body;
  
  const task = taskManager?.failTask(taskId, error);
  
  if (task) {
    res.json({
      success: true,
      data: task
    });
  } else {
    res.status(400).json({
      success: false,
      message: '任务无法标记为失败（可能不是可失败状态）'
    });
  }
});

// 获取任务日志
router.get('/:taskId/logs', (req, res) => {
  const { taskId } = req.params;
  const { limit = 100 } = req.query;
  
  const logs = taskManager?.getTaskLogs(taskId, parseInt(limit));
  
  res.json({
    success: true,
    data: logs || []
  });
});

export default router;
