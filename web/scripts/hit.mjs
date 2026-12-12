// 触控热区量测：按钮视觉 ≈28，::after 伪元素把可点区外扩到 ≥ --tap-min(40)。
// hitBox(locator) → { vis:{w,h}, hit:{w,h}, probeOk }：vis 是元素盒，hit = 盒 + ::after 外扩，
// probeOk = 热区上沿内 1px 处 elementFromPoint 仍落在该元素上（没被别的元素盖住；元素要在视口内）。
export async function hitBox(loc) {
  return loc.evaluate((el) => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el, '::after');
    const n = (v) => parseFloat(v) || 0;
    const on = cs.content !== 'none' && cs.position === 'absolute';
    const ec = getComputedStyle(el);
    // ::after 的定位块是 padding 盒，相对边框盒再少外扩一个边框宽
    const e0 = on
      ? { t: -n(cs.top) - n(ec.borderTopWidth), b: -n(cs.bottom) - n(ec.borderBottomWidth), l: -n(cs.left) - n(ec.borderLeftWidth), r: -n(cs.right) - n(ec.borderRightWidth) }
      : { t: 0, b: 0, l: 0, r: 0 };
    const e = { t: Math.max(0, e0.t), b: Math.max(0, e0.b), l: Math.max(0, e0.l), r: Math.max(0, e0.r) };
    const at = (x, y) => {
      const top = document.elementFromPoint(x, y);
      return !!top && (top === el || el.contains(top));
    };
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    return {
      vis: { w: r.width, h: r.height },
      hit: { w: r.width + e.l + e.r, h: r.height + e.t + e.b },
      probeOk: at(cx, r.top - e.t + 1) && at(cx, r.bottom + e.b - 1) && at(r.left - e.l + 1, cy) && at(r.right + e.r - 1, cy),
    };
  });
}
export const fmt = (b) => `视觉 ${b.vis.w.toFixed(0)}×${b.vis.h.toFixed(0)} 热区 ${b.hit.w.toFixed(0)}×${b.hit.h.toFixed(0)}`;
/** 视觉高 26–30（≈28），热区 ≥ 40×40，且热区边缘点击仍命中本元素 */
export const hitOk = (b, { minW = 40 } = {}) => b.vis.h >= 26 && b.vis.h <= 30 && b.hit.h >= 40 && b.hit.w >= minW && b.probeOk;
