// 基础设置 / 单据设置：纯函数适配层（无依赖，可 node --test）。
// 后端：`GET /api/erp/settings/os` → { settings: {...树...} }；`POST` 带 { settings: <补丁树> }，
// 写权限 erp.operators 或 erp.archives.write（zezong/os_settings.py）。字段名 / 选项值 / 中文文案对齐旧版基础设置面板。
import { asArray, asObj, toNum, toStr } from '../../utils/safe.js';

export const OS_WRITE_PERMS = ['erp.operators', 'erp.archives.write'];

const ALLOW3 = [
  { v: 'allow', t: '允许' },
  { v: 'allow_prompt', t: '允许并提示' },
  { v: 'deny', t: '不允许' },
];
const BOUGHT_TAG = [
  { v: 'hide', t: '不显示' },
  { v: 'show_no_print', t: '显示不打印' },
  { v: 'show_print', t: '显示并打印' },
];
const TRACK_SCHEME = [
  { v: 'show_autofill', t: '显示并自动带入到单价输入框' },
  { v: 'show_only', t: '仅显示不带入' },
  { v: 'autofill_quiet', t: '自动带入不提示' },
  { v: 'off', t: '不跟踪' },
];
const PRINT_LAYOUT = [
  { v: 'multi_landscape', t: '多行横排' },
  { v: 'header_multi', t: '横排规格打印在表头多行显示' },
  { v: 'header_single', t: '横排规格打印在表头单行显示' },
];

const radio = (path, label, options, hint = '') => ({ type: 'radio', path, label, options, hint });
const select = (path, label, options, hint = '') => ({ type: 'select', path, label, options, hint, numeric: options.every((o) => typeof o.v === 'number') });
const toggle = (path, label, on, off, hint = '') => ({ type: 'toggle', path, label, on, off, hint });
const checks = (path, label, options, hint = '') => ({ type: 'checks', path, label, options, hint });
const number = (path, label, unit, hint = '') => ({ type: 'number', path, label, unit, hint });
const text = (path, label, long = false) => ({ type: 'text', path, label, long });
const section = (title) => ({ type: 'section', title });

const printRow = (label, path) => [radio(`print_rwx.${path}`, label, PRINT_LAYOUT), toggle(`print_rwx.${path}_show_all_spec`, '显示所有规格', '是', '否')];

