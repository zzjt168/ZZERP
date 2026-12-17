/**
 * 认证路由
 * =================================
 * 功能：
 * - 用户登录/登出
 * - Token 生成/验证
 * - 权限检查
 */

import { Router } from 'express';

const router = Router();

// 模拟用户数据（实际应从数据库读取）
const users = [
  {
    id: 'admin',
    username: 'admin',
    password: 'admin123', // 开发环境示例，实际应加密存储
    role: 'admin',
    name: '管理员'
  }
];

// 登录接口
router.post('/login', (req, res) => {
  const { username, password } = req.body;
  
  const user = users.find(
    u => u.username === username && u.password === password
  );
  
  if (user) {
    // 生成 token (实际应使用 JWT)
    const token = `token_${user.id}_${Date.now()}`;
    
    res.json({
      success: true,
      data: {
        token,
        user: {
          id: user.id,
          username: user.username,
          name: user.name,
          role: user.role
        }
      }
    });
  } else {
    res.status(401).json({
      success: false,
      message: '用户名或密码错误'
    });
  }
});

// 验证 token
router.post('/verify', (req, res) => {
  const { token } = req.body;
  
  if (!token) {
    return res.json({ valid: false });
  }
  
  // 简单验证格式
  const isValid = token.startsWith('token_');
  
  res.json({ valid: isValid });
});

// 获取当前用户
router.get('/me', (req, res) => {
  const token = req.headers.authorization?.replace('Bearer ', '');
  
  if (!token) {
    return res.status(401).json({ message: '未授权' });
  }
  
  // 简单解析 token
  const userId = token.replace('token_', '').split('_')[0];
  const user = users.find(u => u.id === userId);
  
  if (user) {
    // 设置权限：管理员拥有所有权限，普通用户无额外权限
    const permissions = user.role === 'admin' ? ['*'] : [];
    
    res.json({
      success: true,
      data: {
        id: user.id,
        username: user.username,
        name: user.name,
        role: user.role,
        permissions: permissions
      }
    });
  } else {
    res.status(401).json({ message: 'Token 无效' });
  }
});

// 登出接口
router.post('/logout', (req, res) => {
  const token = req.headers.authorization?.replace('Bearer ', '');
  
  if (!token) {
    return res.status(401).json({ message: '未授权' });
  }
  
  // 实际应将 token 加入黑名单
  res.json({ success: true, message: '已登出' });
});

export default router;
