// 发消息前压缩图片：长边 ≤1600、JPEG 0.82（手机原图常 3-8MB，慢网很难传）。GIF 原样发（压缩会丢动画）。

export const MAX_EDGE = 1600;
export const MAX_BYTES = 6 * 1024 * 1024;

/** 等比缩到长边不超过 max；不放大 */
export function fitSize(w, h, max = MAX_EDGE) {
  if (!w || !h) return { w: 0, h: 0 };
  const k = Math.min(1, max / Math.max(w, h));
  return { w: Math.max(1, Math.round(w * k)), h: Math.max(1, Math.round(h * k)) };
}

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const fr = new FileReader();
    fr.onload = () => resolve(String(fr.result || ''));
    fr.onerror = () => reject(new Error('读取图片失败'));
    fr.readAsDataURL(file);
  });
}

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const im = new Image();
    im.onload = () => resolve(im);
    im.onerror = () => reject(new Error('图片无法打开'));
    im.src = src;
  });
}

/** File → { data_b64, preview(dataURL) }；超大且压不动时抛错 */
export async function fileToPayload(file) {
  if (!file || !/^image\//.test(file.type || '')) throw new Error('只能发图片');
  const raw = await readAsDataUrl(file);
  let out = raw;
  if (file.type !== 'image/gif') {
    try {
      const im = await loadImage(raw);
      const { w, h } = fitSize(im.naturalWidth, im.naturalHeight);
      const cv = document.createElement('canvas');
      cv.width = w;
      cv.height = h;
      const ctx = cv.getContext('2d');
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(im, 0, 0, w, h);
      const jpg = cv.toDataURL('image/jpeg', 0.82);
      if (jpg.length < raw.length || im.naturalWidth > MAX_EDGE || im.naturalHeight > MAX_EDGE) out = jpg;
    } catch (_) {
      out = raw;
    }
  }
  const b64 = out.slice(out.indexOf(',') + 1);
  if ((b64.length * 3) / 4 > MAX_BYTES) throw new Error('图片太大，请换一张小一点的');
  return { data_b64: b64, preview: out };
}
