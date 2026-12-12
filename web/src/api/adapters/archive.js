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

const ACCT_CATEGORIES = [
  { value: 'asset', label: '资产类' },
  { value: 'liability', label: '负债类' },
  { value: 'equity', label: '权益类' },
  { value: 'income', label: '收入类' },
  { value: 'expense', label: '支出类' },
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
  // 会计科目（/api/erp/archives/acct）：与费用 / 收入科目同一套树形档案；多一个「科目类别」
  acct: base({
    key: 'acct',
    menuId: 'a_acct',
    title: '会计科目',
    listPath: '/archives/acct',
    routeName: 'ArchiveAcct',
    addText: '新增会计科目',
    nameLabel: '科目名称',
    tree: true,
    fields: [
      f('code', '科目编码', { required: true, width: 120, card: 'sub' }),
      f('name', '科目名称', { required: true, width: 220, card: 'title' }),
      f('mnemonic', '助记码', { width: 110 }),
      f('direction', '方向', { type: 'select', options: DIRECTION, width: 90 }),
      f('category', '科目类别', { type: 'select', options: ACCT_CATEGORIES, width: 110 }),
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
  // 商品档案里的条码（from_product，只读行，要改去「商品信息」）+ 手工登记的条码（可增删改）合并显示，手工行在前
  barcode_mgr: addonPage({
    key: 'barcode_mgr', menuId: 'barcode_mgr', title: '条码管理', listPath: '/goods/barcode', routeName: 'BarcodeMgr', addText: '新增条码', nameLabel: '品名',
    hint: '「来自商品档案」的条码是只读的（要改请到「商品信息」里改商品的条码）；手工登记的条码可以新增 / 修改 / 删除，条码不能重复。',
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
    key: 'barcode_map', menuId: 'barcode_map', title: '条码对照表', listPath: '/goods/barcode-map', routeName: 'BarcodeMap', addText: '新增对照', nameLabel: '品名', quick: false,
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
    key: 'barcode_plan', menuId: 'barcode_plan', title: '条码方案', listPath: '/goods/barcode-plan', routeName: 'BarcodePlan', addText: '新增方案', nameLabel: '方案名', allowDupName: false, quick: false,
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
      f('device_kind', '类型', { width: 120, card: 'sub' }),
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

// ===== 第十批：剩余通用扩展档案（网店 / 短信 / 服务 / 迁移模板 / RFID / 支付通）；仍是登记表，不触发真实业务 =====
const YESNO = [
  { value: '是', label: '是' },
  { value: '否', label: '否' },
];
const SHOP_STATUS = [
  { value: '启用', label: '启用' },
  { value: '停用', label: '停用' },
];
const tail = (extra = []) => [...extra, f('note', '备注', { type: 'textarea', width: 220, span: 2 })];
Object.assign(ARCHIVE_KINDS, {
  ws_list: addonPage({
    key: 'ws_list', menuId: 'ws_list', title: '网店列表', listPath: '/ws/list', routeName: 'WsList', addText: '新增网店', nameLabel: '店铺名', allowDupName: false, group: '网店',
    hint: `${REGISTER_HINT}网店平台对接（订单下载 / 库存同步）不在这里。`,
    fields: tail([f('name', '店铺名', { required: true, width: 180, card: 'title' }), f('platform', '平台', { width: 120, card: 'sub' }), f('shop_id', '店铺ID', { width: 160 }), f('status', '状态', { type: 'select', options: SHOP_STATUS, width: 90, tag: true })]),
  }),
  ws_map: addonPage({
    key: 'ws_map', menuId: 'ws_map', title: '商品下载与对应', listPath: '/ws/map', routeName: 'WsMap', addText: '新增对应', nameLabel: '品名', group: '网店',
    fields: tail([f('shop', '网店', { width: 140, card: 'sub' }), f('remote_sku', '网店货号', { required: true, width: 160, card: 'title' }), f('local_sku', '本机货号', { width: 160 }), f('name', '品名', { width: 200 })]),
  }),
  ws_order: addonPage({
    key: 'ws_order', menuId: 'ws_order', noDefaultStatus: true, title: '网店订单', listPath: '/ws/orders', routeName: 'WsOrders', addText: '登记网店订单', nameLabel: '网店单号', group: '网店',
    fields: tail([f('order_no', '网店单号', { required: true, width: 170, card: 'title' }), f('shop', '店铺', { width: 140, card: 'sub' }), f('buyer', '买家', { width: 120 }), f('amt', '金额', { type: 'money', width: 120, align: 'right', card: 'sub' }), f('status', '状态', { width: 100, tag: true })]),
  }),
  ws_after: addonPage({
    key: 'ws_after', menuId: 'ws_after', noDefaultStatus: true, title: '网店售后单', listPath: '/ws/after', routeName: 'WsAfter', addText: '登记售后单', nameLabel: '售后单号', group: '网店',
    fields: tail([f('after_no', '售后单号', { required: true, width: 170, card: 'title' }), f('order_no', '原单号', { width: 170, card: 'sub' }), f('shop', '店铺', { width: 140 }), f('reason', '原因', { width: 200 }), f('status', '状态', { width: 100, tag: true })]),
  }),
  ws_out: addonPage({
    key: 'ws_out', menuId: 'ws_out', noDefaultStatus: true, title: '网店出库单', listPath: '/ws/out', routeName: 'WsOut', addText: '登记出库单', nameLabel: '出库单号', group: '网店',
    hint: `${REGISTER_HINT}这里登记的出库单不会动库存。`,
    fields: tail([f('out_no', '出库单号', { required: true, width: 170, card: 'title' }), f('order_no', '网店单号', { width: 170, card: 'sub' }), f('sku', '货号', { width: 150 }), f('qty', '数量', { width: 100, align: 'right' }), f('status', '状态', { width: 100, tag: true })]),
  }),
  ws_in: addonPage({
    key: 'ws_in', menuId: 'ws_in', noDefaultStatus: true, title: '网店入库单', listPath: '/ws/in', routeName: 'WsIn', addText: '登记入库单', nameLabel: '入库单号', group: '网店',
    hint: `${REGISTER_HINT}这里登记的入库单不会动库存。`,
    fields: tail([f('in_no', '入库单号', { required: true, width: 170, card: 'title' }), f('order_no', '网店单号', { width: 170, card: 'sub' }), f('sku', '货号', { width: 150 }), f('qty', '数量', { width: 100, align: 'right' }), f('status', '状态', { width: 100, tag: true })]),
  }),
  sms_set: addonPage({
    key: 'sms_set', menuId: 'sms_set', title: '短信设置', listPath: '/sms/settings', routeName: 'SmsSettings', nameLabel: '通道', group: '短信', quick: false, noAdd: true, noDelete: true, allowDupName: true,
    hint: '只有一条设置，直接编辑即可。短信不接真网关，只记台账。「密钥提示」里请勿填真实密钥。',
    fields: tail([f('provider', '通道', { required: true, width: 200, card: 'title' }), f('api_key_hint', '密钥提示(勿存真密钥)', { width: 200 }), f('sign_default', '默认签名', { width: 140, card: 'sub' }), f('enabled', '启用', { type: 'select', options: YESNO, width: 90, tag: true })]),
  }),
  sms_pkg: addonPage({
    key: 'sms_pkg', menuId: 'sms_pkg', title: '短信套餐', listPath: '/sms/packages', routeName: 'SmsPackages', addText: '新增套餐', nameLabel: '套餐', group: '短信', quick: false, allowDupName: false,
    fields: tail([f('name', '套餐', { required: true, width: 180, card: 'title' }), f('quota', '总量', { width: 100, align: 'right', card: 'sub' }), f('used', '已用', { width: 100, align: 'right' }), f('expire', '到期', { width: 120 })]),
  }),
  sms_push: addonPage({
    key: 'sms_push', menuId: 'sms_push', title: '短信推送', listPath: '/sms/push', routeName: 'SmsPush', addText: '新增推送规则', nameLabel: '事件', group: '短信',
    fields: tail([f('event', '事件', { required: true, width: 180, card: 'title' }), f('tpl', '模板', { width: 160, card: 'sub' }), f('enabled', '启用', { type: 'select', options: YESNO, width: 90, tag: true })]),
  }),
  // 群发：新增时后端按手机号拆成逐条明细并累加套餐已用量；已发出的不能再改（改了会重复拆明细），所以创建后只读
  sms_mass: addonPage({
    key: 'sms_mass', menuId: 'sms_mass', title: '群发短信', listPath: '/sms/mass', routeName: 'SmsMass', addText: '新增群发', nameLabel: '正文', group: '短信', createOnly: true,
    hint: '只记台账，不真发短信。新增时按手机号拆成「短信发送明细」，并累加「短信套餐」的已用量；记录创建后不能再改。',
    fields: [
      f('phones', '手机号(逗号分隔)', { type: 'textarea', required: true, width: 220, span: 2, card: 'title' }),
      f('sign', '签名', { width: 120 }),
      f('content', '正文', { type: 'textarea', required: true, width: 300, span: 2, card: 'sub' }),
      f('status', '状态', { width: 100, tag: true, form: false }),
      f('created_at', '时间', { width: 170, form: false }),
      f('note', '备注', { type: 'textarea', width: 200, span: 2 }),
    ],
  }),
  sms_detail: addonPage({
    key: 'sms_detail', menuId: 'sms_detail', title: '短信发送明细', listPath: '/sms/detail', routeName: 'SmsDetail', nameLabel: '手机', group: '短信', quick: false, readonly: true,
    hint: '由「群发短信」按手机号拆出的逐条台账，只读。',
    fields: [f('phone', '手机', { width: 140, card: 'title' }), f('sign', '签名', { width: 120 }), f('content', '正文', { width: 300, card: 'sub' }), f('status', '状态', { width: 100, tag: true }), f('created_at', '时间', { width: 170 }), f('note', '备注', { width: 200 })],
  }),
  sms_vol: addonPage({
    key: 'sms_vol', menuId: 'sms_vol', title: '短信发送量统计', listPath: '/sms/volume', routeName: 'SmsVolume', nameLabel: '日期', group: '短信', quick: false, readonly: true,
    hint: '按发送明细按天汇总，只读。',
    fields: [f('day', '日期', { width: 130, card: 'title' }), f('cnt', '条数', { width: 100, align: 'right', card: 'sub' }), f('ok', '成功', { width: 100, align: 'right' }), f('fail', '失败', { width: 100, align: 'right' })],
  }),
  svc_buy: addonPage({
    key: 'svc_buy', menuId: 'svc_buy', title: '购买/续期/加用户', listPath: '/services/buy', routeName: 'ServicesBuy', nameLabel: '项目', group: '服务', quick: false, readonly: true,
    hint: '本机自建账套，无需向官方购买 / 续期，这里只展示登记的项目。',
    fields: [f('item', '项目', { width: 220, card: 'title' }), f('qty', '数量', { width: 90, align: 'right' }), f('amt', '金额', { width: 100, align: 'right', card: 'sub' }), f('expire', '到期', { width: 120 }), f('note', '备注', { width: 260 })],
  }),
  svc_mall: addonPage({
    key: 'svc_mall', menuId: 'svc_mall', title: '官方商城', listPath: '/services/mall', routeName: 'ServicesMall', nameLabel: '名称', group: '服务', quick: false, readonly: true,
    hint: '本机自建账套，不接官方商城，这里只展示占位项目。',
    fields: [f('sku', '货号', { width: 140 }), f('name', '名称', { width: 220, card: 'title' }), f('price', '标价', { width: 100, align: 'right', card: 'sub' }), f('note', '备注', { width: 260 })],
  }),
  s_migrate: addonPage({
    key: 's_migrate', menuId: 's_migrate', title: '跨账套迁移及打印模板', listPath: '/settings/migrate', routeName: 'SettingsMigrate', addText: '新增模板', nameLabel: '模板名', group: '系统设置', allowDupName: false,
    hint: `${REGISTER_HINT}只登记打印模板文本，跨账套迁移本身不在这里。`,
    fields: [f('name', '模板名', { required: true, width: 180, card: 'title' }), f('doc_type', '单据类型', { width: 140, card: 'sub' }), f('content', '模板内容', { type: 'textarea', width: 320, span: 2 }), f('note', '备注', { type: 'textarea', width: 200, span: 2 })],
  }),
  rfid: addonPage({
    key: 'rfid', menuId: 'rfid', title: 'RFID报表', listPath: '/stock/rfid', routeName: 'StockRfid', nameLabel: '货号', group: '库存管理', quick: false, readonly: true,
    hint: '没有接 RFID 设备：这里按库存明细生成（EPC 为占位），只读。',
    fields: [f('epc', 'EPC', { width: 200 }), f('sku', '货号', { width: 150, card: 'title' }), f('warehouse', '仓库', { width: 110 }), f('qty', '数量', { width: 100, align: 'right', card: 'sub' }), f('note', '备注', { width: 220 })],
  }),
  r_paytong: addonPage({
    key: 'r_paytong', menuId: 'r_paytong', title: '支付通对账单', listPath: '/reports/paytong', routeName: 'ReportPaytong', addText: '登记流水', nameLabel: '流水号', group: '财务管理', quick: false,
    hint: `${REGISTER_HINT}没有接支付通：流水需手工登记。`,
    fields: tail([f('trade_no', '流水号', { required: true, width: 180, card: 'title' }), f('channel', '渠道', { width: 110 }), f('amt', '金额', { type: 'money', width: 120, align: 'right', card: 'sub' }), f('partner', '往来', { width: 160 }), f('paid_at', '支付时间', { type: 'date', width: 130 })]),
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
  const out = { id: rid || (index == null ? '' : `row${index}`), depth: Math.max(0, Math.floor(num(r.depth))), disabled: str(r.status) === '停用', locked: !!r.from_product };
  for (const fld of K.fields) {
    const v = r[fld.from || fld.prop];
    out[fld.prop] = fld.type === 'money' || fld.type === 'int' ? num(v) : str(v);
  }
  if (!out.status && !K.noDefaultStatus && K.fields.some((x) => x.prop === 'status')) out.status = '启用';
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
  for (const fld of K.fields) out[fld.prop] = fld.type === 'money' || fld.type === 'int' ? 0 : fld.prop === 'status' && !K.noDefaultStatus ? '启用' : fld.prop === 'direction' ? (kind === 'expense' ? '借方' : '贷方') : '';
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
