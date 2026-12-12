// 多选弹窗（MultiSelectSheet）的纯逻辑：切换 / 全选 / 搜索 / 回显文案 / 记忆清洗。

/** 点一行：在 / 不在 selected 里互换；返回新数组（不改入参） */
export function togglePick(selected, value) {
  const list = Array.isArray(selected) ? selected : [];
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

/** 全选当前可见项（搜索后只选搜索结果），与已选并集 */
export function pickAll(selected, visible) {
  const set = new Set(Array.isArray(selected) ? selected : []);
  for (const o of visible || []) set.add(o.value);
  return [...set];
}

/** 搜索：label 含关键字（忽略大小写与首尾空白）；空关键字返回全部 */
export function filterOptions(options, keyword) {
  const k = String(keyword || '').trim().toLowerCase();
  const list = Array.isArray(options) ? options : [];
  return k ? list.filter((o) => String(o.label).toLowerCase().includes(k)) : list;
}

/** 触发按钮上的文案：未选「全部」；选 1 个直接显示名称；选多个「已选 N 个」 */
export function pickSummary(options, selected) {
  const list = Array.isArray(selected) ? selected : [];
  if (!list.length) return '全部';
  if (list.length === 1) {
    const o = (options || []).find((x) => x.value === list[0]);
    return o ? o.label : '已选 1 个';
  }
  return `已选 ${list.length} 个`;
}

/** 顶部回显标签：只给有选中的 picker；文案列出名称（过长截断为「…等 N 个」） */
export function buildPickerTags(pickers, picked, maxNames = 3) {
  const out = [];
  for (const p of pickers || []) {
    const sel = (picked || {})[p.key] || [];
    if (!sel.length) continue;
    const names = sel.map((v) => ((p.options || []).find((o) => o.value === v) || { label: String(v) }).label);
    const text = names.length > maxNames ? `${names.slice(0, maxNames).join('、')} 等 ${names.length} 个` : names.join('、');
    out.push({ key: p.key, label: p.label, text });
  }
  return out;
}

/** 从记忆恢复：只保留当前选项里还存在的值，去重 */
export function sanitizePicked(pickers, saved) {
  const out = {};
  for (const p of pickers || []) {
    const raw = saved && Array.isArray(saved[p.key]) ? saved[p.key] : [];
    const valid = new Set((p.options || []).map((o) => o.value));
    out[p.key] = [...new Set(raw.filter((v) => valid.has(v)))];
  }
  return out;
}
