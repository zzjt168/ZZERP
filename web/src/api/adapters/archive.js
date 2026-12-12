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
  readonly: false,
  hint: '',
  listParams: undefined,
  saveExtra: {},
  deleteExtra: {},
  idFrom: 'id',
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

// 商品侧档案：商品单位 / 价格类型走通用扩展接口 /api/erp/addon（可增删改）；
// 商品规格 / 商品性质档案是后端从商品档案汇总出来的（只读）；品牌管理 / 价格等级是商品档案的汇总报表（只读，/api/erp/biz-report）。
const addon = (o) =>
  base({
    group: '商品',
    listApi: '/api/erp/addon',
    listParams: { kind: o.key },
    saveApi: '/api/erp/addon',
    saveExtra: { kind: o.key },
    deleteApi: '/api/erp/addon',
    deleteExtra: { kind: o.key, action: 'delete' },
    ...o,
  });
const report = (o) =>
  base({
    group: '商品',
    readonly: true,
    listApi: '/api/erp/biz-report',
    listParams: { kind: o.key, limit: 500 },
    ...o,
  });

Object.assign(ARCHIVE_KINDS, {
  goods_unit: addon({
    key: 'goods_unit',
    menuId: 'goods_unit',
    title: '商品单位',
    listPath: '/goods/unit',
    routeName: 'GoodsUnit',
    addText: '新增单位',
    nameLabel: '单位',
    hint: '还没维护过时，这里先列出商品档案里用到的单位；新增 / 修改保存后以这里的记录为准。',
    fields: [
      f('name', '单位', { required: true, width: 160, card: 'title' }),
      f('rate', '换算率', { width: 120, card: 'sub' }),
      f('note', '备注', { type: 'textarea', width: 240, span: 2 }),
    ],
  }),
  price_type: addon({
    key: 'price_type',
    menuId: 'price_type',
    title: '价格类型',
    listPath: '/goods/price-type',
    routeName: 'PriceType',
    addText: '新增价格类型',
    nameLabel: '类型名',
    fields: [
      f('name', '类型名', { required: true, width: 180, card: 'title' }),
      f('code', '编码', { width: 140, card: 'sub' }),
      f('note', '备注', { type: 'textarea', width: 240, span: 2 }),
    ],
  }),
  goods_spec: addon({
    key: 'goods_spec',
    menuId: 'goods_spec',
    title: '商品规格',
    listPath: '/goods/spec',
    routeName: 'GoodsSpec',
    readonly: true,
    hint: '汇总自商品档案里填过的规格 / 型号 / 品牌，只读；要改请到「商品信息」里改商品。',
    fields: [
      f('name', '规格名', { width: 140, card: 'title' }),
      f('values', '可选值', { type: 'textarea', width: 420, span: 2, card: 'sub' }),
      f('note', '备注', { width: 200 }),
    ],
  }),
  goods_nature: addon({
    key: 'goods_nature',
    menuId: 'goods_nature',
    title: '商品性质档案',
    listPath: '/goods/nature',
    routeName: 'GoodsNature',
    readonly: true,
    hint: '汇总自商品档案里的商品类型，只读；要改请到「商品信息」里改商品。',
    fields: [
      f('name', '性质', { width: 160, card: 'title' }),
      f('code', '编码', { width: 120 }),
      f('note', '备注', { width: 260, card: 'sub' }),
    ],
  }),
  brand: report({
    key: 'brand',
    menuId: 'brand',
    title: '品牌管理',
    listPath: '/goods/brand',
    routeName: 'GoodsBrand',
    // 后端 /api/erp/biz-report?kind=brand 的分支是死代码（返回「未知报表」），所以由前端按商品列表汇总
    source: 'products-brand',
    hint: '按商品档案里的「品牌」统计商品数（没填品牌的按供应商归并，都没有的算「未填品牌」），只读；改品牌请到「商品信息」。',
    fields: [
      f('name', '品牌 / 供应商', { from: 'brand', width: 260, card: 'title' }),
      f('cnt', '商品数', { type: 'int', width: 120, align: 'right', card: 'sub' }),
    ],
  }),
  price_level: report({
    key: 'price_level',
    menuId: 'price_level',
    title: '价格等级',
    listPath: '/goods/price-level',
    routeName: 'PriceLevel',
    idFrom: 'sku',
    hint: '在售商品的 成本 / 售价 / 批发价 对照，最多显示 500 个，只读；改价请到「商品信息」。成本列受「成本查看」权限控制。',
    fields: [
      f('sku', '货号', { width: 160, card: 'sub' }),
      f('name', '品名', { required: true, width: 260, card: 'title' }),
      f('cost', '成本', { type: 'money', width: 120, align: 'right', cost: true }),
      f('price', '售价', { type: 'money', width: 120, align: 'right', card: 'sub' }),
      f('trade_price', '批发价', { type: 'money', width: 120, align: 'right' }),
    ],
  }),
});

