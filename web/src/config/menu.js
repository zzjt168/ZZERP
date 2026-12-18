// 只取路由 / 菜单要用的元数据（脚本生成，见 scripts/gen-kinds-meta.mjs），不把 api/adapters/* 整包拉进入口
import {
  ADJUST_KINDS, ARCHIVE_KINDS, BACKUP_PAGE, CASH_KINDS, CATEGORY_KINDS, CLOSING_PAGE, COST_RECALC_PAGE, DOC_KINDS, INIT_PAGE,
  OPERATOR_PERM, OS_PAGES, OVERVIEW_PAGE, READ_KINDS, REPORT_KINDS, RETURN_RATE_PAGE, SEAL_PAGE, SMART_BOARDS, STOCK_HISTORY_PAGE,
} from './kindsMeta.js';
import {
  House, Star, Monitor, Goods, User, ShoppingCart, Sell, Box, Wallet, DataAnalysis, Files, UserFilled,
  Setting, Service, Medal, Shop, SetUp, Message, InfoFilled,
} from '@element-plus/icons-vue';

const SALE_WRITE = DOC_KINDS.so.writePerm;
const CUSTOMER_WRITE = 'erp.customers.write';
const SUPPLIER_WRITE = 'erp.suppliers.write';

/**
 * 菜单与路由的单一来源。骨架严格对齐旧版 `zezong/erp_menu.py` 的 FULL_MENU（管家婆 iShop 同款：
 * 常用 / 概况 / 商品 / 客户 / 进货 / 销售 / 库存 / 财务 / 报表 / 档案 / 员工 / 设置 / 服务 / 会员 / 网店 / 组装 / 短信 / 信息 / AI智管），
 * 每组分「列」（业务 / 报表 / 数据处理…），列标题在桌面手风琴里是小标题，窄屏右侧弹层里同样分段。
 *
 * 入口两类：
 *  - view：新版已重写的 Vue 页（商品、销售订单、进货订单、客户、收款单、库存查询、操作员分权、界面设置），直达；
 *  - 其余：新版壳内嵌旧版对应面板（iframe 同源 `/?embed=1#open=<旧版菜单项 id>`，见 views/LegacyHost.vue），登录态共用 zezong_token。
 * 每个菜单项的 `id` 就是旧版 /api/erp/menu 里的项 id；`legacy` 是内嵌时发给旧版 openItem 的 id。
 *
 * title：菜单文案；crumb：面包屑分组名；name：路由名，同时作为 keep-alive 组件名。
 * quick：「+ 新增」直达：to 为目标路由，perms 为任一即可，text 为提示文案；legacyNew 的项以旧版后端菜单的 can_new（按岗位裁剪）为准。
 */

/** 已有新版路径 / 路由名的项（其余内嵌项统一 `/l/<id>`） */
const FIXED = {
  goods_list: { path: '/goods', name: 'Goods', view: true },
  so: { path: '/sales/orders', name: 'SalesOrders', view: true },
  customer_list: { path: '/customers', name: 'Customers', view: true },
  supplier_list: { path: '/suppliers', name: 'Suppliers', view: true },
  stock_query: { path: '/stock', name: 'Stock', view: true },
  customer_recon: { path: '/reports/customer-recon', name: 'CustomerRecon', view: true },
  supplier_recon: { path: '/reports/supplier-recon', name: 'SupplierRecon', view: true },
  overdue_arap: { path: '/reports/overdue', name: 'OverdueArap', view: true },
  operator: { path: '/operators', name: 'Operators', view: true },
};

/** 旧版里同一面板的别名：合并成一个标签，避免同一页开两份 iframe */
const ALIAS = {
  r_stock: 'stock_query',
  r_dist: 'stock_dist',
  r_turn: 'turnover',
  r_stock_hist: 'stock_history',
  r_po_exec: 'po_exec',
  r_so_exec: 'so_exec',
  r_overdue: 'overdue_arap',
  product_purchase_analysis: 'purchase_analysis',
  r_sale_profit: 'r_profit_analysis',
  r_sale_multi: 'r_profit_analysis',
  r_acct_io_old: 'r_cf',
  r_so_track: 'so_exec',
  r_po_track: 'po_exec',
  // 旧版里「新手入门 / 帮助」是同一面板，「资金周转」就是现金流量表
  smart_onboard: 'svc_guide',
  smart_help: 'svc_guide',
  smart_fund_turn: 'r_cf',
};

// 开单类单据（进货订单 / 进货单 / 进货退货单 / 销售单 / 销售退货单）的路径、路由名、「+」都由 DOC_KINDS 派生
for (const k of ['po', 'inbound', 'purchase_return', 'outbound', 'sales_return']) {
  FIXED[k] = { path: DOC_KINDS[k].listPath, name: DOC_KINDS[k].routeName, view: true };
}

