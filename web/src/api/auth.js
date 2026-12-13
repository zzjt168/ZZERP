import http, { TOKEN_KEY } from './http';

export const fetchLoginChoices = () => http.get('/api/users', { silent: true });
export const login = (user, password) => http.post('/api/login', { user, password }, { silent: true });
/** 自助改密：旧密码错 403、连错限速 429 都由表单自己提示（silent） */
export const changePassword = (oldPassword, newPassword) =>
  http.post('/api/auth/change-password', { old_password: oldPassword, new_password: newPassword }, { silent: true });

const EARLY_ME_MAX_AGE = 20000;

/** 取走 index.html 里提前发出的 /api/me 结果（只用一次；token 已变 / 过期 / 失败返回 null，调用方走正常请求） */
export async function takeEarlyMe() {
  const e = typeof window !== 'undefined' ? window.__zzEarlyMe : null;
  if (!e) return null;
  window.__zzEarlyMe = null;
  if (Date.now() - e.at > EARLY_ME_MAX_AGE || e.token !== localStorage.getItem(TOKEN_KEY)) return null;
  const j = await e.p;
  return j && j.ok ? j : null;
}

export const fetchMe = async () => (await takeEarlyMe()) || http.get('/api/me', { silent: true, timeout: 10000 });
