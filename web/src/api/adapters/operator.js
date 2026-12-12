// 操作员 / 岗位分权：后端字段 <-> 前端字段的纯函数适配层（无依赖，可 node --test）。
// 后端：zezong/erp_api.py `/api/erp/operators`（列表 + 岗位卡 + role_options）、`POST /api/erp/operators`（upsert，
// 账号级 perms 一层嵌套合并）、`/api/erp/operators/{enable,delete,reset-password}`、
// `/api/erp/posts/{code}/permissions`（岗位权限矩阵，GET 读 / POST {held:[perm…]} 存，保存后该岗全员立即生效）。
import { asArray, asObj, objList, toStr as str } from '../../utils/safe.js';

export const OPERATOR_PERM = 'erp.operators';

/** 与后端 operators_store.ACCOUNT_RE 一致：中文组名 + 数字 / 手机 / 英文，允许中间空格 */
const ACCOUNT_RE = /^[\w\u4e00-\u9fff][\w\u4e00-\u9fff.\- ]{0,63}$/u;

export const OTHER_DOCS_OPTIONS = [
  { value: 'none', label: '不能查看' },
  { value: 'view', label: '只能查看' },
  { value: 'edit', label: '可查看修改' },
];
export const WH_SCOPE_OPTIONS = [
  { value: 'all', label: '全部仓库' },
  { value: 'specified', label: '指定仓库' },
  { value: 'none', label: '无授权仓库' },
];
export const STATUS_OPTIONS = [
  { value: 'on', label: '启用' },
  { value: 'off', label: '停用' },
];

const pick = (v, options, fallback) => (options.some((o) => o.value === v) ? v : fallback);

/** 账号级权限：旧后端 / 老数据缺项时按「放开」处理（与旧版面板一致：cost_view / sales_price_view 仅显式 false 才关） */
export function normalizeAccountPerms(raw) {
  const p = asObj(raw);
  return {
    costView: p.cost_view !== false,
    salesPriceView: p.sales_price_view !== false,
    creditEdit: !!p.customer_credit_edit,
    otherDocs: pick(p.other_creator_docs, OTHER_DOCS_OPTIONS, 'view'),
    whScope: pick(p.warehouse_scope, WH_SCOPE_OPTIONS, 'all'),
  };
}

export function normalizeOperatorRow(raw) {
  const r = asObj(raw);
  const account = str(r.account).trim();
  const roleCode = str(r.role_post || asArray(r.erp_posts)[0]).trim();
  const enabled = r.enabled !== false;
  return {
    id: account,
    account,
    name: str(r.name).trim(),
    mobile: str(r.mobile || r.phone),
    phone: str(r.phone || r.mobile),
    roleCode,
    roleLabel: str(r.role_label) || roleCode,
    warehouse: str(r.default_warehouse),
    bindSalesperson: str(r.bind_salesperson),
    joinDate: str(r.join_date).slice(0, 10),
    enabled,
    statusLabel: enabled ? '启用' : '停用',
    remark: str(r.remark || r.note),
    permCount: Number.isFinite(Number(r.perm_count)) ? Number(r.perm_count) : 0,
    isOwnership: !!r.is_ownership,
    canDelete: r.can_delete !== false && !r.is_ownership,
    perms: normalizeAccountPerms(r.perms),
  };
}

/** GET /api/erp/operators → 页面用的数据（rows 是扁平全量，岗位卡分组前端不用） */
export function normalizeBoard(j) {
  const d = asObj(j);
  const roleOptions = objList(d.role_options)
    .map((o) => ({ value: str(o.post), label: str(o.label) || str(o.post) }))
    .filter((o) => o.value);
  const rows = objList(d.rows).map(normalizeOperatorRow).filter((r) => r.account);
  const labelOf = new Map(roleOptions.map((o) => [o.value, o.label]));
  for (const r of rows) if (labelOf.has(r.roleCode)) r.roleLabel = labelOf.get(r.roleCode);
  return {
    rows,
    roleOptions,
    banner: str(d.banner),
    canManage: !!d.can_manage,
    userCount: Number(d.user_count) || rows.length,
    enabledCount: Number(d.enabled_count) || rows.filter((r) => r.enabled).length,
  };
}

export function blankOperator(roleCode = '') {
  return {
    account: '',
    name: '',
    roleCode,
    mobile: '',
    warehouse: '默认仓',
    bindSalesperson: '',
    joinDate: '',
    enabled: true,
    remark: '',
    isNew: true,
    perms: normalizeAccountPerms({}),
  };
}

export function formFromRow(row) {
  return {
    account: row.account,
    name: row.name,
    roleCode: row.roleCode,
    mobile: row.mobile,
    warehouse: row.warehouse || '默认仓',
    bindSalesperson: row.bindSalesperson,
    joinDate: row.joinDate,
    enabled: row.enabled,
    remark: row.remark,
    isNew: false,
    perms: { ...row.perms },
  };
}