/** 页签：id → { title, fields }；两个菜单页各自挑一部分页签（旧版是同一个面板里的左侧导航） */
export const OS_TABS = {
  archive: {
    title: '档案设置',
    fields: [
      radio('basic.archive.dup_name', '档案名称是否允许重复', ALLOW3),
      radio('basic.archive.dup_barcode', '商品条码是否允许重复', ALLOW3),
      number('basic.archive.repurchase_days', '客户复购异常天数', '天', '近 N 天未成交的客户为复购异常客户'),
      radio('basic.archive.ar_control_default', '是否默认启用客户应收控制', [
        { v: 'off', t: '不启用' },
        { v: 'on', t: '启用' },
      ]),
    ],
  },
  psi: {
    title: '进销存设置',
    fields: [
      section('「买过」标签'),
      radio('basic.psi.bought_tag_sales_doc', '销售单据「买过」标签', BOUGHT_TAG),
      radio('basic.psi.bought_tag_sales_return', '销售退货单「买过」标签', BOUGHT_TAG),
      radio('basic.psi.bought_tag_sales_order', '销售订单「买过」标签', BOUGHT_TAG),
      radio('basic.psi.bought_tag_level', '「买过」记录位置', [
        { v: 'spu', t: '商品级(SPU)' },
        { v: 'sku', t: '规格级(SKU)' },
      ]),
      radio('basic.psi.allow_unbought_return', '是否允许未购买的商品退货', ALLOW3),
      radio('basic.psi.allow_below_cost', '是否允许价格低于成本价出库', ALLOW3),
      section('价格跟踪'),
      toggle('basic.psi.bring_last_price', '默认带入上次价格(跟踪价)', '启用', '不启用', '启用后开单自动带入该往来方最近成交价（与价格跟踪报表同源）。'),
      radio('basic.psi.track_mode', '跟踪模式', [
        { v: 'spec_unit', t: '按规格/单位跟踪' },
        { v: 'product', t: '按商品跟踪' },
      ]),
      radio('basic.psi.track_calc', '跟踪价格计算方式', [
        { v: 'discounted_unit', t: '计算折后单价' },
        { v: 'discount', t: '计算折扣' },
      ]),
      radio('basic.psi.sales_track_scheme', '销售类单据控制方案', TRACK_SCHEME),
      radio('basic.psi.purchase_track_scheme', '进货类单据控制方案', TRACK_SCHEME),
      toggle('basic.psi.track_flash_sale', '是否跟踪秒杀商品价格', '跟踪', '不跟踪'),
      section('其他'),
      radio('basic.psi.amortize_order_discount', '整单优惠是否分摊到商品', [
        { v: 'none', t: '不分摊' },
        { v: 'to_product', t: '分摊到商品' },
      ]),
      toggle('basic.psi.show_price_type_on_order', '销售进货单据显示价格类型', '显示', '不显示'),
      toggle('basic.psi.allow_cost_recalc_on_error', '成本重算成本异常是否允许继续计算', '允许', '不允许'),
      toggle('basic.psi.logistics_code', '物流码', '启用', '不启用'),
      toggle('basic.psi.allow_downstream_retail_price', '是否允许下游入库时获取商品档案「零售价」', '允许', '不允许'),
      select('basic.psi.avail_stock_formula', '可用库存计算口径', [
        { v: 'realtime', t: '可用库存 = 实时库存' },
        { v: 'realtime_minus_order', t: '可用库存 = 实时库存 − 订单占用' },
      ]),
      radio(
        'basic.psi.allow_order_over_exec',
        '订单转单是否允许超收/超发',
        [
          { v: 'deny', t: '不允许' },
          { v: 'allow_prompt', t: '允许并提示' },
          { v: 'allow', t: '允许' },
        ],
        '进货订单超收 / 销售订单超发；默认不允许，对标管家婆订单执行控制。',
      ),
    ],
  },
  general: {
    title: '通用设置',
    fields: [
      select('basic.general.qty_decimals', '数量小数位', [0, 1, 2, 3, 4].map((n) => ({ v: n, t: `${n}位` }))),
      select('basic.general.price_decimals', '单价小数位', [2, 3, 4, 6].map((n) => ({ v: n, t: `${n}位` }))),
      select('basic.general.amount_decimals', '金额小数位', [2, 3, 4].map((n) => ({ v: n, t: `${n}位` }))),
      select('basic.general.discount_decimals', '折扣小数位', [0, 1, 2, 4].map((n) => ({ v: n, t: `${n}位` }))),
      radio('basic.general.allow_negative_stock', '是否允许负库存', ALLOW3),
      radio('basic.general.allow_zero_amount', '是否允许单据商品金额为0', ALLOW3),
      checks('basic.general.zero_amount_prompt_at', '商品金额为0提示点', [
        { v: 'draft', t: '存草稿' },
        { v: 'post', t: '审核/过账' },
      ]),
      checks('basic.general.product_search_fields', '开单商品查询', [
        { v: 'name', t: '名称' }, { v: 'code', t: '编号' }, { v: 'barcode', t: '条码' }, { v: 'mem', t: '助记符' },
        { v: 'spec', t: '规格' }, { v: 'model', t: '型号' }, { v: 'brand', t: '品牌' },
        { v: 'supplier', t: '默认供应商(仅弹窗)' }, { v: 'spec_name', t: '商品规格名称' },
        { v: 'length', t: '长' }, { v: 'width', t: '宽' }, { v: 'height', t: '高' }, { v: 'weight', t: '重量' },
      ]),
      toggle('basic.general.dup_product_prompt', '开单商品重复提示', '提示', '不提示'),
      toggle('basic.general.ai_billing', 'AI开单功能', '启用', '不启用'),
      checks('basic.general.doc_status_colors', '不同状态的单据突出颜色显示', [
        { v: 'draft', t: '草稿' }, { v: 'pending_post', t: '待过账' }, { v: 'posted', t: '已过账' },
        { v: 'settled', t: '已结算' }, { v: 'red_dashed', t: '红冲' }, { v: 'pending_audit', t: '待审核' },
        { v: 'rejected', t: '已驳回' },
      ]),
      checks('basic.general.stock_status_colors', '单据商品不同库存突出颜色显示', [
        { v: 'has_stock', t: '有库存' }, { v: 'zero', t: '0库存' }, { v: 'negative', t: '负库存' },
      ]),
      toggle('basic.general.myi_ai', 'MYI-AI数智天团', '启用', '不启用'),
      radio(
        'basic.general.logistics_provider',
        '物流单打印/轨迹查询方式',
        [
          { v: 'kuaidi100', t: '快递100' },
          { v: 'kuaidiniao', t: '快递鸟' },
          { v: 'douyin', t: '抖音' },
        ],
        '选择快递100/快递鸟后，销售单与网店订单可打物流单并查轨迹。',
      ),
      toggle('basic.general.serial_dup_beep', '开单扫序列号重复提示音', '启用', '不启用'),
      radio('basic.general.same_product_display', '多次添加同一商品显示方式', [
        { v: 'merge', t: '合并显示' },
        { v: 'separate', t: '分行显示' },
      ]),
      toggle('basic.general.stock_aging', '库龄计算', '启用', '不启用'),
      toggle('basic.general.rfid', '启用RFID', '启用', '不启用'),
      toggle('basic.general.multi_customer_discount', '是否启用客户销售多折扣', '启用', '不启用', '启用后将覆盖客户档案默认折扣与统一定价。'),
      radio('basic.general.print_manager', '选择打印管理器', [
        { v: 'default', t: '默认' },
        { v: 'online', t: '在线打印' },
        { v: 'rwx', t: '任我行打印管理器' },
      ]),
    ],
  },
  product_pick: {
    title: '选择商品参数',
    fields: [
      toggle('product_pick.purchase_bring_supplier', '进货类单据选择商品默认带入供应商', '带入基本信息所选供应商', '不带入基本信息所选供应商'),
      toggle('product_pick.locate_selected', '开单定位到所选商品', '启用', '不启用'),
      radio('product_pick.pick_mode', '选择商品模式', [
        { v: 'product', t: '商品模式' },
        { v: 'detail', t: '明细模式' },
      ]),
      radio(
        'product_pick.popup_spec_mode',
        '弹窗多单位多规格商品上屏方式',
        [
          { v: 'combo', t: '规格组合上屏' },
          { v: 'product', t: '商品上屏' },
        ],
        '规格组合上屏：未选规格时，按全部规格×单位组合上屏，数量默认1。',
      ),
      radio('product_pick.popup_multi_unit', '弹窗多单位商品选择方式', [
        { v: 'multi', t: '多选' },
        { v: 'single', t: '单选' },
      ]),
      radio('product_pick.popup_sub_unit', '弹窗副单位商品选择方式', [
        { v: 'select', t: '选择单位' },
        { v: 'none', t: '不选单位' },
      ]),
      radio(
        'product_pick.dropdown_spec_mode',
        '下拉框多单位/多规格商品选择方式',
        [
          { v: 'combo', t: '规格组合上屏' },
          { v: 'product', t: '商品上屏' },
          { v: 'pick', t: '选择商品' },
        ],
        '选择商品：选中后弹出数量录入窗。',
      ),
    ],
  },
  print_rwx: {
    title: '横排打印',
    fields: [
      section('横排打印功能设置（只对任我行打印管理器生效）'),
      ...printRow('销售单据打印控制', 'sales'),
      ...printRow('进货单据打印控制', 'purchase'),
      ...printRow('库存单据打印控制', 'stock'),
      ...printRow('组装单据打印控制', 'assembly'),
      ...printRow('报表打印控制', 'report'),
    ],
  },
  industry: {
    title: '行业特性',
    fields: [
      section('规格管理（适用于服装、五金等行业）'),
      toggle('industry.general.spec_mgmt', '规格管理', '开启', '关闭', '开启规格管理，可对商品规格进行管理。'),
      radio(
        'industry.general.report_layout',
        '报表横排设置',
        [
          { v: 'detail', t: '明细模式查看' },
          { v: 'landscape', t: '横排模式查看' },
        ],
        '仅设置报表查看方式；单据是否横排在开单页设置。',
      ),
      radio('industry.general.image_level', '单据/报表商品图片显示设置', [
        { v: 'product', t: '商品级图片' },
        { v: 'spec', t: '规格级图片' },
      ]),
      section('服装'),
      toggle('industry.apparel.size_mgmt', '配码管理', '开启', '关闭', '按预设尺码规则同款同色装箱发货。注意：配码不可与批次保质期/序列号同时启用。'),
      section('五金 / 冻品 / 布匹'),
      toggle('industry.hardware.sub_unit', '副单位', '开启', '关闭', '开启副单位管理，可对一商品两个单位进行管理。如鱼 1 条、1.5 斤（主单位「条」，副单位「斤」）。'),
      section('抖店 / 会员人脸'),
      toggle('industry.douyin.enabled', '抖店', '开启', '关闭', '开启后可前往网店列表添加店铺授权。'),
      toggle('industry.face.enabled', '会员人脸识别', '开启', '关闭', '开启后支持会员人脸识别认证，每次调用将扣减资源包剩余条数。'),
    ],
  },
  company: {
    title: '公司信息',
    fields: [
      text('company.name', '公司名称'),
      text('company.address', '公司地址'),
      text('company.homepage', '公司主页'),
      text('company.contact', '联系人'),
      text('company.phone', '联系电话'),
      text('company.postcode', '邮编'),
      text('company.account_info', '账户信息'),
      text('company.remark', '备注', true),
    ],
  },
};

