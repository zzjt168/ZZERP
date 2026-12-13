import http, { TOKEN_KEY } from './http';
import { downloadHref, viewHref } from '@/utils/sealDownload';
import { normalizeRecent, normalizeSeals, toStampPayload } from './adapters/seal';

function unwrap(j) {
  if (!j || j.ok === false) throw new Error((j && j.error) || '请求失败');
  return j;
}

export const readAsBase64 = (file) =>
  new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(new Error('读取文件失败'));
    r.readAsDataURL(file);
  });

export async function fetchSeals() {
  return normalizeSeals(unwrap(await http.get('/api/seals')));
}

/** 缩略图 <img> 不能带请求头，用 ?token=（后端同样认） */
export const sealImgUrl = (id) => `/api/seal-preview?id=${encodeURIComponent(id)}&token=${encodeURIComponent(localStorage.getItem(TOKEN_KEY) || '')}`;

export async function previewDoc(filename, dataB64) {
  const j = unwrap(await http.post('/api/doc-preview', { filename, data_b64: dataB64, page: 'last' }));
  return `data:${j.mime || 'image/png'};base64,${j.preview_b64}`;
}

export async function stamp(args) {
  const j = unwrap(await http.post('/api/stamp', toStampPayload(args), { timeout: 120000 }));
  return { name: String(j.name || ''), downloadUrl: String(j.download_url || ''), placed: Number(j.placed) || 0 };
}

export async function fetchRecent() {
  return normalizeRecent(unwrap(await http.get('/api/recent', { silent: true })));
}

export async function deleteStamped(name) {
  unwrap(await http.post('/api/stamp-delete', { name }));
}

export async function matteMark(dataB64, kind) {
  const j = unwrap(await http.post('/api/mark-matte', { data_b64: dataB64, kind }));
  return { previewB64: String(j.preview_b64 || ''), needsMatting: !!j.needs_matting };
}

export async function saveMark(dataB64, kind, name) {
  unwrap(await http.post('/api/mark-save', { data_b64: dataB64, kind, name }));
}

/** 下载需要登录态：用 token 参数 */
export const downloadUrl = (url, inline = false) => `${url}${url.includes('?') ? '&' : '?'}token=${encodeURIComponent(localStorage.getItem(TOKEN_KEY) || '')}${inline ? '&inline=1' : ''}`;

const curToken = () => localStorage.getItem(TOKEN_KEY) || '';
const curUa = () => (typeof navigator !== 'undefined' ? navigator.userAgent : '');

/** 「下载」链接：带 token；微信内自动改页内打开（长按保存） */
export const sealDownloadHref = (url) => downloadHref({ baseUrl: url, token: curToken(), ua: curUa() });
/** 「查看」链接：页内打开，图片长按可存相册 */
export const sealViewHref = (url) => viewHref({ baseUrl: url, token: curToken() });
