import http, { TOKEN_KEY } from './http';

// 沟通：今日汇报频道 + 同事私信。后端 zezong/work_chat.py（泽众自己的 SQLite，不碰管家婆）。

export const fetchContacts = () => http.get('/api/chat/contacts', { silentLoading: true, silent: true });
export const fetchUnread = () => http.get('/api/chat/unread', { silentLoading: true, silent: true });

export const fetchReports = (params = {}) => http.get('/api/chat/reports', { params, silentLoading: true, silent: true });
export const postReport = (body) => http.post('/api/chat/report', body);

export const fetchDm = (params) => http.get('/api/chat/dm', { params, silentLoading: true, silent: true });
export const sendDm = (body) => http.post('/api/chat/dm', body);

/** <img> 带不了请求头，用 ?token=（后端同样校验会话与可见范围） */
export function chatImgSrc(url) {
  const t = localStorage.getItem(TOKEN_KEY) || '';
  return t ? `${url}${url.includes('?') ? '&' : '?'}token=${encodeURIComponent(t)}` : url;
}