/** 保存前校验：返回字段级错误 */
export function validateOperator(form, rows) {
  const errors = { account: '', name: '', roleCode: '' };
  const account = str(form.account).trim().replace(/\s+/g, ' ');
  const name = str(form.name).trim();
  if (!account) errors.account = '请填写操作员账号';
  else if (!ACCOUNT_RE.test(account)) errors.account = '账号格式不对（中文组名 + 数字 / 手机 / 英文，可含 . - 空格）';
  else if (form.isNew && asArray(rows).some((r) => r.account === account)) errors.account = `账号「${account}」已存在，请直接修改它`;
  if (!name) errors.name = '请填写姓名';
  else {
    const dup = asArray(rows).find((r) => r.name === name && r.account !== account);
    if (dup) errors.name = `姓名「${name}」已有账号 ${dup.account}，请改名或改原账号`;
  }
  if (!str(form.roleCode).trim()) errors.roleCode = '请选择所属角色';
  const messages = Object.values(errors).filter(Boolean);
  return { ok: messages.length === 0, errors, messages };
}

/** POST /api/erp/operators 的 body；perms 只发 UI 管的那几项，其余嵌套项由后端合并保留 */
export function toOperatorPayload(form) {
  const name = str(form.name).trim();
  const p = asObj(form.perms);
  return {
    account: str(form.account).trim().replace(/\s+/g, ' '),
    name,
    role_post: str(form.roleCode).trim(),
    mobile: str(form.mobile).trim(),
    phone: str(form.mobile).trim(),
    default_warehouse: str(form.warehouse).trim() || '默认仓',
    bind_salesperson: str(form.bindSalesperson).trim() || name,
    join_date: str(form.joinDate),
    enabled: form.enabled !== false,
    remark: str(form.remark).trim().slice(0, 100),
    perms: {
      cost_view: p.costView !== false,
      sales_price_view: p.salesPriceView !== false,
      customer_credit_edit: !!p.creditEdit,
      other_creator_docs: pick(p.otherDocs, OTHER_DOCS_OPTIONS, 'view'),
      warehouse_scope: pick(p.whScope, WH_SCOPE_OPTIONS, 'all'),
    },
  };
}

export function filterOperators(rows, { role = '', status = '' } = {}) {
  return asArray(rows).filter((r) => {
    if (role && r.roleCode !== role) return false;
    if (status === 'on' && !r.enabled) return false;
    if (status === 'off' && r.enabled) return false;
    return true;
  });
}

export function summarizeOperators(rows) {
  const list = asArray(rows);
  return { count: list.length, enabled: list.filter((r) => r.enabled).length };
}

// ---- 岗位权限矩阵 ----

/** GET /api/erp/posts/{code}/permissions → 可编辑的矩阵（chip.on 是页面上的当前勾选态） */
export function normalizePostMatrix(j) {
  const d = asObj(j);
  const groups = objList(d.groups).map((g) => ({
    group: str(g.group),
    rows: objList(g.rows).map((row) => ({
      name: str(row.name),
      funcs: objList(row.funcs)
        .filter((f) => f.perm)
        .map((f) => ({ perm: str(f.perm), label: str(f.label), on: !!f.on })),
    })),
  }));
  return {
    post: str(d.post),
    label: str(d.label) || str(d.post),
    blurb: str(d.blurb),
    note: str(d.note),
    overridden: !!d.overridden,
    canManage: !!d.can_manage,
    groups,
  };
}

/** 当前勾选的权限码（去重，保持矩阵顺序）→ POST {held} */
export function heldOfMatrix(groups) {
  const out = [];
  for (const g of asArray(groups)) {
    for (const row of asArray(g.rows)) {
      for (const f of asArray(row.funcs)) if (f.on && f.perm && !out.includes(f.perm)) out.push(f.perm);
    }
  }
  return out;
}

export const rowModuleOn = (row) => asArray(row.funcs).some((f) => f.on);

/**
 * 同一个权限码会出现在矩阵的多个模块行里（如「查看」被多处引用）。保存只认权限码，
 * 所以切一个芯片必须把所有同码芯片一起切，否则界面灰了、保存后权限其实还在。
 */
export function setPerm(groups, perm, on) {
  for (const g of asArray(groups)) {
    for (const row of asArray(g.rows)) {
      for (const f of asArray(row.funcs)) if (f.perm === perm) f.on = !!on;
    }
  }
}

/** 点模块开关：整行一起亮 / 灭（对标旧版 .pp-toggle），同码芯片联动 */
export function setRowAll(groups, row, on) {
  for (const f of asArray(row.funcs)) setPerm(groups, f.perm, on);
}

/** 保存前确认文案：改岗位权限会立即影响该岗全员 */
export function postSaveConfirm(label, memberCount) {
  return `岗位「${label}」的权限将立即对该岗 ${memberCount} 名操作员生效，确认保存？`;
}
