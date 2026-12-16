// 窄屏（<1024）管家婆 iShop 式壳的配置与纯函数：首页四宫格 / 快捷功能、报表中心分组、我的入口、功能说明文案。
// 菜单项一律按 id 从 menuStore.groups（已按岗位裁剪）里查，查不到（无权限 / 已下线）就不出现，不造假入口。

/** 首页四宫格 → 功能分组页 /m/group/:id */
export const GROUP_GRID = [
  { id: 'purchase', label: '进货' },
  { id: 'sales', label: '销售' },
  { id: 'inventory', label: '库存' },
  { id: 'finance', label: '财务' },
];

/** 快捷功能默认项（菜单项 id）；「编辑」可改，按账号存本机 */
export const QUICK_DEFAULT = [
  'inbound', 'outbound', 'customer_recon', 'po', 'so', 'stock_query', 'goods_list', 'r_price_track', 'overview', 'history', 'r_profit_analysis',
];

/** 快捷功能里的别名标题（管家婆首页的叫法；指向的仍是同一个泽众页：往来欠款 = 客户对账） */
export const QUICK_TITLE = { customer_recon: '往来欠款', goods_list: '商品', overview: '经营概况' };

/** 快捷功能里能显示「最近金额」的单据：菜单项 id → 后端单据类型 + 前缀文案（金额取最近一张非草稿单据的合计） */
export const QUICK_RECENT = {
  inbound: { type: 'inbound', label: '最近进货' },
  outbound: { type: 'outbound', label: '最近批发' },
  po: { type: 'po', label: '最近进货预订' },
  so: { type: 'so', label: '最近销售预订' },
  sales_return: { type: 'sales_return', label: '最近销退' },
  purchase_return: { type: 'purchase_return', label: '最近进退' },
};

/** 快捷功能可选范围（编辑弹窗里的候选）：高频单据 + 对账 */
export const QUICK_POOL = [
  'inbound', 'outbound', 'po', 'so', 'purchase_return', 'sales_return', 'receipt', 'payment',
  'customer_recon', 'supplier_recon', 'stock_query', 'goods_list', 'customer_list', 'supplier_list',
  'r_price_track', 'overview', 'history', 'r_profit_analysis', 'r_gift', 'drafts', 'warehouse_summary', 'r_pl', 'r_balance', 'r_cf',
];

/** 一句话说明（管家婆列表行第二行）；没写的项不显示第二行，不编造 */
export const ITEM_DESC = {
  overview: '全维度综合分析，体检企业经营情况',
  purchase_analysis: '从时间、商品、供应商等维度分析进货情况',
  supplier_recon: '查询与供应商之间的往来账款情况',
  r_purchase_rank: '按商品排名，看进货量与进货金额',
  r_purchase_detail: '逐笔查看进货单据的商品明细',
  po_exec: '跟踪进货订单的到货与执行进度',
  r_sales_daily: '从不同时间维度，查询企业销售流水',
  sales_analysis: '从商品、客户、业务员等维度分析销售情况',
  r_sale_multi: '从商品、仓库等多维度分析销售情况',
  customer_recon: '查询与客户之间的往来账款情况',
  r_repurchase: '查询哪些商品被多次购买',
  r_sales_rank: '按商品排名，看销量与销售额',
  r_gross_rank: '按毛利从高到低排名',
  r_sales_detail: '逐笔查看销售单据的商品明细',
  r_so_exec: '跟踪销售订单的发货与执行进度',
  r_stock: '按商品 × 仓库查看实际库存与可用库存',
  stock_warning: '库存低于预警线的商品',
  negative_stock: '账面库存为负的商品，需要尽快核对',
  r_stock_hist: '按日期回看某天的库存',
  r_dist: '各仓库的库存分布情况',
  r_turn: '库存周转快慢，找出积压',
  stock_aging: '按入库时间分析库存库龄',
  r_balance: '企业资产、负债与权益一览',
  r_pl: '一段时间的收入、成本、费用与利润',
  r_cf: '现金流入流出与结存',
  r_partner_stats: '客户、供应商的往来汇总',
  r_overdue: '超过账期仍未收付的往来款项',
  r_receipt_stats: '按时间、客户统计收款情况',
  r_payment_stats: '按时间、供应商统计付款情况',
  customer_list: '客户资料、应收余额',
  supplier_list: '供应商资料、应付余额',
  goods_list: '商品资料、价格、库存',
  stock_query: '按仓库查实际库存与可用库存',
  inbound: '向供应商进货入库',
  outbound: '向客户销售出库',
  po: '向供应商下订单，到货后转进货单',
  so: '客户下订单，发货后转销售单',
  receipt: '登记客户回款',
  payment: '登记付供应商的款项',
  operator: '员工、账号与岗位权限',
  s_basic: '公司信息、通用选项',
  s_doc: '单据与打印版式',
  svc_guide: '新手入门与使用帮助',
  smart_advisor: '经营参谋：用 AI 找问题、给方向',
  warehouse_summary: '按仓库汇总库存数量和金额',
  rfid: '查询 RFID 标签的出入库情况及最终状态',
  r_profit_analysis: '分析不同商品、客户、业务员产生的利润',
  r_expense: '查询不同费用科目产生的费用金额',
  r_income: '查询不同收入科目产生的收入金额',
  r_price_track: '查询进货、销售跟踪价情况',
  r_gift: '查询进货、销售赠品情况',
  history: '记录系统所产生的所有过账审核的单据',
  drafts: '还没审核过账的单据草稿',
};

