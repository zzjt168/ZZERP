/**
 * 认证管理器
 * =================================
 * 职责：
 * - 用户登录/登出
 * - Token 生成和验证
 * - 权限验证
 * - 审计日志
 */

import { v4 as uuidv4 } from 'uuid';

// 模拟用户数据库
const users = [
  {
    id: 'admin',
    username: 'admin',
    password: 'admin123', // 示例密码，实际应加密
    name: '管理员',
    role: 'admin',
    permissions: ['*'],
    createdAt: Date.now()
  },
  {
    id: 'user1',
    username: 'user1',
    password: 'user123',
    name: '用户1',
    role: 'developer',
    permissions: [
      'task:create',
      'task:read',
      'task:update',
      'node:connect',
      'model:use',
      'file:read',
      'file:write',
      'git:commit'
    ],
    createdAt: Date.now()
  }
];

// Token 存储
const tokens = new Map();

// 审计日志
const auditLogs = [];

export function createAuthManager() {
  /**
   * 登录
   * @param {string} username - 用户名
   * @param {string} password - 密码
   * @returns {object|null} 用户对象和 Token
   */
  function login(username, password) {
    const user = users.find(u => u.username === username && u.password === password);
    if (!user) {
      return null;
    }
    
    // 生成 Token
    const token = uuidv4();
    const expiresAt = Date.now() + 86400000; // 24小时
    
    tokens.set(token, {
      userId: user.id,
      username: user.username,
      role: user.role,
      permissions: user.permissions,
      createdAt: Date.now(),
      expiresAt
    });
    
    console.log(`[Auth] 用户登录: ${username} (Token: ${token})`);
    
    return {
      user: {
        id: user.id,
        username: user.username,
        name: user.name,
        role: user.role,
        permissions: user.permissions
      },
      token,
      expiresIn: 86400
    };
  }
  
  /**
   * 登出
   * @param {string} token - Token
   * @returns {boolean}
   */
  function logout(token) {
    if (tokens.has(token)) {
      tokens.delete(token);
      console.log(`[Auth] 用户登出 (Token: ${token})`);
      return true;
    }
    return false;
  }
  
  /**
   * 验证 Token
   * @param {string} token - Token
   * @returns {object|null} 用户信息
   */
  function verifyToken(token) {
    const tokenData = tokens.get(token);
    if (!tokenData) return null;
    
    if (Date.now() > tokenData.expiresAt) {
      tokens.delete(token);
      return null;
    }
    
    return {
      userId: tokenData.userId,
      username: tokenData.username,
      role: tokenData.role,
      permissions: tokenData.permissions
    };
  }
  
  /**
   * 验证权限
   * @param {string} token - Token
   * @param {string} permission - 权限名称
   * @returns {boolean}
   */
  function hasPermission(token, permission) {
    const user = verifyToken(token);
    if (!user) return false;
    
    // 管理员拥有所有权限
    if (user.role === 'admin') return true;
    
    return user.permissions.includes(permission) || 
           user.permissions.includes('*');
  }
  
  /**
   * 添加审计日志
   * @param {string} userId - 用户 ID
   * @param {string} action - 动作
   * @param {object} details - 详情
   * @returns {object}
   */
  function addAuditLog(userId, action, details = {}) {
    const logId = uuidv4();
    const timestamp = Date.now();
    
    const log = {
      logId,
      userId,
      action,
      details,
      timestamp
    };
    
    auditLogs.push(log);
    
    // 限制日志数量
    if (auditLogs.length > 10000) {
      auditLogs.splice(0, auditLogs.length - 10000);
    }
    
    return log;
  }
  
  /**
   * 获取审计日志
   * @param {object} options - 查询选项
   * @returns {Array}
   */
  function getAuditLogs(options = {}) {
    const { limit = 100, offset = 0, userId, action } = options;
    
    let logs = [...auditLogs];
    
    if (userId) {
      logs = logs.filter(log => log.userId === userId);
    }
    if (action) {
      logs = logs.filter(log => log.action === action);
    }
    
    // 按时间倒序
    logs.sort((a, b) => b.timestamp - a.timestamp);
    
    return logs.slice(offset, offset + limit);
  }
  
  /**
   * 检查是否是高风险操作
   * @param {string} action - 动作
   * @returns {boolean}
   */
  function isHighRiskAction(action) {
    const highRiskActions = [
      'system:deploy',
      'database:delete',
      'database:truncate',
      'file:delete_all',
      'node:disconnect',
      'task:cancel_all'
    ];
    
    return highRiskActions.includes(action);
  }
  
  return {
    login,
    logout,
    verifyToken,
    hasPermission,
    addAuditLog,
    getAuditLogs,
    isHighRiskAction
  };
}
