// 盖章文件下载：微信内置浏览器 / iOS 对 attachment 支持不一，纯函数集中判断（可 node --test）。
// 后端 /api/download/<名>：默认 attachment；?inline=1 在页内打开（图片可长按存到相册，PDF 可点分享/存到文件）。

/** 微信 / 企业微信内置浏览器：attachment 往往被吞（点了没反应），要改走页内打开 */
export const isWeChat = (ua = '') => /MicroMessenger|wxwork/i.test(String(ua));

export const isIOS = (ua = '', maxTouchPoints = 0) => /iPhone|iPad|iPod/i.test(String(ua)) || (/Macintosh/i.test(String(ua)) && maxTouchPoints > 1);

/** 'image' | 'pdf' | 'other'，按文件扩展名 */
export function fileKind(name = '') {
  const ext = String(name).toLowerCase().split('.').pop();
  if (['png', 'jpg', 'jpeg', 'webp', 'bmp', 'gif', 'heic'].includes(ext)) return 'image';
  if (ext === 'pdf') return 'pdf';
  return 'other';
}

function withParams(url, params) {
  const sep = String(url).includes('?') ? '&' : '?';
  return `${url}${sep}${params}`;
}

/**
 * 「下载」按钮该指向哪：微信里直接页内打开（长按保存）；其它浏览器用 attachment。
 * baseUrl 是后端给的 download_url（已编码，不含 token）。
 */
export function downloadHref({ baseUrl, token = '', ua = '' }) {
  const t = token ? `token=${encodeURIComponent(token)}` : '';
  const withTok = t ? withParams(baseUrl, t) : String(baseUrl);
  return isWeChat(ua) ? withParams(withTok, 'inline=1') : withTok;
}

/** 「查看」：始终页内打开，供长按保存 / 分享 */
export function viewHref({ baseUrl, token = '' }) {
  const t = token ? `token=${encodeURIComponent(token)}` : '';
  return withParams(t ? withParams(baseUrl, t) : String(baseUrl), 'inline=1');
}

/** 微信里 download 属性无效且可能吞点击，别加 */
export const useDownloadAttr = (ua = '') => !isWeChat(ua);

export function hintFor(ua = '', name = '') {
  if (isWeChat(ua)) return fileKind(name) === 'image' ? '微信里会在新页打开，长按图片选「保存图片」' : '微信里会在新页打开，点右上角「…」用浏览器打开后保存';
  return '';
}
