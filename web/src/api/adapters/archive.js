// 档案类（仓库 / 结算账户 / 物流商 / 费用科目 / 收入科目 / 业务员）的配置 + 纯函数适配层（无依赖，可 node --test）。
// 后端：`/api/erp/archives/{kind}`（zezong/archive_store.py，存 erp_settings）；业务员单独走 `/api/erp/salespeople`。
// 列表 / 表单都由 ARCHIVE_KINDS 的 fields 驱动：一份配置同时决定列、表单项、校验、导出。
import { asObj, objList, toNum as num, toStr as str } from '../../utils/safe.js';
import { matchKeyword } from '../../utils/tableSort.js';

const STATUS = [
  { value: '启用', label: '启用' },
  { value: '停用', label: '停用' },
];
const DIRECTION = [
  { value: '借方', label: '借方' },
  { value: '贷方', label: '贷方' },
];

const f = (prop, label, o = {}) => ({ prop, label, type: 'text', list: true, form: true, ...o });

const base = (o) => ({
  writePerm: 'erp.archives.write',
  listApi: `/api/erp/archives/${o.key}`,
  saveApi: `/api/erp/archives/${o.key}`,
  deleteApi: `/api/erp/archives/${o.key}/delete`,
  tableKey: `archive-${o.key}`,
  addText: `新增${o.title.replace(/档案$/, '')}`,
  nameLabel: `${o.title.replace(/档案$/, '')}名称`,
  group: '档案',
  ...o,
});