// 库存业务单据（移仓 / 盘点 / 库存调整 / 其他入库 / 其他出库）：只读列表是 Vue 页，新建仍走旧版「+」
for (const k of Object.keys(READ_KINDS)) {
  FIXED[k] = { path: READ_KINDS[k].listPath, name: READ_KINDS[k].routeName, view: true };
}

// 档案类（仓库 / 结算账户 / 物流商 / 费用科目 / 收入科目 / 业务员）：列表 + 弹窗新增编辑是 Vue 页
for (const k of Object.keys(ARCHIVE_KINDS)) {
  FIXED[ARCHIVE_KINDS[k].menuId] = { path: ARCHIVE_KINDS[k].listPath, name: ARCHIVE_KINDS[k].routeName, view: true };
}

for (const k of Object.keys(CATEGORY_KINDS)) {
  FIXED[CATEGORY_KINDS[k].menuId] = { path: CATEGORY_KINDS[k].listPath, name: CATEGORY_KINDS[k].routeName, view: true };
}

// 报表类（销售 / 进货分析、明细、日报、排行、仓库库存汇总、利润分析）：路径 / 路由名由 REPORT_KINDS 派生
for (const k of Object.keys(REPORT_KINDS)) {
  FIXED[REPORT_KINDS[k].menuId] = { path: REPORT_KINDS[k].listPath, name: REPORT_KINDS[k].routeName, view: true };
}

// 历史库存查询：按商品查出入库流水
FIXED[STOCK_HISTORY_PAGE.menuId] = { path: STOCK_HISTORY_PAGE.listPath, name: STOCK_HISTORY_PAGE.routeName, view: true };

// 退换货率设置：小表单
FIXED[RETURN_RATE_PAGE.menuId] = { path: RETURN_RATE_PAGE.path, name: RETURN_RATE_PAGE.routeName, view: true };

// 调价单 / 成本调整单（泽众自管，草稿 + 确认两步）
for (const k of Object.keys(ADJUST_KINDS)) {
  FIXED[ADJUST_KINDS[k].menuId] = { path: ADJUST_KINDS[k].listPath, name: ADJUST_KINDS[k].routeName, view: true };
}

// 基础设置 / 单据设置：同一份设置树按页签拆成两页
for (const k of Object.keys(OS_PAGES)) {
  FIXED[OS_PAGES[k].menuId] = { path: OS_PAGES[k].path, name: OS_PAGES[k].routeName, view: true };
}

// AI 智管 / 信息：看板（一份 sections 模型）+ 可操作页（待办 / 汇报 / 新手入门 / AI 录单 / 吸收管家婆）
for (const k of Object.keys(SMART_BOARDS)) {
  FIXED[SMART_BOARDS[k].menuId] = { path: SMART_BOARDS[k].path, name: SMART_BOARDS[k].routeName, view: true };
}
FIXED.smart_todo = { path: '/smart/todo', name: 'SmartTodo', view: true };
FIXED.smart_report = { path: '/smart/report', name: 'SmartReport', view: true };
FIXED.smart_ai_order = { path: '/smart/ai-order', name: 'SmartAiOrder', view: true };
FIXED.svc_guide = { path: '/service/guide', name: 'SvcGuide', view: true };
FIXED.absorb_gjp = { path: '/smart/absorb', name: 'AbsorbGjp', view: true };
FIXED[SEAL_PAGE.menuId] = { path: SEAL_PAGE.path, name: SEAL_PAGE.routeName, view: true };
FIXED.ai_smart = { path: '/ai/smart', name: 'AiSmartCenter', view: true };
FIXED.ai_leader = { path: '/ai/leader', name: 'AIGroupLeader', view: true };
FIXED.ai_customer = { path: '/ai/customer', name: 'AICustomerBusiness', view: true };
FIXED.ai_task = { path: '/ai/task', name: 'AITaskCenter', view: true };
FIXED.ai_agents = { path: '/ai/agents', name: 'AIAgentsCenter', view: true };
FIXED.ai_freefall = { path: '/ai/freefall', name: 'AIFreefallCenter', view: true };
FIXED.ai_ragflow = { path: '/ai/ragflow', name: 'AIRAGFlowCenter', view: true };
FIXED.ai_memory = { path: '/ai/memory', name: 'AIMemoryCenter', view: true };
FIXED.ai_skills = { path: '/ai/skills', name: 'AISkillsCenter', view: true };
FIXED.ai_analytics = { path: '/ai/analytics', name: 'AIAnalyticsCenter', view: true };
FIXED.ai_programming = { path: '/ai/programming', name: 'AIProgrammingCenter', view: true };
FIXED.ai_gate = { path: '/ai/gate', name: 'AIGateCenter', view: true };
FIXED.ai_monitor = { path: '/ai/monitor', name: 'AISystemMonitor', view: true };

