// 摄像头扫码的纯逻辑（可 node --test）：能力检测、识别结果挑选。

export const SCAN_FORMATS = ['ean_13', 'ean_8', 'upc_a', 'upc_e', 'code_128', 'code_39', 'qr_code'];
export const SCAN_INTERVAL_MS = 250;

/** 能不能开摄像头扫码：要 BarcodeDetector + getUserMedia + 安全上下文（https / localhost） */
export function cameraSupport(win, nav, loc) {
  const secure = (win && win.isSecureContext) || (loc && ['localhost', '127.0.0.1', '[::1]'].includes(loc.hostname));
  if (!secure) return { ok: false, reason: '摄像头扫码需要 https 访问（线上域名可用），当前地址请改用扫码枪或手输' };
  if (!nav || !nav.mediaDevices || typeof nav.mediaDevices.getUserMedia !== 'function') return { ok: false, reason: '这个浏览器不能调用摄像头，请改用扫码枪或手输' };
  if (!win || typeof win.BarcodeDetector !== 'function') return { ok: false, reason: '这个浏览器不支持摄像头识别条码（需较新的 Chrome / Safari），请改用扫码枪或手输' };
  return { ok: true, reason: '' };
}

/** detect() 结果里取第一个非空条码文本 */
export function pickCode(results) {
  for (const r of Array.isArray(results) ? results : []) {
    const v = String((r && r.rawValue) || '').trim();
    if (v) return v;
  }
  return '';
}
