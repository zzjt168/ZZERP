// 沟通（今日汇报 + 同事私信）的纯函数：合并消息、时间分隔、预览与发送校验。无 DOM 依赖，node --test 覆盖。

export const MAX_TEXT = 4000;
export const MAX_IMAGES = 6;

/** 'YYYY-MM-DD HH:MM:SS'（后端按北京时间写）→ Date；解析失败返回 null */
export function parseAt(at) {
  const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?/.exec(String(at || ''));
  if (!m) return null;
  return new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0));
}

const p2 = (n) => String(n).padStart(2, '0');
const dayKey = (d) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;

/** 今天 → 14:05；昨天 → 昨天 14:05；今年 → 12-01 14:05；更早带年份 */
export function fmtChatTime(at, now = new Date()) {
  const d = parseAt(at);
  if (!d) return '';
  const hm = `${p2(d.getHours())}:${p2(d.getMinutes())}`;
  if (dayKey(d) === dayKey(now)) return hm;
  const y = new Date(now);
  y.setDate(y.getDate() - 1);
  if (dayKey(d) === dayKey(y)) return `昨天 ${hm}`;
  const md = `${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
  return d.getFullYear() === now.getFullYear() ? `${md} ${hm}` : `${d.getFullYear()}-${md} ${hm}`;
}

/** 会话列表右侧的时间：今天只显示时分，其余只显示日期 */
export function fmtListTime(at, now = new Date()) {
  const d = parseAt(at);
  if (!d) return '';
  if (dayKey(d) === dayKey(now)) return `${p2(d.getHours())}:${p2(d.getMinutes())}`;
  const y = new Date(now);
  y.setDate(y.getDate() - 1);
  if (dayKey(d) === dayKey(y)) return '昨天';
  return `${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
}

/** 按 id 去重合并并升序；同 id 以后来的为准 */
export function mergeMessages(list, incoming) {
  const map = new Map();
  for (const m of list || []) map.set(m.id, m);
  for (const m of incoming || []) map.set(m.id, m);
  return [...map.values()].sort((a, b) => a.id - b.id);
}

export function lastId(list) {
  return (list || []).reduce((mx, m) => (m.id > mx ? m.id : mx), 0);
}

/** 给每条消息标 showTime（与上一条相隔 ≥5 分钟、或第一条）和 showName（别人发的、且与上一条不同人时才显示名字） */
export function decorate(list, { gapMin = 5, names = false } = {}) {
  let prevAt = null;
  let prevSender = null;
  return (list || []).map((m) => {
    const t = parseAt(m.at);
    const showTime = !prevAt || !t || (t - prevAt) / 60000 >= gapMin;
    const showName = names && !m.mine && (showTime || prevSender !== m.sender);
    prevAt = t || prevAt;
    prevSender = m.sender;
    return { ...m, showTime, showName };
  });
}

export function avatarChar(name) {
  const s = String(name || '').trim();
  return s ? Array.from(s)[0] : '?';
}

/** 发送前校验；返回错误文案，通过返回 '' */
export function validateOutgoing(text, imageCount) {
  const t = String(text || '').trim();
  if (!t && !imageCount) return '请写点内容或附一张图';
  if (t.length > MAX_TEXT) return `内容太长（最多 ${MAX_TEXT} 字）`;
  if (imageCount > MAX_IMAGES) return `一次最多 ${MAX_IMAGES} 张图`;
  return '';
}

/** 日期条：'2026-12-13' 加减 n 天 */
export function shiftDate(day, n) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(day || ''));
  if (!m) return day;
  const d = new Date(+m[1], +m[2] - 1, +m[3] + n);
  return dayKey(d);
}

export function dayLabel(day, today) {
  if (day === today) return '今天';
  if (day === shiftDate(today, -1)) return '昨天';
  return String(day).slice(5);
}