// 高危四页（第十三批）：成本重算 / 结存 / 数据备份还原 / 系统初始化；到这里侧栏不再有内嵌旧版项
for (const pg of [COST_RECALC_PAGE, CLOSING_PAGE, BACKUP_PAGE, INIT_PAGE]) {
  FIXED[pg.menuId] = { path: pg.path, name: pg.routeName, view: true };
}

// 资金类单据：路径 / 路由名 / 「+」由 CASH_KINDS 派生
for (const k of Object.keys(CASH_KINDS)) {
  FIXED[CASH_KINDS[k].menuId] = { path: CASH_KINDS[k].listPath, name: CASH_KINDS[k].routeName, view: true };
}

const QUICK = {
  goods_list: { to: { path: '/goods', query: { add: '1' } }, perms: ['erp.products.write', 'erp.archives.write'], text: '新增商品' },
  so: { to: '/sales/orders/new', perms: [SALE_WRITE], text: '新增销售订单' },
  ...Object.fromEntries(
    ['po', 'inbound', 'purchase_return', 'outbound', 'sales_return'].map((k) => [
      k,
      { to: DOC_KINDS[k].newPath, perms: [DOC_KINDS[k].writePerm], text: `新增${DOC_KINDS[k].title}` },
    ]),
  ),
  // 移仓单：列表是库存业务只读列表（Vue），新建走 Vue 开单页（不再进旧版内嵌）
  stock_transfer: { to: DOC_KINDS.stock_transfer.newPath, perms: [DOC_KINDS.stock_transfer.writePerm], text: '新增移仓单' },
  ...Object.fromEntries(
    ['other_in', 'other_out', 'stock_adjust', 'stock_check', 'asm_doc', 'batch_check'].map((k) => [k, { to: DOC_KINDS[k].newPath, perms: [DOC_KINDS[k].writePerm], text: `新增${DOC_KINDS[k].title}` }]),
  ),
  ...Object.fromEntries(
    Object.values(ADJUST_KINDS).map((k) => [k.menuId, { to: { path: k.listPath, query: { add: '1' } }, perms: k.writePerms, text: k.addText }]),
  ),
  customer_list: { to: { path: '/customers', query: { add: '1' } }, perms: [CUSTOMER_WRITE], text: '新增客户' },
  supplier_list: { to: { path: '/suppliers', query: { add: '1' } }, perms: [SUPPLIER_WRITE], text: '新增供应商' },
  ...Object.fromEntries(
    Object.keys(CASH_KINDS).map((k) => [
      CASH_KINDS[k].menuId,
      { to: { path: CASH_KINDS[k].listPath, query: { add: '1' } }, perms: [CASH_KINDS[k].writePerm], text: `新增${CASH_KINDS[k].title}` },
    ]),
  ),
  operator: { to: { path: '/operators', query: { add: '1' } }, perms: [OPERATOR_PERM], text: '新增操作员' },
  // 通用扩展档案（套餐 / 条码 / 协议价 / 会员 / 设备 / 自定义字段 / 短信模板 / 签名）：「+」进列表并弹出新增
  ...Object.fromEntries(
    Object.values(ARCHIVE_KINDS)
      .filter((k) => k.quick)
      .map((k) => [k.menuId, { to: { path: k.listPath, query: { add: '1' } }, perms: [k.writePerm], text: k.addText }]),
  ),
};

/**
 * @param {string} id 旧版菜单项 id
 * @param {string} title 菜单文案
 * @param {boolean} [isNew] 旧版该项带「+ 新增」
 */
function it(id, title, isNew = false) {
  const legacy = ALIAS[id] || id;
  const fixed = FIXED[legacy] || {};
  const path = fixed.path || `/l/${legacy}`;
  const item = { id, title, legacy, view: !!fixed.view, path, name: fixed.name || `L_${legacy}` };
  if (QUICK[id]) item.quick = QUICK[id];
  else if (isNew) item.quick = { to: `${path}/new`, legacyNew: true, text: `新增${title}` };
  return item;
}

const col = (title, items) => ({ title, items });

function group(id, title, icon, columns, extra = {}) {
  return {
    id,
    title,
    crumb: extra.crumb || title,
    icon,
    columns,
    children: columns.flatMap((c) => c.items.map((i) => ({ ...i, colTitle: c.title }))),
    ...extra,
  };
}

const purchaseReports = [
  it('supplier_recon', '供应商对账'), it('r_purchase_trend', '进货走势'), it('purchase_analysis', '进货分析'),
  it('product_purchase_analysis', '商品进货分析'), it('r_purchase_rank', '进货排行报表'), it('r_supplier_rank', '供应商排行报表'),
  it('r_purchase_return_rank', '进货退货排行'), it('r_purchase_detail', '进货明细表'), it('r_po_exec', '进货订单执行表'),
  it('r_open_orders', '未完成订单表'), it('r_inbound_stats', '进货单统计'), it('r_po_track', '进货订单跟踪表'),
];