// ===== 第九批：通用扩展档案（/api/erp/addon，后端把这些模块存在设置表的 JSON 列表里；值都是字符串，只做登记，不触发真实业务）=====
const REGISTER_HINT = '登记表：数据存在系统设置里，只做记录，不会触发真实业务（不会拆套餐出库 / 不会真发短信 / 不会同步网店）。';
const addonPage = (o) => addon({ quick: true, allowDupName: true, hint: REGISTER_HINT, ...o });
Object.assign(ARCHIVE_KINDS, {
  goods_combo: addonPage({
    key: 'goods_combo', menuId: 'goods_combo', title: '套餐商品', listPath: '/goods/combo', routeName: 'GoodsCombo', addText: '新增套餐', nameLabel: '套餐名称', allowDupName: false,
    fields: [
      f('code', '套餐编号', { width: 120 }),
      f('name', '套餐名称', { required: true, width: 200, card: 'title' }),
      f('unit', '基本单位', { width: 100 }),
      f('cost', '进价(元)', { type: 'money', width: 110, align: 'right', cost: true }),
      f('price', '零售价(元)', { type: 'money', width: 110, align: 'right', card: 'sub' }),
      f('trade_price', '批发价(元)', { type: 'money', width: 110, align: 'right' }),
      f('trade21', '21+批发价(元)', { type: 'money', width: 120, align: 'right' }),
      f('trade22', '22+批发价(元)', { type: 'money', width: 120, align: 'right' }),
      f('trade23', '23+批发价(元)', { type: 'money', width: 120, align: 'right' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  // 后端 barcode_mgr 每次列表都用「商品档案里有条码的商品」整体覆盖（手工新增的行存下了也不显示），所以这页只读；条码在「商品信息」里维护
  barcode_mgr: addonPage({
    key: 'barcode_mgr', menuId: 'barcode_mgr', title: '条码管理', listPath: '/goods/barcode', routeName: 'BarcodeMgr', addText: '新增条码', nameLabel: '品名', readonly: true, quick: false,
    hint: '条码来自商品档案（商品信息里填的「条码」），这里只读；要新增 / 修改条码请到「商品信息」里改商品。',
    fields: [
      f('barcode', '条码', { required: true, width: 170, card: 'title' }),
      f('sku', '货号', { width: 150, card: 'sub' }),
      f('name', '品名', { width: 200 }),
      f('unit', '单位', { width: 80 }),
      f('category', '分类', { width: 120 }),
      f('brand', '品牌', { width: 120 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  barcode_map: addonPage({
    key: 'barcode_map', menuId: 'barcode_map', title: '条码对照表', listPath: '/goods/barcode-map', routeName: 'BarcodeMap', addText: '新增对照', nameLabel: '品名',
    fields: [
      f('barcode', '条码', { required: true, width: 170, card: 'title' }),
      f('sku', '货号', { width: 150, card: 'sub' }),
      f('name', '品名', { width: 200 }),
      f('pack', '包装', { width: 100 }),
      f('unit', '基本单位', { width: 100 }),
      f('note', '备注', { type: 'textarea', width: 220, span: 2 }),
    ],
  }),
  barcode_plan: addonPage({
    key: 'barcode_plan', menuId: 'barcode_plan', title: '条码方案', listPath: '/goods/barcode-plan', routeName: 'BarcodePlan', addText: '新增方案', nameLabel: '方案名', allowDupName: false,
    fields: [
      f('name', '方案名', { required: true, width: 180, card: 'title' }),
      f('rule', '规则', { width: 160, card: 'sub' }),
      f('prefix', '前缀', { width: 100 }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 220, span: 2 }),
    ],
  }),
  goods_agree: addonPage({
    key: 'goods_agree', menuId: 'goods_agree', title: '商品协议价格管理', listPath: '/goods/agree', routeName: 'GoodsAgree', addText: '新增协议价', nameLabel: '商品名称',
    hint: `${REGISTER_HINT}协议价是否带入开单取价，以开单页的取价规则为准。`,
    fields: [
      f('partner', '客户名称', { required: true, width: 180, card: 'sub' }),
      f('name', '商品名称', { required: true, width: 200, card: 'title' }),
      f('price', '统一协议价(元)', { type: 'money', width: 130, align: 'right', card: 'sub' }),
      f('price_start', '协议价开始', { type: 'date', width: 120 }),
      f('price_end', '协议价结束', { type: 'date', width: 120 }),
      f('brand', '品牌', { width: 100 }),
      f('spec', '规格', { width: 100 }),
      f('model', '型号', { width: 100 }),
      f('unit', '所选单位', { width: 90 }),
      f('batch', '批次', { width: 100 }),
      f('spec_price', '特殊规格协议价(元)', { type: 'money', width: 150, align: 'right' }),
      f('spec_price_start', '特殊价开始', { type: 'date', width: 120 }),
      f('spec_price_end', '特殊价结束', { type: 'date', width: 120 }),
      f('discount', '折扣', { width: 90 }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  member_levels: addonPage({
    key: 'member_levels', menuId: 'member_levels', title: '会员等级', listPath: '/members/levels', routeName: 'MemberLevels', addText: '新增会员等级', nameLabel: '会员等级', allowDupName: false, group: '会员',
    fields: [
      f('code', '等级编号', { width: 110 }),
      f('name', '会员等级', { required: true, width: 160, card: 'title' }),
      f('discount', '统一折扣%', { width: 120, align: 'right', card: 'sub' }),
      f('points_rate', '积分倍率', { width: 110, align: 'right' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 220, span: 2 }),
    ],
  }),
  s_device: addonPage({
    key: 's_device', menuId: 's_device', title: '设备管理', listPath: '/settings/devices', routeName: 'SettingsDevices', addText: '新增设备', nameLabel: '设备名', allowDupName: false, group: '系统设置',
    fields: [
      f('name', '设备名', { required: true, width: 180, card: 'title' }),
      // 后端 addon 接口把请求体里的 kind 当模块路由键，设备「类型」字段同名会冲突，所以这里只读展示（不提交）
      f('kind', '类型', { width: 120, card: 'sub', form: false }),
      f('sn', '序列号', { width: 180 }),
      f('status', '状态', { width: 100, tag: true }),
      f('note', '备注', { type: 'textarea', width: 220, span: 2 }),
    ],
  }),
  s_fields: addonPage({
    key: 's_fields', menuId: 's_fields', title: '自定义字段', listPath: '/settings/fields', routeName: 'SettingsFields', addText: '新增字段', nameLabel: '字段名', group: '系统设置',
    fields: [
      f('entity', '对象(商品/客户/单据)', { required: true, width: 170, card: 'sub' }),
      f('field', '字段名', { required: true, width: 140, card: 'title' }),
      f('label', '显示名', { width: 140 }),
      f('required', '必填', { type: 'select', options: [{ value: '是', label: '是' }, { value: '否', label: '否' }], width: 90 }),
      f('note', '备注', { type: 'textarea', width: 220, span: 2 }),
    ],
  }),
  sms_tpl: addonPage({
    key: 'sms_tpl', menuId: 'sms_tpl', title: '正文模板管理', listPath: '/sms/templates', routeName: 'SmsTemplates', addText: '新增模板', nameLabel: '模板名', allowDupName: false, group: '短信',
    fields: [
      f('name', '模板名', { required: true, width: 180, card: 'title' }),
      f('content', '正文', { type: 'textarea', required: true, width: 360, span: 2, card: 'sub' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  sms_sign: addonPage({
    key: 'sms_sign', menuId: 'sms_sign', title: '签名管理', listPath: '/sms/signs', routeName: 'SmsSigns', addText: '新增签名', nameLabel: '签名', group: '短信',
    fields: [
      f('sign', '签名', { required: true, width: 200, card: 'title' }),
      f('status', '状态', { type: 'select', options: STATUS, width: 90, tag: true }),
      f('note', '备注', { type: 'textarea', width: 240, span: 2 }),
    ],
  }),
});

export const archiveKind = (k) => ARCHIVE_KINDS[k] || ARCHIVE_KINDS.warehouse;

/** 商品列表（normalizeProduct 后）→ 品牌汇总行 { brand, cnt }：品牌空时用供应商，都空算「未填品牌」；按商品数降序、同数按名称 */
export function groupBrands(products) {
  const map = new Map();
  for (const p of products || []) {
    const name = str(p && p.brand).trim() || str(p && p.supplier).trim() || '未填品牌';
    map.set(name, (map.get(name) || 0) + 1);
  }
  return [...map.entries()].map(([brand, cnt]) => ({ brand, cnt })).sort((a, b) => b.cnt - a.cnt || a.brand.localeCompare(b.brand, 'zh-CN'));
}

/** 没有「成本查看」权限时去掉成本类字段（列、表单、导出都用它） */
export const visibleFields = (kind, canViewCost = true) => archiveKind(kind).fields.filter((x) => canViewCost || !x.cost);

/** 后端行 → 前端行：每个 field 取同名字段（money 转数字，其余转字符串），带上 id / depth / 是否停用 */
export function normalizeArchiveRow(raw, kind, index) {
  const K = archiveKind(kind);
  const r = asObj(raw);
  // 汇总报表的行没有 id（品牌按名称、价格等级按货号），用 idFrom / 序号兜底做行键
  const rid = str(r[K.idFrom || 'id']);
  const out = { id: rid || (index == null ? '' : `row${index}`), depth: Math.max(0, Math.floor(num(r.depth))), disabled: str(r.status) === '停用' };
  for (const fld of K.fields) {
    const v = r[fld.from || fld.prop];
    out[fld.prop] = fld.type === 'money' || fld.type === 'int' ? num(v) : str(v);
  }
  if (!out.status && K.fields.some((x) => x.prop === 'status')) out.status = '启用';
  return out;
}

export const normalizeArchiveRows = (rows, kind) => objList(rows).map((r, i) => normalizeArchiveRow(r, kind, i));

export const STATUS_FILTER_OPTIONS = [
  { value: '启用', label: '启用' },
  { value: '停用', label: '停用' },
];

/** 关键字（编号 / 名称 / 助记码 / 联系人 / 电话 / 地址…全部文本列）+ 状态 */
export function filterArchives(rows, kind, { q = '', status = '' } = {}) {
  const K = archiveKind(kind);
  const textProps = K.fields.filter((x) => x.type !== 'money' && x.type !== 'int').map((x) => x.prop);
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
  for (const fld of K.fields) out[fld.prop] = fld.type === 'money' || fld.type === 'int' ? 0 : fld.prop === 'status' ? '启用' : fld.prop === 'direction' ? (kind === 'expense' ? '借方' : '贷方') : '';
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
  if (!errors.name && !K.allowDupName) {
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
