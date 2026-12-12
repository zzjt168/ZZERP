import axios from 'axios';
import { ElMessage } from 'element-plus';
import { globalLoading } from './loading';
import { backendError, describeError } from '@/utils/errors';

export const TOKEN_KEY = 'zezong_token';
export const USER_KEY = 'zezong_user';

const http = axios.create({ baseURL: '/', timeout: 30000 });

let onUnauthorized = null;
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

/**
 * 请求级开关（axios config 自定义字段）：
 *   silent        出错不弹统一错误提示（调用方自己处理，如登录页、探测类请求）
 *   silentLoading 不计入全局顶部 loading（下拉联想等自带局部 loading 的请求）
 */
http.interceptors.request.use((cfg) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) cfg.headers['X-Zezong-Token'] = token;
  if (!cfg.silentLoading) {
    cfg.__tracked = true;
    globalLoading.start();
  }
  return cfg;
});

const untrack = (cfg) => {
  if (cfg && cfg.__tracked) {
    cfg.__tracked = false;
    globalLoading.end();
  }
};

http.interceptors.response.use(
  (res) => {
    untrack(res.config);
    return res.data;
  },
  (err) => {
    untrack(err.config);
    const isLogin = err.config && err.config.url === '/api/login';
    const described = describeError(err);
    const { kind, status } = described;
    // 登录接口的 401 是“账号/密码不对”，不是“会话过期”
    const message = isLogin && status === 401 ? backendError(err.response.data) || '账号或密码错误' : described.message;
    const silent = !!(err.config && err.config.silent);
    if (status === 401 && !isLogin && onUnauthorized) onUnauthorized();
    // HTTP 层错误统一在这里弹一次；e.handled 让页面 catch 里的 notifyError 不再重复弹
    const toast = !silent && !(isLogin && status === 401);
    if (toast) ElMessage.error({ message, grouping: true });
    const e = new Error(message);
    e.status = status;
    e.kind = kind;
    e.handled = toast;
    return Promise.reject(e);
  },
);

export default http;