export const menuConfig = [
  { id: 'home', title: '首页', path: '/', name: 'Home', icon: House, affix: true },
  group('favorites', '常用', Star, [
    col('常用功能', [
      it('history', '经营历程'), it('r_price_track', '价格跟踪报表'), it('stock_query', '库存查询'),
      it('r_overdue', '超期应收应付查询'), it('r_gross_rank', '毛利排行报表'), it('r_open_orders', '未完成订单表'),
      it('r_so_track', '销售订单跟踪表'), it('r_tier', '客户分层管理'), it('r_op_daily', '操作员日报'),
      it('goods_list', '商品信息', true), it('r_psi', '进销存综合分析'), it('r_profit_analysis', '利润分析'),
      it('stock_history', '历史库存查询'), it('po_exec', '进货订单执行表'),
    ]),
  ], { crumb: '常用功能' }),
  { id: 'overview', title: OVERVIEW_PAGE.title, path: OVERVIEW_PAGE.path, name: OVERVIEW_PAGE.routeName, view: true, icon: Monitor },
  group('goods', '商品', Goods, [
    col('', [it('goods_list', '商品信息', true), it('goods_combo', '套餐商品', true)]),
    col('商品管理', [
      it('goods_category', '商品分类'), it('brand', '品牌管理'), it('price_level', '价格等级'), it('price_adjust', '调价单', true),
      it('goods_unit', '商品单位'), it('goods_spec', '商品规格'), it('price_type', '价格类型'), it('goods_nature', '商品性质档案'),
    ]),
    col('条码管理', [it('barcode_mgr', '条码管理', true), it('barcode_map', '条码对照表'), it('barcode_plan', '条码方案')]),
    col('', [it('goods_agree', '商品协议价格管理', true)]),
  ], { crumb: '商品' }),
  group('customer', '客户', User, [
    col('客户', [it('customer_list', '客户', true), it('customer_category', '客户分类')]),
    col('供应商', [it('supplier_list', '供应商', true), it('supplier_category', '供应商分类')]),
  ], { crumb: '客户供应商' }),
  group('purchase', '进货', ShoppingCart, [
    col('进货业务', [it('po', '进货订单', true), it('inbound', '进货单', true), it('purchase_return', '进货退货单', true), it('payment', '付款单', true)]),
    col('进货报表', [it('supplier_recon', '供应商对账'), it('purchase_analysis', '进货分析'), it('po_exec', '进货订单执行表')]),
  ], { crumb: '进货管理' }),
  group('sales', '销售', Sell, [
    col('销售业务', [
      it('so', '销售订单', true), it('outbound', '销售单', true), it('sales_return', '销售退货单', true), it('receipt', '收款单', true),
      it('return_rate', '退换货率设置'), it('contract_seal_new', '合同盖章new'),
    ]),
    col('销售报表', [it('customer_recon', '客户对账'), it('sales_analysis', '销售分析'), it('so_exec', '销售订单执行表')]),
  ], { crumb: '销售管理' }),
  group('inventory', '库存', Box, [
    col('库存业务', [
      it('stock_transfer', '移仓单', true), it('stock_check', '盘点单', true), it('stock_adjust', '库存调整单', true),
      it('cost_adjust', '成本调整单', true), it('other_in', '其他入库单', true), it('other_out', '其他出库单', true),
      it('batch_check', '分量盘点单', true),
    ]),
    col('库存报表', [
      it('stock_query', '库存查询'), it('stock_warning', '库存预警'), it('stock_warn_stats', '库存预警统计'),
      it('negative_stock', '负库存查询'), it('zero_stock', '零库存查询'), it('stock_history', '历史库存查询'),
      it('stock_dist', '库存分布表'), it('warehouse_summary', '仓库库存汇总'), it('rfid', 'RFID报表'),
      it('turnover', '库存周转率报表'), it('stock_aging', '库存库龄分析'), it('stock_abc', '库存ABC分析'),
      it('slow_moving', '滞销/未销售分析'),
    ]),
    col('数据处理', [it('cost_recalc', '成本重算'), it('cost_report', '成本重算报告'), it('closing', '结存')]),
  ], { crumb: '库存管理' }),
  group('finance', '财务', Wallet, [
    col('财务业务', [
      it('receipt', '收款单', true), it('payment', '付款单', true), it('other_expense', '其他费用单', true),
      it('other_income', '其他收入单', true), it('voucher', '会计凭证', true), it('transfer', '账户转款单', true),
      it('acct_adjust', '账户调整单', true),
    ]),
    col('单据报表', [it('doc_stats', '单据综合统计'), it('drafts', '业务草稿'), it('history', '经营历程')]),
  ], { crumb: '财务管理' }),
  group('reports', '报表', DataAnalysis, [
    col('进货', purchaseReports),
    col('销售', [
      it('customer_recon', '客户对账'), it('r_sales_daily', '销售日报'), it('sales_analysis', '销售分析'),
      it('product_sales_analysis', '商品销售分析'), it('customer_sales_analysis', '客户销售分析'), it('r_sales_rank', '销售排行报表'),
      it('r_customer_rank', '客户排行报表'), it('r_gross_rank', '毛利排行报表'), it('r_return_rank', '销售退货排行'),
      it('r_purchase_return_rank', '进货退货排行'), it('r_sales_detail', '销售明细表'), it('r_outbound_stats', '销售单统计'),
      it('r_so_exec', '销售订单执行表'), it('r_open_orders', '未完成订单表'), it('r_sales_perf', '业务员业绩分析'),
      it('r_sale_profit', '销售利润分析'), it('r_sale_multi', '销售综合统计'), it('r_repurchase', '复购率统计'),
      it('r_dist_analysis', '铺货分析'), it('r_so_track', '销售订单跟踪表'),
    ]),
    col('库存', [
      it('r_stock', '库存查询'), it('stock_warning', '库存预警'), it('stock_warn_stats', '库存预警统计'),
      it('negative_stock', '负库存查询'), it('zero_stock', '零库存查询'), it('r_stock_hist', '历史库存查询'),
      it('r_transfer', '移仓单统计'), it('r_other_in_stats', '其他入库单统计'), it('r_other_out_stats', '其他出库单统计'),
      it('r_dist', '库存分布表'), it('r_turn', '库存周转率报表'), it('stock_aging', '库存库龄分析'),
      it('stock_abc', '库存ABC分析'), it('slow_moving', '滞销/未销售分析'), it('rfid', 'RFID报表'),
      it('cost_report', '成本重算报告'),
    ]),
    col('财务', [
      it('r_balance', '资产负债表'), it('r_pl', '利润表'), it('r_cf', '现金流量表'), it('r_partner_stats', '往来统计'),
      it('r_profit_analysis', '利润分析'), it('r_sale_profit', '销售利润分析'), it('r_acct_io_old', '账户收支分析(旧)'),
      it('r_overdue', '超期应收应付查询'), it('r_receipt_stats', '收款统计'), it('r_payment_stats', '付款统计'),
      it('r_expense', '费用报表'), it('r_income', '收入报表'), it('r_paytong', '支付通对账单'),
    ]),
    col('业务报表', [
      it('drafts', '业务草稿'), it('history', '经营历程'), it('doc_stats', '单据综合统计'), it('r_psi', '进销存综合分析'),
      it('r_op_daily', '操作员日报'), it('r_price_track', '价格跟踪报表'), it('r_tier', '客户分层管理'),
      it('r_share_hist', '分享历史'), it('r_gift', '赠品报表'), it('r_customer_analysis', '客户分析报表'),
      it('asm_stats', '拆装单统计'),
    ]),
  ], { crumb: '报表中心' }),
  group('archive', '档案', Files, [
    col('科目档案', [it('a_settle', '结算账户'), it('a_expense', '费用科目'), it('a_income', '收入科目'), it('a_acct', '会计科目')]),
    col('其他档案', [it('a_wh', '仓库档案'), it('a_logistics', '物流商档案'), it('a_addr', '地址管理')]),
  ], { crumb: '档案' }),
  group('staff', '员工', UserFilled, [col('员工管理', [it('operator', '操作员'), it('salesperson', '业务员')])], { crumb: '员工管理' }),
  group('settings', '设置', Setting, [
    col('系统设置', [
      it('s_basic', '基础设置'), it('s_doc', '单据设置'), it('s_device', '设备管理', true), it('s_migrate', '跨账套迁移及打印模板', true),
      { id: 'ui_settings', title: '界面设置（字号）', legacy: '', view: true, path: '/settings', name: 'Settings' },
    ]),
    col('其他管理', [it('s_init', '系统初始化'), it('s_backup', '数据备份/还原')]),
    col('个性化设置', [it('s_fields', '自定义字段', true)]),
  ], { crumb: '系统设置' }),
  group('service', '服务', Service, [col('服务', [it('svc_buy', '购买/续期/加用户'), it('svc_mall', '官方商城'), it('svc_guide', '新手入门')])], { crumb: '服务' }),
  group('member', '会员', Medal, [col('会员', [it('member_levels', '会员', true)])], { crumb: '会员信息' }),
  group('webshop', '网店', Shop, [
    col('网店业务', [it('ws_order', '网店订单', true), it('ws_after', '网店售后单', true), it('ws_out', '网店出库单', true), it('ws_in', '网店入库单', true)]),
    col('基础设置', [it('ws_list', '网店列表', true), it('ws_map', '商品下载与对应', true)]),
  ], { crumb: '网店' }),
  group('assembly', '组装', SetUp, [
    col('组装业务', [it('asm_doc', '拆装单', true)]),
    col('组装报表', [it('asm_stats', '拆装单统计')]),
  ], { crumb: '组装' }),
  group('sms', '短信', Message, [
    col('短信业务', [
      it('sms_mass', '群发短信', true), it('sms_push', '短信推送', true), it('sms_sign', '签名管理', true),
      it('sms_tpl', '正文模板管理', true), it('sms_pkg', '短信套餐'), it('sms_set', '短信设置'),
    ]),
    col('短信报表', [it('sms_vol', '短信发送量统计'), it('sms_detail', '短信发送明细')]),
  ], { crumb: '短信' }),
  group('info', '信息', InfoFilled, [col('单据同步', [it('gjp_sync_passthru', '单据同步穿透')])], { crumb: '信息' }),
  // AI智管：企业AI系统 - 12大核心模块
  // 一、核心指挥中枢
  group('ai_leader', 'AI总管', Monitor, [col('核心功能', [it('ai_leader_dialog', '对话交互', true), it('ai_leader_advisor', '经营参谋', true), it('ai_leader_command', '司令台', true), it('ai_leader_center', 'AI组织中枢', true), it('ai_leader_goal', '经营目标', true), it('ai_leader_approve', '决策审批', true)])], { crumb: 'AI总管', path: '/ai/leader', name: 'AIGroupLeader', view: true }),
  group('ai_customer', 'AI客户宝', Monitor, [
    col('销售业务', [
      it('ai_customer_dashboard', '销售驾驶舱', true),
      it('ai_customer_acquire', '新客户开发', true),
      it('ai_customer_wechat', '企业微信', true),
      it('ai_customer_grading', '客户分级', true),
      it('ai_customer_activate', '老客户激活', true),
      it('ai_customer_reply', '智能回复', true),
      it('ai_customer_followup', '智能跟进', true),
      it('ai_customer_recommend', '产品推荐', true),
      it('ai_customer_sales', '销售作战', true),
      it('ai_customer_quote', '报价成交', true),
      it('ai_customer_order', 'AI助手录单', true),
      it('ai_customer_profit', '销售利润', true),
      // ← 新增：ZZMarketing 营销网关
      { 
        id: 'ai_customer_marketing', 
        title: 'ZZMarketing营销网关', 
        legacy: '', 
        view: true, 
        path: '/ai/customer/marketing', 
        name: 'ZZMarketing',
        // 权限控制：erp.marketing.read(读取), erp.marketing.write(读写)
        perms: ['erp.marketing.read', 'erp.marketing.write']
      },
      // ← 新增：商业测试中心
      { 
        id: 'ai_customer_commercial_testing', 
        title: '📦 商业测试中心', 
        legacy: '', 
        view: true, 
        path: '/ai/customer/commercial-testing', 
        name: 'CommercialTestingCenter',
        // 权限控制：erp.marketing.read(读取), erp.marketing.write(读写)
        perms: ['erp.marketing.read', 'erp.marketing.write']
      },
    ]),
  ], { crumb: 'AI客户宝', path: '/ai/customer', name: 'AICustomerBusiness', view: true }),
  
  // 二、任务执行体系
  group('ai_task', '任务中心', Monitor, [col('任务管理', [it('ai_task_todo', '我的待办', true), it('ai_task_execute', 'AI执行任务', true), it('ai_task_cron', '定时任务', true), it('ai_task_report', '工作汇报', true), it('ai_task_accept', '任务验收', true), it('ai_task_message', '消息中心', true)])], { crumb: '任务中心', path: '/ai/task', name: 'AITaskCenter', view: true }),
  group('ai_agents', 'Agents智能体', Monitor, [col('智能体中心', [it('ai_agents_sales', 'AI销售员', true), it('ai_agents_purchase', 'AI采购员', true), it('ai_agents_order', 'AI跟单员', true), it('ai_agents_operation', 'AI运营员', true), it('ai_agents_accounting', 'AI财务员', true), it('ai_agents_manage', 'AI员工管理', true)])], { crumb: 'Agents', path: '/ai/agents', name: 'AIAgentsCenter', view: true }),
  group('ai_freefall', 'Freefall操作中心', Monitor, [col('电脑操作', [it('ai_freefall_mac', 'Mac电脑管理', true), it('ai_freefall_windows', 'Windows电脑管理', true), it('ai_freefall_browser', '浏览器操作', true), it('ai_freefall_app', '软件操作', true), it('ai_freefall_record', '执行记录', true)])], { crumb: 'Freefall', path: '/ai/freefall', name: 'AIFreefallCenter', view: true }),
  
  // 三、知识与成长体系
  group('ai_ragflow', 'RAGFlow知识中心', Monitor, [col('知识库管理', [it('ai_ragflow_company', '企业知识库', true), it('ai_ragflow_product', '产品知识库', true), it('ai_ragflow_draw', '技术图纸库', true), it('ai_ragflow_sales', '销售知识库', true), it('ai_ragflow_industry', '行业知识库', true)])], { crumb: 'RAGFlow', path: '/ai/ragflow', name: 'AIRAGFlowCenter', view: true }),
  group('ai_memory', 'Memory记忆中心', Monitor, [col('记忆管理', [it('ai_memory_long', '企业长期记忆', true), it('ai_memory_customer', '客户习惯记忆', true), it('ai_memory_decision', '历史决策记忆', true), it('ai_memory_success', '成功经验', true), it('ai_memory_fail', '失败教训', true)])], { crumb: 'Memory', path: '/ai/memory', name: 'AIMemoryCenter', view: true }),
  group('ai_skills', 'Skills技能中心', Monitor, [col('技能管理', [it('ai_skills_acquire', '获客技能', true), it('ai_skills_sale', '销售技能', true), it('ai_skills_quote', '报价技能', true), it('ai_skills_order', '跟单技能', true), it('ai_skills_office', '办公技能', true)])], { crumb: 'Skills', path: '/ai/skills', name: 'AISkillsCenter', view: true }),
  
  // 四、经营决策体系
  group('ai_analytics', '数据分析中心', Monitor, [col('数据分析', [it('ai_analytics_sale', '销售分析', true), it('ai_analytics_profit', '利润分析', true), it('ai_analytics_risk', '资金风控', true), it('ai_analytics_turn', '资金周转', true), it('ai_analytics_efficiency', '人效薪酬', true), it('ai_analytics_diagnosis', '经营问题诊断', true)])], { crumb: '数据分析', path: '/ai/analytics', name: 'AIAnalyticsCenter', view: true }),
  
  // 五、技术与基础设施
  group('ai_programming', 'Coder编程中心', Monitor, [col('开发工具', [it('ai_programming_opencode', 'OpenCode', true), it('ai_programming_codex', 'Codex', true), it('ai_programming_github', 'GitHub仓库', true), it('ai_programming_task', '开发任务', true), it('ai_programming_deploy', '测试部署', true), it('ai_programming_absorb', '吸收管家婆', true)])], { crumb: 'Coder', path: '/ai/programming', name: 'AIProgrammingCenter', view: true }),
  group('ai_gate', 'Gate模型网关', Monitor, [col('模型管理', [it('ai_gate_cloud', '云端模型', true), it('ai_gate_local', '本地模型', true), it('ai_gate_api', 'API管理', true), it('ai_gate_schedule', '模型智能调度', true), it('ai_gate_cost', 'AI费用控制', true)])], { crumb: 'Gate', path: '/ai/gate', name: 'AIGateCenter', view: true }),
  group('ai_monitor', '系统运行监控', Monitor, [col('系统监控', [it('ai_monitor_status', '服务运行状态', true), it('ai_monitor_erp', 'ERP数据连接', true), it('ai_monitor_mcp', 'MCP工具管理', true), it('ai_monitor_external', '外部系统连接', true), it('ai_monitor_security', '安全权限管理', true), it('ai_monitor_alert', '异常报警', true), it('ai_monitor_log', '操作日志', true), it('ai_monitor_help', '帮助中心', true)])], { crumb: '系统监控', path: '/ai/monitor', name: 'AISystemMonitor', view: true }),
  
  // AI智管：新旧版共存（MobileGroup 只读 ai_smart 分组，用于窄屏入口）
  // 包含完整的十二大核心模块（AI总管、AI客户宝、任务中心、Agents、Freefall、RAGFlow、Memory、Skills、数据分析、编程中心、Gate、系统监控）
  group('ai_smart', 'AI智管', Monitor, [
    col('核心指挥中枢', [
      { id: 'ai_smart_home', title: 'AI智管首页', legacy: '', view: true, path: '/ai/smart', name: 'AiSmartCenter' },
      { id: 'ai_leader', title: 'AI总管', legacy: '', view: true, path: '/ai/leader', name: 'AIGroupLeader' },
      { id: 'ai_customer', title: 'AI客户宝', legacy: '', view: true, path: '/ai/customer', name: 'AICustomerBusiness' },
    ]),
    col('任务执行体系', [
      { id: 'ai_task', title: '任务中心', legacy: '', view: true, path: '/ai/task', name: 'AITaskCenter' },
      { id: 'ai_agents', title: 'Agents智能体', legacy: '', view: true, path: '/ai/agents', name: 'AIAgentsCenter' },
      { id: 'ai_freefall', title: 'Freefall操作中心', legacy: '', view: true, path: '/ai/freefall', name: 'AIFreefallCenter' },
    ]),
    col('知识与成长体系', [
      { id: 'ai_ragflow', title: 'RAGFlow知识中心', legacy: '', view: true, path: '/ai/ragflow', name: 'AIRAGFlowCenter' },
      { id: 'ai_memory', title: 'Memory记忆中心', legacy: '', view: true, path: '/ai/memory', name: 'AIMemoryCenter' },
      { id: 'ai_skills', title: 'Skills技能中心', legacy: '', view: true, path: '/ai/skills', name: 'AISkillsCenter' },
    ]),
    col('经营决策体系', [
      { id: 'ai_analytics', title: '数据分析中心', legacy: '', view: true, path: '/ai/analytics', name: 'AIAnalyticsCenter' },
    ]),
    col('技术与基础设施', [
      { id: 'ai_programming', title: 'Coder编程中心', legacy: '', view: true, path: '/ai/programming', name: 'AIProgrammingCenter' },
      { id: 'ai_gate', title: 'Gate模型网关', legacy: '', view: true, path: '/ai/gate', name: 'AIGateCenter' },
      { id: 'ai_monitor', title: '系统运行监控', legacy: '', view: true, path: '/ai/monitor', name: 'AISystemMonitor' },
    ]),
  ], { crumb: 'AI智管', path: '/ai/smart', name: 'AiSmartCenter', view: true }),
];

