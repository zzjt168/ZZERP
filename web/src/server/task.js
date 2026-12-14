/**
 * 任务管理器
 * =================================
 * 职责：
 * - 任务创建和分配
 * - 任务状态跟踪
 * - 任务暂停/恢复/取消
 * - 任务结果返回
 * - 任务日志记录
 */

import { v4 as uuidv4 } from 'uuid';

// 任务状态枚举
const TaskStatus = {
  PENDING: 'pending',
  RUNNING: 'running',
  PAUSED: 'paused',
  COMPLETED: 'completed',
  FAILED: 'failed',
  CANCELLED: 'cancelled'
};

// 任务优先级枚举
const TaskPriority = {
  LOW: 0,
  NORMAL: 1,
  HIGH: 2,
  URGENT: 3
};

export function createTaskManager() {
  // 任务存储
  const tasks = new Map();
  
  // 任务日志
  const taskLogs = new Map();
  
  /**
   * 创建任务
   * @param {object} params - 任务参数
   * @returns {object} 任务对象
   */
  function createTask(params) {
    const taskId = uuidv4();
    const createdAt = Date.now();
    
    const task = {
      taskId,
      title: params.title || '未命名任务',
      description: params.description || '',
      status: TaskStatus.PENDING,
      priority: params.priority || TaskPriority.NORMAL,
      projectId: params.projectId || 'default',
      createdById: params.createdById || 'system',
      assignedTo: params.assignedTo || null,
      workdir: params.workdir || '',
      command: params.command || '',
      result: null,
      stdout: '',
      stderr: '',
      exitCode: null,
      duration: null,
      createdAt,
      updatedAt: createdAt,
      startedAt: null,
      completedAt: null
    };
    
    tasks.set(taskId, task);
    
    // 记录创建日志
    addTaskLog(taskId, 'info', `任务创建: ${task.title}`);
    
    console.log(`[Task] 创建任务: ${taskId}`);
    console.log(`  - 标题: ${task.title}`);
    console.log(`  - 状态: ${task.status}`);
    console.log(`  - 优先级: ${task.priority}`);
    
    return task;
  }
  
  /**
   * 获取任务
   * @param {string} taskId - 任务 ID
   * @returns {object|null}
   */
  function getTask(taskId) {
    return tasks.get(taskId) || null;
  }
  
  /**
   * 更新任务
   * @param {string} taskId - 任务 ID
   * @param {object} updates - 更新内容
   * @returns {object|null}
   */
  function updateTask(taskId, updates) {
    const task = tasks.get(taskId);
    if (!task) return null;
    
    const oldStatus = task.status;
    const now = Date.now();
    
    // 特殊处理状态更新
    if (updates.status === TaskStatus.RUNNING && oldStatus !== TaskStatus.RUNNING) {
      task.startedAt = now;
    }
    
    if (updates.status === TaskStatus.COMPLETED || 
        updates.status === TaskStatus.FAILED || 
        updates.status === TaskStatus.CANCELLED) {
      task.completedAt = now;
      if (task.startedAt) {
        task.duration = task.completedAt - task.startedAt;
      }
    }
    
    // 合并更新
    Object.assign(task, updates, { updatedAt: now });
    tasks.set(taskId, task);
    
    // 记录日志
    if (updates.status && updates.status !== oldStatus) {
      addTaskLog(taskId, 'info', `状态变更: ${oldStatus} -> ${updates.status}`);
    }
    
    return task;
  }
  
  /**
   * 删除任务
   * @param {string} taskId - 任务 ID
   * @returns {boolean}
   */
  function deleteTask(taskId) {
    return tasks.delete(taskId);
  }
  
  /**
   * 获取任务列表
   * @param {object} options - 查询选项
   * @returns {Array}
   */
  function getTaskList(options = {}) {
    const { 
      status, 
      projectId, 
      assignedTo, 
      limit = 100, 
      offset = 0,
      sortBy = 'createdAt',
      sortOrder = 'desc'
    } = options;
    
    let result = Array.from(tasks.values());
    
    // 过滤
    if (status) {
      result = result.filter(task => task.status === status);
    }
    if (projectId) {
      result = result.filter(task => task.projectId === projectId);
    }
    if (assignedTo) {
      result = result.filter(task => task.assignedTo === assignedTo);
    }
    
    // 排序
    result.sort((a, b) => {
      let comparison = 0;
      if (sortBy === 'createdAt') {
        comparison = a.createdAt - b.createdAt;
      } else if (sortBy === 'priority') {
        comparison = a.priority - b.priority;
      } else {
        comparison = a.updatedAt - b.updatedAt;
      }
      return sortOrder === 'desc' ? -comparison : comparison;
    });
    
    // 分页
    return result.slice(offset, offset + limit);
  }
  
  /**
   * 添加任务日志
   * @param {string} taskId - 任务 ID
   * @param {string} logType - 日志类型: info/warning/error/success
   * @param {string} message - 日志消息
   * @returns {object}
   */
  function addTaskLog(taskId, logType, message) {
    const logId = uuidv4();
    const createdAt = Date.now();
    
    const log = {
      logId,
      taskId,
      logType,
      message,
      createdAt
    };
    
    if (!taskLogs.has(taskId)) {
      taskLogs.set(taskId, []);
    }
    taskLogs.get(taskId).push(log);
    
    return log;
  }
  
  /**
   * 获取任务日志
   * @param {string} taskId - 任务 ID
   * @param {number} limit - 限制数量
   * @returns {Array}
   */
  function getTaskLogs(taskId, limit = 100) {
    const logs = taskLogs.get(taskId) || [];
    return logs.slice(-limit).reverse();
  }
  
  /**
   * 暂停任务
   * @param {string} taskId - 任务 ID
   * @returns {object|null}
   */
  function pauseTask(taskId) {
    const task = tasks.get(taskId);
    if (!task || task.status !== TaskStatus.RUNNING) {
      return null;
    }
    
    return updateTask(taskId, { status: TaskStatus.PAUSED });
  }
  
  /**
   * 恢复任务
   * @param {string} taskId - 任务 ID
   * @returns {object|null}
   */
  function resumeTask(taskId) {
    const task = tasks.get(taskId);
    if (!task || task.status !== TaskStatus.PAUSED) {
      return null;
    }
    
    return updateTask(taskId, { status: TaskStatus.RUNNING });
  }
  
  /**
   * 取消任务
   * @param {string} taskId - 任务 ID
   * @returns {object|null}
   */
  function cancelTask(taskId) {
    const task = tasks.get(taskId);
    if (!task || ![
      TaskStatus.PENDING,
      TaskStatus.RUNNING,
      TaskStatus.PAUSED
    ].includes(task.status)) {
      return null;
    }
    
    return updateTask(taskId, { 
      status: TaskStatus.CANCELLED,
      result: 'cancelled'
    });
  }
  
  /**
   * 完成任务
   * @param {string} taskId - 任务 ID
   * @param {object} result - 任务结果
   * @returns {object|null}
   */
  function completeTask(taskId, result) {
    const task = tasks.get(taskId);
    if (!task || task.status !== TaskStatus.RUNNING) {
      return null;
    }
    
    return updateTask(taskId, { 
      status: TaskStatus.COMPLETED,
      ...result
    });
  }
  
  /**
   * 失败任务
   * @param {string} taskId - 任务 ID
   * @param {string} error - 错误信息
   * @returns {object|null}
   */
  function failTask(taskId, error) {
    const task = tasks.get(taskId);
    if (!task || ![
      TaskStatus.PENDING,
      TaskStatus.RUNNING,
      TaskStatus.PAUSED
    ].includes(task.status)) {
      return null;
    }
    
    return updateTask(taskId, { 
      status: TaskStatus.FAILED,
      result: 'error',
      stderr: error
    });
  }
  
  /**
   * 获取用户任务统计
   * @param {string} userId - 用户 ID
   * @returns {object}
   */
  function getUserStats(userId) {
    const userTasks = Array.from(tasks.values()).filter(
      task => task.createdById === userId
    );
    
    const stats = {
      total: userTasks.length,
      pending: 0,
      running: 0,
      paused: 0,
      completed: 0,
      failed: 0,
      cancelled: 0
    };
    
    userTasks.forEach(task => {
      if (stats.hasOwnProperty(task.status)) {
        stats[task.status]++;
      }
    });
    
    return stats;
  }
  
  return {
    createTask,
    getTask,
    updateTask,
    deleteTask,
    getTaskList,
    addTaskLog,
    getTaskLogs,
    pauseTask,
    resumeTask,
    cancelTask,
    completeTask,
    failTask,
    getUserStats,
    TaskStatus,
    TaskPriority
  };
}