/** 两个菜单页各管哪些页签：基础设置 = 档案 / 通用 / 行业特性 / 公司信息；单据设置 = 进销存 / 选择商品参数 / 横排打印 */
export const OS_PAGES = {
  s_basic: { menuId: 's_basic', path: '/settings/basic', routeName: 'OsBasic', title: '基础设置', tabs: ['archive', 'general', 'industry', 'company'] },
  s_doc: { menuId: 's_doc', path: '/settings/doc', routeName: 'OsDoc', title: '单据设置', tabs: ['psi', 'product_pick', 'print_rwx'] },
};

/** 取树上某路径的值；缺失回落到 fallback */
export function getPath(tree, path, fallback = undefined) {
  let cur = asObj(tree);
  const keys = path.split('.');
  for (let i = 0; i < keys.length; i += 1) {
    if (cur == null || typeof cur !== 'object' || !(keys[i] in cur)) return fallback;
    cur = cur[keys[i]];
  }
  return cur;
}

export function setPath(tree, path, value) {
  const keys = path.split('.');
  let cur = tree;
  for (let i = 0; i < keys.length - 1; i += 1) {
    if (cur[keys[i]] == null || typeof cur[keys[i]] !== 'object') cur[keys[i]] = {};
    cur = cur[keys[i]];
  }
  cur[keys[keys.length - 1]] = value;
  return tree;
}