/** 旧版内嵌路径的 key 约定：同一组内同 id 可能出现在不同列（如「报表」里 r_open_orders 两次），用 组/列序号/id 区分 */
export function itemKey(g, ci, i) {
  return `${g.id}/${ci}/${i.id}`;
}

/** 菜单里所有去重后的「路径 → 项」（路由表用）；`/new` 变体由 newPathOf 派生 */
export function routeItems() {
  const seen = new Map();
  for (const m of menuConfig) {
    if (m.children) {
      for (const c of m.children) if (!seen.has(c.path)) seen.set(c.path, { ...c, crumb: m.crumb });
    } else if (!seen.has(m.path)) {
      seen.set(m.path, { ...m, view: !!m.view });
    }
  }
  return [...seen.values()];
}

export function flatMenuItems() {
  const out = [];
  for (const m of menuConfig) {
    if (m.children) m.children.forEach((c) => out.push({ ...c, crumb: m.crumb }));
    else out.push({ ...m });
  }
  return out;
}

/** 按路由名取菜单项上的一级直达创建配置（首页卡片与侧栏「+」共用同一份目标 / 权限） */
export function quickOf(name) {
  return flatMenuItems().find((i) => i.name === name && i.quick && !i.quick.legacyNew)?.quick || null;
}

/** perms 为任一即可；未配 perms 视为放行 */
export function quickAllowed(quick, can) {
  return !!quick && (!quick.perms || quick.perms.some((p) => can(p)));
}