export const ARCHIVE_KINDS = {
  warehouse: base({
    key: 'warehouse',
    menuId: 'a_wh',
    title: '仓库档案',
    listPath: '/archives/warehouse',
    routeName: 'ArchiveWarehouse',
    fields: [
      f('code', '仓库编号', { width: 110 }),
      f('name', '仓库名称', { required: true, width: 180, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('contact', '联系人', { width: 110 }),
      f('phone', '电话', { width: 140, card: 'sub' }),
      f('address', '地址', { width: 220, span: 2 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  settle: base({
    key: 'settle',
    menuId: 'a_settle',
    title: '结算账户',
    listPath: '/archives/settle',
    routeName: 'ArchiveSettle',
    addText: '新增结算账户',
    nameLabel: '账户名称',
    fields: [
      f('code', '账户编号', { width: 130 }),
      f('name', '账户名称', { required: true, width: 180, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('opening', '期初余额', { type: 'money', width: 130, align: 'right', card: 'sub' }),
      f('balance', '当前余额', { type: 'money', width: 130, align: 'right', form: false, card: 'sub' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
    ],
    totals: ['opening', 'balance'],
  }),
  logistics: base({
    key: 'logistics',
    menuId: 'a_logistics',
    title: '物流商档案',
    listPath: '/archives/logistics',
    routeName: 'ArchiveLogistics',
    nameLabel: '物流商名称',
    fields: [
      f('code', '编号', { width: 110 }),
      f('name', '物流商名称', { required: true, width: 200, card: 'title' }),
      f('platform', '对接平台', { width: 140, card: 'sub' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
    ],
  }),
  expense: base({
    key: 'expense',
    menuId: 'a_expense',
    title: '费用科目',
    listPath: '/archives/expense',
    routeName: 'ArchiveExpense',
    addText: '新增费用科目',
    nameLabel: '科目名称',
    tree: true,
    fields: [
      f('code', '科目编码', { width: 120, card: 'sub' }),
      f('name', '科目名称', { required: true, width: 220, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('direction', '方向', { type: 'select', options: DIRECTION, width: 90 }),
      f('parent_code', '上级科目编码', { width: 130 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
    ],
  }),
  income: base({
    key: 'income',
    menuId: 'a_income',
    title: '收入科目',
    listPath: '/archives/income',
    routeName: 'ArchiveIncome',
    addText: '新增收入科目',
    nameLabel: '科目名称',
    tree: true,
    fields: [
      f('code', '科目编码', { width: 120, card: 'sub' }),
      f('name', '科目名称', { required: true, width: 220, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('direction', '方向', { type: 'select', options: DIRECTION, width: 90 }),
      f('parent_code', '上级科目编码', { width: 130 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
    ],
  }),
  salesperson: base({
    key: 'salesperson',
    menuId: 'salesperson',
    title: '业务员',
    listPath: '/archives/salesperson',
    routeName: 'ArchiveSalesperson',
    writePerm: 'erp.operators',
    listApi: '/api/erp/salespeople',
    saveApi: '/api/erp/salespeople',
    deleteApi: '/api/erp/salespeople/delete',
    addText: '新增业务员',
    nameLabel: '业务员姓名',
    fields: [
      f('code', '业务员编号', { width: 120 }),
      f('name', '业务员姓名', { required: true, width: 140, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('phone', '电话', { width: 140, card: 'sub' }),
      f('email', '邮箱', { width: 180 }),
      f('join_date', '入职日期', { type: 'date', width: 116 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
};

export const archiveKind = (k) => ARCHIVE_KINDS[k] || ARCHIVE_KINDS.warehouse;

/** 后端行 → 前端行：每个 field 取同名字段（money 转数字，其余转字符串），带上 id / depth / 是否停用 */
export function normalizeArchiveRow(raw, kind) {
  const K = archiveKind(kind);
  const r = asObj(raw);
  const out = { id: r.id == null ? '' : str(r.id), depth: Math.max(0, Math.floor(num(r.depth))), disabled: str(r.status) === '停用' };
  for (const fld of K.fields) {
    out[fld.prop] = fld.type === 'money' ? num(r[fld.prop]) : str(r[fld.prop]);
  }
  if (!out.status && K.fields.some((x) => x.prop === 'status')) out.status = '启用';
  return out;
}

export const normalizeArchiveRows = (rows, kind) => objList(rows).map((r) => normalizeArchiveRow(r, kind));

export const STATUS_FILTER_OPTIONS = [
  { value: '启用', label: '启用' },
  { value: '停用', label: '停用' },
];

/** 关键字（编号 / 名称 / 助记码 / 联系人 / 电话 / 地址…全部文本列）+ 状态 */
export function filterArchives(rows, kind, { q = '', status = '' } = {}) {
  const K = archiveKind(kind);
  const textProps = K.fields.filter((x) => x.type !== 'money').map((x) => x.prop);
  return (rows || []).filter((r) => matchKeyword(r, q, textProps) && (!status || r.status === status));
}

export function summarizeArchives(rows, kind) {
  const K = archiveKind(kind);
  const out = { count: (rows || []).length };
  for (const p of K.totals || []) out[p] = Math.round((rows || []).reduce((s, r) => s + num(r[p]), 0) * 100) / 100;
  return out;
}

export function blankArchive(kind) {
  const K = archiveKind(kind);
  const out = { id: '' };
  for (const fld of K.fields) out[fld.prop] = fld.type === 'money' ? 0 : fld.prop === 'status' ? '启用' : fld.prop === 'direction' ? (kind === 'expense' ? '借方' : '贷方') : '';
  return out;
}

/** 同名（忽略大小写 / 首尾空格）的另一条；仓库 / 账户名重复会让开单下拉分不清，前端先挡 */
export function findSameArchiveName(rows, name, selfId = '') {
  const n = str(name).trim().toLowerCase();
  if (!n) return null;
  return (rows || []).find((r) => r.name.trim().toLowerCase() === n && str(r.id) !== str(selfId)) || null;
}

export function validateArchive(form, kind, rows) {
  const K = archiveKind(kind);
  const errors = {};
  for (const fld of K.fields) {
    if (fld.form === false) continue;
    if (fld.required && !str(form[fld.prop]).trim()) errors[fld.prop] = `请填写${fld.label}`;
  }
  if (!errors.name) {
    const dup = findSameArchiveName(rows, form.name, form.id);
    if (dup) errors.name = `已有同名${K.title.replace(/档案$/, '')}「${dup.name}」，请直接编辑它`;
  }
  const phone = str(form.phone).trim();
  if (phone && K.fields.some((x) => x.prop === 'phone') && !/^[0-9+\-()\s#,;、/]{3,40}$/.test(phone)) errors.phone = '电话只能含数字、+ - ( ) 空格';
  const email = str(form.email).trim();
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errors.email = '邮箱格式不对';
  const messages = Object.values(errors);
  return { ok: messages.length === 0, errors, messages };
}

/** 表单 → 后端入参：只发表单项（money 转数字、文本去首尾空格）；有 id 走更新。只读列（如当前余额）不发 */
export function toArchivePayload(form, kind) {
  const K = archiveKind(kind);
  const out = {};
  for (const fld of K.fields) {
    if (fld.form === false) continue;
    out[fld.prop] = fld.type === 'money' ? num(form[fld.prop]) : str(form[fld.prop]).trim();
  }
  if (form.id) out.id = form.id;
  return out;
}

export const archiveSnapshot = (form, kind) => JSON.stringify(toArchivePayload(form, kind));