/** 报表中心分组（对标管家婆「经营概况 / 进货 / 销售 / 库存 / 财务」）；ids 是菜单项 id，查不到的自动略过 */
export const REPORT_CENTER = [
  { title: '', ids: ['overview'] },
  { title: '进货', ids: ['purchase_analysis', 'supplier_recon', 'r_purchase_rank', 'r_purchase_detail', 'po_exec'] },
  { title: '销售', ids: ['r_sales_daily', 'sales_analysis', 'r_sale_multi', 'customer_recon', 'r_repurchase', 'r_sales_rank', 'r_gross_rank', 'r_sales_detail', 'r_so_exec'] },
  { title: '库存', ids: ['warehouse_summary', 'r_stock', 'r_stock_hist', 'r_dist', 'r_turn', 'rfid', 'stock_warning', 'negative_stock', 'stock_aging'] },
  { title: '财务', ids: ['r_pl', 'r_balance', 'r_profit_analysis', 'r_cf', 'r_expense', 'r_income', 'r_partner_stats', 'r_overdue', 'r_receipt_stats', 'r_payment_stats'] },
  { title: '业务', ids: ['r_price_track', 'r_gift', 'history', 'drafts'] },
];

/** 「我的」入口列表：to 为路由（/m/group/:id 为功能分组页）；perm 为所需权限（无权限不显示）；
 *  menuId 的项没有固定路由，取菜单（已按岗位裁剪）里同 id 项的路径，菜单里没有就不出现 */
export const ME_ENTRIES = [
  { key: 'operator', title: '员工账号/权限', desc: '员工，岗位，账号，权限', to: '/operators', perm: 'erp.operators' },
  { key: 'archive', title: '基础档案', desc: '商品，仓库，结算账户', to: '/m/group/archive' },
  { key: 'settings', title: '系统设置', desc: '基础设置，单据设置，备份', to: '/m/group/settings' },
  { key: 'audit', title: '审核中心', desc: '销售，进货等单据审核', menuId: 'drafts' },
  { key: 'ui', title: '字体与账号安全', desc: '字体大小，修改密码，添加到主屏幕', to: '/settings' },
  { key: 'help', title: '帮助中心', desc: '新手入门，使用帮助', to: '/service/guide' },
  { key: 'smart', title: 'AI 智管', desc: 'AI总管，待办，汇报，经营参谋', to: '/m/group/ai_smart' },
  { key: 'service', title: '服务', desc: '购买续期，官方商城', to: '/m/group/service' },
];

/** 把菜单组（menuStore.groups）打平成 id → 菜单项；同 id 多处出现取第一处；顶层单项（首页 / 概况）也收 */
export function indexItems(groups) {
  const map = new Map();
  for (const g of groups || []) {
    if (g.children) {
      for (const c of g.children) if (!map.has(c.id)) map.set(c.id, c);
    } else if (g.id && !map.has(g.id)) map.set(g.id, g);
  }
  return map;
}

/** 「我的」入口：按权限 / 菜单裁剪后的 [{ key, title, desc, to }]；can 为权限判定函数 */
export function meEntries(groups, can, entries = ME_ENTRIES) {
  const idx = indexItems(groups);
  return entries
    .filter((e) => !e.perm || can(e.perm))
    .map((e) => ({ key: e.key, title: e.title, desc: e.desc, to: e.to || (idx.get(e.menuId) || {}).path }))
    .filter((e) => e.to);
}

/** 报表中心：按配置分组，取菜单里存在的项；空组不出 */
export function reportSections(groups, center = REPORT_CENTER) {
  const idx = indexItems(groups);
  return center
    .map((s) => ({ title: s.title, items: s.ids.map((id) => idx.get(id)).filter(Boolean).map((it) => ({ ...it, desc: ITEM_DESC[it.id] || '' })) }))
    .filter((s) => s.items.length);
}

/** 快捷功能：保存的 id 列表（无则默认）→ 菜单项；查不到的略过 */
export function quickItems(groups, ids) {
  const idx = indexItems(groups);
  const list = Array.isArray(ids) && ids.length ? ids : QUICK_DEFAULT;
  return list.map((id) => idx.get(id)).filter(Boolean).map((it) => (QUICK_TITLE[it.id] ? { ...it, title: QUICK_TITLE[it.id] } : it));
}

/** 功能搜索（首页搜索框）：标题包含关键字即命中，最多 limit 条；同路径去重 */
export function searchFunctions(groups, keyword, limit = 12) {
  const kw = String(keyword || '').trim().toLowerCase();
  if (!kw) return [];
  const seen = new Set();
  const out = [];
  for (const g of groups || []) {
    for (const c of g.children || []) {
      if (!String(c.title).toLowerCase().includes(kw) || seen.has(c.path)) continue;
      seen.add(c.path);
      out.push({ ...c, groupTitle: g.title });
      if (out.length >= limit) return out;
    }
  }
  return out;
}

/** 一个功能分组页的分段：列标题 + 项（带说明）；`reports` 等大组原样按列分 */
export function groupSections(group) {
  if (!group || !group.columns) return [];
  return group.columns.map((c) => ({ title: c.title, items: c.items.map((it) => ({ ...it, desc: ITEM_DESC[it.id] || '' })) }));
}

/** 最近一张「非草稿 / 非作废」单据（后端按单据日期倒序）；没有返回 null */
export function latestPosted(rows) {
  return (rows || []).find((r) => r && r.phase !== 'draft' && r.phase !== 'void') || null;
}