export const allFields = (tabIds) => tabIds.flatMap((id) => OS_TABS[id].fields.filter((f) => f.path));

/** 把后端树里本页用到的字段摊平成 { path: 值 }（缺失的路径不出现，保存时也就不会被当成改动） */
export function flattenSettings(tree, tabIds) {
  const out = {};
  for (const f of allFields(tabIds)) {
    const v = getPath(tree, f.path);
    if (v === undefined) continue;
    out[f.path] = f.type === 'checks' ? asArray(v).map(toStr) : f.type === 'number' ? toNum(v) : f.type === 'toggle' ? !!v : v;
  }
  return out;
}

const sameValue = (a, b) => JSON.stringify(a) === JSON.stringify(b);

/** 与基线比较，返回改动过的路径；保存只发这些路径组成的补丁树（不覆盖别页 / 别人刚改的项） */
export function changedPaths(baseline, current) {
  return Object.keys(current).filter((p) => !sameValue(baseline[p], current[p]));
}

export function buildPatch(current, paths) {
  const patch = {};
  for (const p of paths) setPath(patch, p, current[p]);
  return patch;
}

export function validateOs(current) {
  const errors = {};
  const days = current['basic.archive.repurchase_days'];
  if (days !== undefined && (!Number.isFinite(Number(days)) || Number(days) < 0 || Number(days) > 3650)) {
    errors['basic.archive.repurchase_days'] = '请填写 0 ~ 3650 之间的天数';
  }
  return { ok: Object.keys(errors).length === 0, errors };
}

/** 选项值在 select 里可能是数字（小数位），v-model 要与选项同类型 */
export const optionLabel = (field, v) => asArray(field.options).find((o) => o.v === v)?.t ?? toStr(v);
