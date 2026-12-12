import axios from 'axios';

export const TOKEN_KEY = 'zezong_token';
export const USER_KEY = 'zezong_user';

const http = axios.create({ baseURL: '/', timeout: 30000 });

let onUnauthorized = null;
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

http.interceptors.request.use((cfg) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) cfg.headers['X-Zezong-Token'] = token;
  return cfg;
});

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const status = err.response && err.response.status;
    const data = err.response && err.response.data;
    const isLogin = err.config && err.config.url === '/api/login';
    if (status === 401 && !isLogin && onUnauthorized) onUnauthorized();
    const e = new Error((data && data.error) || err.message || '请求失败');
    e.status = status;
    return Promise.reject(e);
  },
);

export default http;