/**
 * 按旧版后端 /api/erp/menu 的按岗位裁剪结果收敛新版菜单：
 * 组或项不在后端返回里 → 隐藏（与旧版同权限）；旧版项的 +新增 以后端 can_new 为准。
 * navs 取不到（接口失败 / 老后端）时原样返回，不让菜单变空。
 */
export function filterMenuByBackend(groups, navs) {
  if (!Array.isArray(navs) || !navs.length) return groups;
  const byNav = new Map(navs.map((n) => [n.id, n]));
  const allOk = new Map();
  for (const n of navs) for (const c of n.columns || []) for (const i of c.items || []) if (!i.hidden && !allOk.has(i.id)) allOk.set(i.id, i);
  const out = [];
  for (const g of groups) {
    if (!g.columns) {
      out.push(g);
      continue;
    }
    const nav = byNav.get(g.id);
    if (!nav && g.id !== 'favorites') continue;
    const ok = new Map();
    for (const c of (nav && nav.columns) || []) for (const i of c.items || []) if (!i.hidden) ok.set(i.id, i);
    // 「常用」在旧版后端没有自己的列，里面的项是别组的快捷方式：只要用户在任一组能看到就保留
    const visible = (i) => (g.id === 'favorites' ? allOk.has(i.id) : ok.has(i.id));
    const columns = g.columns
      .map((c) => ({
        ...c,
        items: c.items
          .filter((i) => (i.view && !i.legacy) || visible(i))
          .map((i) => {
            if (!i.quick || !i.quick.legacyNew) return i;
            const be = ok.get(i.id) || (g.id === 'favorites' ? allOk.get(i.id) : null);
            return be && be.can_new ? i : { ...i, quick: undefined };
          }),
      }))
      .filter((c) => c.items.length);
    if (!columns.length) continue;
    out.push({ ...g, columns, children: columns.flatMap((c) => c.items.map((i) => ({ ...i, colTitle: c.title }))) });
  }
  return out;
}
