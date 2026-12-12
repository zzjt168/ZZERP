// 列表卡片模型：把「列配置 + 行数据」变成卡片要展示的内容（纯函数，可 node --test）。
// 触控卡片只放 1 个标题 + 2 个副字段 + 1 个状态 Tag；其余列只在宽屏表格里出现。

/** 卡片上最多展示的关键字段数（标题 + 副字段） */
export const CARD_FIELD_MAX = 3;
export const NARROW_QUERY = '(max-width: 1023.98px)';
export const WIDE_QUERY = '(min-width: 1024px)';
/** 手机竖屏：窄屏表格的操作列收成一个「操作」钮 + 底部面板（≥768 平板仍内联块状钮） */
export const PHONE_QUERY = '(max-width: 767.98px)';

/** 窄屏表格里操作列怎么出：宽屏 / 无操作列 → 'inline'（原样）；手机 → 'sheet'；平板 → 'sticky'（内联钮 + 右 sticky） */
export function opsMode({ wide, phone, hasOps }) {
  if (wide || !hasOps) return 'inline';
  return phone ? 'sheet' : 'sticky';
}

/** 手机「操作」钮列宽：8 + 44 钮 + 8（按钮 min-width 44，字 2 个 14px 约 52，留 72） */
export const OPS_SHEET_COL_WIDTH = 72;

/** 视口宽度 ≥1024 才算宽屏（表格）；其余一律卡片 */
export const isWideWidth = (width) => Number(width) >= 1024;

/** 窄屏列表形态：管家婆手机也是真表格，所以默认 table，用户可切 card（存本机） */
export const LIST_VIEWS = ['table', 'card'];
export const DEFAULT_LIST_VIEW = 'table';
export const LIST_VIEW_KEY = 'zz:list-view';

export const normalizeListView = (v) => (LIST_VIEWS.includes(v) ? v : DEFAULT_LIST_VIEW);

/** mode=auto：宽屏恒为表格；窄屏取用户选的形态（缺省表格）。table/card 强制 */
export function resolveMode(mode, wide, narrowView = DEFAULT_LIST_VIEW) {
  if (mode === 'table' || mode === 'card') return mode;
  return wide ? 'table' : normalizeListView(narrowView);
}

/**
 * 列 card 标记：'title' | 'sub'（缺省不上卡片）。
 * 返回 { title, subs }：第一个 title 为标题（没有则取第一个 sub），副字段补满到 CARD_FIELD_MAX。
 */
export function pickCardColumns(columns) {
  const cols = (columns || []).filter((c) => c && (c.card === 'title' || c.card === 'sub'));
  const title = cols.find((c) => c.card === 'title') || cols[0] || null;
  const subs = cols.filter((c) => c !== title && c.card === 'sub').slice(0, CARD_FIELD_MAX - (title ? 1 : 0));
  return { title, subs };
}

/** 单元格显示值：formatter(row) 优先，其次 row[prop]；空值用 — */
export function cellText(col, row) {
  if (!col) return '';
  const v = typeof col.formatter === 'function' ? col.formatter(row) : row[col.prop];
  return v == null || v === '' ? '—' : String(v);
}

export function buildCard(columns, row, { statusField, statusTone } = {}) {
  const { title, subs } = pickCardColumns(columns);
  const label = statusField ? row[statusField] : '';
  return {
    title: title ? cellText(title, row) : '',
    subs: subs.map((c) => ({
      key: c.prop,
      label: c.label,
      value: cellText(c, row),
      align: c.align || 'left',
    })),
    status: label ? { label: String(label), tone: (typeof statusTone === 'function' && statusTone(row)) || 'muted' } : null,
  };
}
