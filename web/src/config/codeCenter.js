// 编程中心（ZZCoder 工作台 / OpenChamber）的两条地址：
//   1) 工作台 UI 走 ZZCoder 自带前端（本页原生渲染），调后端 API → CODE_CENTER_API
//   2) 「OpenChamber」页签仍用 iframe 嵌入外部 Web UI → CODE_CENTER_URL
//
// 默认都走同域反代，iframe 与 API 与 ERP 同源，天然没有跨域/登录态问题：
//   nginx:  location /code/        → OpenChamber :3000
//           location /zzcoder-api/ → ZZCoder   :8770（只去掉前缀，客户端自己带 /api 前缀）
// 开发态由 vite.config.js 的 proxy 顶替（/zzcoder-api → 127.0.0.1:8770）。
//
// 构建期覆盖：VITE_CODE_CENTER_URL / VITE_ZZCODER_API
// 手机联调：页面里「地址」按钮临时改写，只存本机 localStorage，不写仓库。
const env = (import.meta && import.meta.env) || {};

export const CODE_CENTER_URL = env.VITE_CODE_CENTER_URL || '/code/';
export const CODE_CENTER_API = env.VITE_ZZCODER_API || '/zzcoder-api';

// 是否在页面内显示可手动改写地址的入口（默认开，方便施工期调试；稳定后可关）
export const CODE_CENTER_ALLOW_EDIT = env.VITE_CODE_CENTER_ALLOW_EDIT !== '0';

// 本机覆盖 key：UI 地址 / API 地址分开存
const LS_KEY = 'zz:code-center-url';
const LS_API_KEY = 'zz:coder-api';

/** 生效的 API 基址：本机覆盖优先，其次构建期配置，最后同域反代 */
export function resolveCoderApi(defaultBase, saved) {
  const s = String(saved || '').trim();
  const base = s || String(defaultBase || '').trim() || '/zzcoder-api';
  return base.replace(/\/+$/, '');
}

/** 拼 API 路径：/zzcoder-api + /session/list → /zzcoder-api/session/list */
export function joinCoderApi(base, path) {
  const b = String(base || '').replace(/\/+$/, '');
  const p = String(path || '');
  return `${b}/${p.replace(/^\/+/, '')}`;
}

/**
 * 由 API 基址推 WebSocket 地址（服务端 WS 与 HTTP 同端口）。
 * 同域相对基址 → 按当前页面协议补全；绝对地址 → http→ws / https→wss。
 */
export function wsUrlFromApi(apiBase, loc) {
  const base = String(apiBase || '').replace(/\/+$/, '');
  const location = loc || {};
  if (!/^https?:\/\//i.test(base)) {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = location.host || 'localhost';
    return `${proto}//${host}${base}/ws`;
  }
  return base.replace(/^http/i, 'ws') + '/ws';
}

/** 读取当前生效的 OpenChamber 地址 */
export function getCodeCenterUrl() {
  try {
    const saved = localStorage.getItem(LS_KEY);
    if (saved) return saved;
  } catch (_) { /* 无痕模式等场景忽略 */ }
  return CODE_CENTER_URL;
}

/** 保存本机覆盖地址；传空串恢复默认 */
export function setCodeCenterUrl(url) {
  try {
    const v = (url || '').trim();
    if (v) localStorage.setItem(LS_KEY, v);
    else localStorage.removeItem(LS_KEY);
  } catch (_) { /* 忽略存储失败 */ }
}

/** 读取当前生效的 API 基址 */
export function getCoderApi() {
  try {
    return resolveCoderApi(CODE_CENTER_API, localStorage.getItem(LS_API_KEY));
  } catch (_) {
    return resolveCoderApi(CODE_CENTER_API, '');
  }
}

/** 保存本机覆盖 API 基址；传空串恢复默认 */
export function setCoderApi(url) {
  try {
    const v = (url || '').trim();
    if (v) localStorage.setItem(LS_API_KEY, v);
    else localStorage.removeItem(LS_API_KEY);
  } catch (_) { /* 忽略存储失败 */ }
}
