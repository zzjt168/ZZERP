const pad = (n) => String(n).padStart(2, '0');

export function fmtDate(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** 单据创建时间展示：取 created_at / doc_date，T 换空格并截到秒 */
export function fmtDocCreatedAt(d) {
  const raw = String((d && (d.created_at || d.doc_date)) || '').trim();
  if (!raw) return '—';
  return raw.replace('T', ' ').slice(0, 19);
}

/**
 * 日期快捷筛选起止（与旧 gjp_web.js getSaDateRange 一致）。
 * all/未知返回 null；now 可注入便于测试。
 */
export function getDateRange(range, now = new Date()) {
  if (!range || range === 'all') return null;
  if (range === 'today') {
    const s = fmtDate(now);
    return { from: s, to: s };
  }
  if (range === 'yesterday') {
    const d = new Date(now);
    d.setDate(d.getDate() - 1);
    const s = fmtDate(d);
    return { from: s, to: s };
  }
  if (range === 'last_7_days') {
    const d = new Date(now);
    d.setDate(d.getDate() - 6);
    return { from: fmtDate(d), to: fmtDate(now) };
  }
  if (range === 'this_week') {
    const day = now.getDay();
    const monday = new Date(now);
    monday.setDate(now.getDate() - (day === 0 ? 6 : day - 1));
    const sunday = new Date(monday);
    sunday.setDate(monday.getDate() + 6);
    return { from: fmtDate(monday), to: fmtDate(sunday) };
  }
  if (range === 'this_month') {
    return { from: fmtDate(new Date(now.getFullYear(), now.getMonth(), 1)), to: fmtDate(now) };
  }
  if (range === 'this_quarter') {
    const q = Math.floor(now.getMonth() / 3);
    return { from: fmtDate(new Date(now.getFullYear(), q * 3, 1)), to: fmtDate(now) };
  }
  if (range === 'this_year') {
    return { from: fmtDate(new Date(now.getFullYear(), 0, 1)), to: fmtDate(now) };
  }
  return null;
}
