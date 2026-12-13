import http from './http';

export const fetchLoginChoices = () => http.get('/api/users', { silent: true });
export const login = (user, password) => http.post('/api/login', { user, password }, { silent: true });
/** 自助改密：旧密码错 403、连错限速 429 都由表单自己提示（silent） */
export const changePassword = (oldPassword, newPassword) =>
  http.post('/api/auth/change-password', { old_password: oldPassword, new_password: newPassword }, { silent: true });
export const fetchMe = () => http.get('/api/me', { silent: true, timeout: 10000 });
