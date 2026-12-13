import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { menuConfig, routeItems, itemKey, filterMenuByBackend, quickOf } from './menu.js';
import { buildEmbedSrc } from '../utils/legacyUrl.js';

const legacy = JSON.parse(readFileSync(new URL('./fixtures/legacy-menu.json', import.meta.url), 'utf8'));
const gOf = (id) => menuConfig.find((m) => m.id === id);

test('旧版 FULL_MENU 的每个一级组都在新版侧栏里（可点、无遗漏）', () => {
  for (const lg of legacy) {
    if (lg.id === 'favorites' || lg.id === 'overview') {
      assert.ok(gOf(lg.id), `缺一级项 ${lg.title}`);
      continue;
    }
    assert.ok(gOf(lg.id), `缺一级组 ${lg.id} ${lg.title}`);
    assert.equal(gOf(lg.id).title, lg.title, `一级组文案 ${lg.id}`);
  }
});

test('旧版每个菜单项都挂在新版同名组 / 同名列下，文案一致，旧版带「+ 新增」的新版也带', () => {
  for (const lg of legacy) {
    const g = gOf(lg.id);
    if (!g || !g.columns) continue;
    for (const lc of lg.columns) {
      for (const li of lc.items) {
        const hit = g.children.find((c) => c.id === li.id);
        assert.ok(hit, `缺：${lg.title} / ${lc.title || '·'} / ${li.title} (${li.id})`);
        assert.equal(hit.title, li.title, `文案：${li.id}`);
        if (li.can_new) assert.ok(hit.quick, `缺「+ 新增」：${lg.title} / ${li.title}`);
      }
      const col = g.columns.find((c) => c.title === lc.title && c.items.some((i) => lc.items.some((l) => l.id === i.id)));
      assert.ok(col, `列名未对齐：${lg.title} / ${lc.title}`);
    }
  }
});

test('常用 = 管家婆「常用功能」14 项；每项都能在别的组里找到同 id', () => {
  const fav = gOf('favorites');
  assert.equal(fav.children.length, 14);
  const others = menuConfig.filter((m) => m.id !== 'favorites' && m.children).flatMap((m) => m.children.map((c) => c.id));
  for (const f of fav.children) assert.ok(others.includes(f.id), `常用里的 ${f.id} 不在任何业务组`);
});

test('菜单项 key 在组内唯一；同一路径对应同一路由名（路由不重复注册）', () => {
  for (const g of menuConfig.filter((m) => m.columns)) {
    const keys = g.columns.flatMap((c, ci) => c.items.map((i) => itemKey(g, ci, i)));
    assert.equal(new Set(keys).size, keys.length, `${g.id} 内 key 重复`);
  }
  const byPath = new Map();
  for (const m of menuConfig) {
    for (const c of m.children || [m]) {
      const prev = byPath.get(c.path);
      if (prev) assert.equal(prev, c.name, `${c.path} 对应了两个路由名`);
      byPath.set(c.path, c.name);
    }
  }
  const names = routeItems().map((r) => r.name);
  assert.equal(new Set(names).size, names.length, '路由名重复');
});

test('已重写的 Vue 页直达：商品 / 客户 / 销售订单 / 进货订单 / 收款单 / 库存查询 / 界面设置；其余走旧版内嵌', () => {
  const all = menuConfig.flatMap((m) => m.children || [m]);
  const pv = (id) => [...new Set(all.filter((c) => c.id === id).map((c) => `${c.path}|${c.view}`))];
  assert.deepEqual(all.filter((c) => c.id === 'goods_list').map((c) => [c.path, c.view]), [['/goods', true], ['/goods', true]]);
  assert.deepEqual(pv('so'), ['/sales/orders|true']);
  assert.deepEqual(pv('po'), ['/purchase/orders|true']);
  assert.deepEqual(pv('customer_list'), ['/customers|true']);
  assert.deepEqual(pv('receipt'), ['/receipts|true']);
  assert.deepEqual(pv('stock_query'), ['/stock|true']);
  assert.deepEqual(pv('supplier_list'), ['/suppliers|true']);
  assert.deepEqual(pv('inbound'), ['/purchase/inbound|true']);
  assert.deepEqual(pv('purchase_return'), ['/purchase/returns|true']);
  assert.deepEqual(pv('outbound'), ['/sales/outbound|true']);
  assert.deepEqual(pv('sales_return'), ['/sales/returns|true']);
  assert.equal(quickOf('Outbound').to, '/sales/outbound/new');
  assert.equal(quickOf('SalesReturns').perms[0], 'erp.sales.return');
  assert.equal(quickOf('Suppliers').to.path, '/suppliers');
  assert.deepEqual(pv('payment'), ['/payments|true']);
  for (const [id, path] of [['sales_analysis', '/reports/sales'], ['purchase_analysis', '/reports/purchase'], ['r_sales_detail', '/reports/sales-detail'], ['r_purchase_detail', '/reports/purchase-detail'], ['r_sales_daily', '/reports/sales-daily'], ['r_sales_rank', '/reports/sales-rank'], ['warehouse_summary', '/stock/warehouse-summary'], ['r_profit_analysis', '/reports/profit']]) {
    assert.deepEqual(pv(id), [`${path}|true`], `报表 ${id} 应是 Vue 页`);
  }
  assert.deepEqual(pv('other_expense'), ['/finance/other-expense|true']);
  assert.deepEqual(pv('other_income'), ['/finance/other-income|true']);
  assert.deepEqual(pv('transfer'), ['/finance/transfer|true']);
  assert.equal(quickOf('Transfer').to.query.add, '1');
  assert.equal(quickOf('OtherExpense').perms[0], 'erp.finance.write');
  assert.deepEqual(pv('customer_recon'), ['/reports/customer-recon|true']);
  assert.deepEqual(pv('supplier_recon'), ['/reports/supplier-recon|true']);
  assert.deepEqual([...new Set(all.filter((c) => c.title === '超期应收应付查询').map((c) => `${c.path}|${c.view}`))], ['/reports/overdue|true'], '常用 / 报表里的超期应收应付是同一页');
  assert.deepEqual(pv('operator'), ['/operators|true'], '操作员直达 Vue 页，不再内嵌旧版（旧版内嵌会落到旧版首页）');
  assert.equal(quickOf('Operators').to.path, '/operators');
  assert.deepEqual(quickOf('Operators').perms, ['erp.operators']);
  assert.deepEqual(pv('stock_transfer'), ['/stock/transfer|true']);
  assert.deepEqual(pv('history'), ['/history|true']);
  for (const [id, path] of [['so_exec', '/reports/so-exec'], ['po_exec', '/reports/po-exec'], ['stock_warning', '/stock/warning'], ['stock_warn_stats', '/stock/warning-stats'], ['negative_stock', '/stock/negative'], ['zero_stock', '/stock/zero'], ['r_open_orders', '/reports/open-orders'], ['r_so_track', '/reports/so-exec'], ['r_po_track', '/reports/po-exec'], ['r_so_exec', '/reports/so-exec'], ['r_gross_rank', '/reports/gross-rank'], ['r_customer_rank', '/reports/customer-rank'], ['r_purchase_rank', '/reports/purchase-rank'], ['r_supplier_rank', '/reports/supplier-rank'], ['r_return_rank', '/reports/return-rank'], ['r_purchase_return_rank', '/reports/purchase-return-rank'], ['r_psi', '/reports/psi'], ['r_tier', '/reports/tier'], ['r_op_daily', '/reports/op-daily'], ['r_sales_perf', '/reports/sales-perf'], ['r_repurchase', '/reports/repurchase'], ['r_dist_analysis', '/reports/dist-analysis'], ['stock_dist', '/stock/dist'], ['r_dist', '/stock/dist'], ['turnover', '/stock/turnover'], ['r_turn', '/stock/turnover'], ['stock_aging', '/stock/aging'], ['stock_abc', '/stock/abc'], ['slow_moving', '/stock/slow-moving'], ['doc_stats', '/reports/doc-stats'], ['r_price_track', '/reports/price-track'], ['goods_combo', '/goods/combo'], ['barcode_mgr', '/goods/barcode'], ['barcode_map', '/goods/barcode-map'], ['barcode_plan', '/goods/barcode-plan'], ['goods_agree', '/goods/agree'], ['member_levels', '/members/levels'], ['s_device', '/settings/devices'], ['s_fields', '/settings/fields'], ['sms_tpl', '/sms/templates'], ['sms_sign', '/sms/signs'], ['return_rate', '/sales/return-rate'], ['goods_category', '/goods/category'], ['a_acct', '/archives/acct'], ['r_purchase_trend', '/reports/purchase-trend'], ['ws_list', '/ws/list'], ['ws_map', '/ws/map'], ['ws_order', '/ws/orders'], ['ws_after', '/ws/after'], ['ws_out', '/ws/out'], ['ws_in', '/ws/in'], ['sms_set', '/sms/settings'], ['sms_pkg', '/sms/packages'], ['sms_push', '/sms/push'], ['sms_mass', '/sms/mass'], ['sms_detail', '/sms/detail'], ['sms_vol', '/sms/volume'], ['svc_buy', '/services/buy'], ['svc_mall', '/services/mall'], ['s_migrate', '/settings/migrate'], ['rfid', '/stock/rfid'], ['r_paytong', '/reports/paytong'], ['a_addr', '/archives/address'], ['acct_adjust', '/finance/acct-adjust'], ['voucher', '/finance/voucher'], ['r_inbound_stats', '/reports/inbound-stats'], ['r_outbound_stats', '/reports/outbound-stats'], ['r_transfer', '/reports/transfer-stats'], ['r_other_in_stats', '/reports/other-in-stats'], ['r_other_out_stats', '/reports/other-out-stats'], ['asm_stats', '/reports/asm-stats'], ['product_sales_analysis', '/reports/product-sales'], ['customer_sales_analysis', '/reports/customer-sales'], ['product_purchase_analysis', '/reports/purchase'], ['r_receipt_stats', '/reports/receipt-stats'], ['r_payment_stats', '/reports/payment-stats'], ['r_expense', '/reports/expense'], ['r_income', '/reports/income'], ['r_gift', '/reports/gift'], ['r_share_hist', '/reports/share-history'], ['cost_report', '/stock/cost-report'], ['r_partner_stats', '/reports/partner-stats'], ['r_customer_analysis', '/reports/customer-analysis'], ['r_pl', '/reports/finance-pl'], ['r_balance', '/reports/finance-balance'], ['r_cf', '/reports/finance-cf'], ['r_acct_io_old', '/reports/finance-cf'], ['r_sale_profit', '/reports/profit'], ['r_sale_multi', '/reports/profit'], ['drafts', '/drafts'], ['stock_history', '/stock/history'], ['r_stock_hist', '/stock/history']]) {
    assert.deepEqual(pv(id), [`${path}|true`], `${id} 应是 Vue 页`);
  }
  assert.deepEqual(pv('stock_check'), ['/stock/check|true']);
  assert.deepEqual(pv('other_out'), ['/stock/other-out|true']);
  assert.equal(all.find((c) => c.id === 'stock_transfer').quick.legacyNew, undefined, '移仓单：新建已是 Vue 开单页');
  assert.equal(all.find((c) => c.id === 'stock_transfer').quick.to, '/stock/transfer/new');
  assert.equal(all.find((c) => c.id === 'stock_check').quick.legacyNew, undefined, '盘点单：新建已是 Vue 开单页（第十批）');
  assert.equal(all.find((c) => c.id === 'stock_check').quick.to, '/stock/check/new');
  assert.equal(all.find((c) => c.id === 'cost_adjust').quick.legacyNew, undefined, '成本调整单：第十二批已是 Vue 页（草稿 + 确认）');
  assert.equal(all.find((c) => c.id === 'cost_adjust').quick.to.path, '/stock/cost-adjust');
  assert.equal(all.find((c) => c.id === 'asm_doc').quick.to, '/assembly/doc/new');
  assert.equal(all.find((c) => c.id === 'batch_check').quick.to, '/stock/batch-check/new');
  assert.equal(all.filter((c) => c.quick && c.quick.legacyNew).length, 0, '第十二批后没有「+」还进旧版内嵌新建的页');
  assert.equal(quickOf('Payments').to.path, '/payments');
  assert.equal(quickOf('SalesOrders').to, '/sales/orders/new');
  assert.equal(quickOf('PurchaseOrders').to, '/purchase/orders/new');
  assert.equal(quickOf('Customers').to.query.add, '1');
  assert.equal(quickOf('Receipts').to.path, '/receipts');
  assert.equal(quickOf('Goods').to.query.add, '1');
  assert.equal(quickOf('Stock'), null, '库存查询只读，没有「+」');
});

test('旧版别名合并成同一个标签（库存查询在「库存」与「报表」里是同一页）', () => {
  const all = menuConfig.flatMap((m) => m.children || []);
  const stock = all.filter((c) => c.title === '库存查询');
  assert.ok(stock.length >= 2);
  assert.equal(new Set(stock.map((c) => c.path)).size, 1);
});

test('filterMenuByBackend：按岗位裁剪；can_new 以后端为准；取不到时原样返回', () => {
  const navs = [
    { id: 'sales', columns: [{ items: [{ id: 'so', can_new: true }, { id: 'receipt', can_new: false }] }] },
    { id: 'goods', columns: [{ items: [{ id: 'goods_list', can_new: true }, { id: 'price_adjust', can_new: false }, { id: 'brand', hidden: true }] }] },
  ];
  assert.equal(filterMenuByBackend(menuConfig, null), menuConfig);
  assert.equal(filterMenuByBackend(menuConfig, []), menuConfig);
  const out = filterMenuByBackend(menuConfig, navs);
  assert.ok(out.find((g) => g.id === 'home'), '首页（无 columns）保留');
  assert.ok(!out.find((g) => g.id === 'staff'), '后端没给的组（员工）隐藏');
  const sales = out.find((g) => g.id === 'sales');
  assert.deepEqual(sales.children.map((c) => c.id), ['so', 'receipt']);
  assert.ok(sales.children.find((c) => c.id === 'so').quick, '销售订单 + 保留（Vue 页，权限走 perms）');
  assert.ok(sales.children.find((c) => c.id === 'receipt').quick, '收款单已是 Vue 页，+ 的权限走 perms，不再看旧版 can_new');
  const goods = out.find((g) => g.id === 'goods');
  assert.deepEqual(goods.children.map((c) => c.id), ['goods_list', 'price_adjust']);
  assert.ok(goods.children.find((c) => c.id === 'price_adjust').quick, '调价单已是 Vue 页，+ 的权限走 perms，不再看旧版 can_new');
  const synthetic = [{ id: 'x', columns: [{ items: [{ id: 'y', legacy: 'y', quick: { legacyNew: true, to: '/l/y/new' } }, { id: 'z', legacy: 'z', quick: { legacyNew: true, to: '/l/z/new' } }] }] }];
  const sx = filterMenuByBackend(synthetic, [{ id: 'x', columns: [{ items: [{ id: 'y', can_new: false }, { id: 'z', can_new: true }] }] }]);
  assert.equal(sx[0].children.find((c) => c.id === 'y').quick, undefined, '仍内嵌旧版的项：+ 以后端 can_new 为准');
  assert.ok(sx[0].children.find((c) => c.id === 'z').quick);
  const fav = out.find((g) => g.id === 'favorites');
  assert.ok(fav && fav.children.some((c) => c.id === 'goods_list'), '常用按「任一组可见」保留');
});

test('buildEmbedSrc：同源 /?embed=1#open=id[&new=1]，忽略 base 里已有的 query/hash', () => {
  assert.equal(buildEmbedSrc('/', 'receipt'), '/?embed=1#open=receipt');
  assert.equal(buildEmbedSrc('/', 'receipt', true), '/?embed=1#open=receipt&new=1');
  assert.equal(buildEmbedSrc('http://127.0.0.1:8765/?x=1#y', 'so'), 'http://127.0.0.1:8765/?embed=1#open=so');
  assert.equal(buildEmbedSrc('', 'a b'), '/?embed=1#open=a%20b');
});

test('第十三批：侧栏不再有内嵌旧版项（成本重算 / 结存 / 备份还原 / 系统初始化 / 概况都是 Vue 页）', () => {
  const all = menuConfig.flatMap((m) => m.children || [m]);
  const legacyLeft = all.filter((c) => !c.view && c.id !== 'home').map((c) => `${c.id}:${c.path}`);
  assert.deepEqual(legacyLeft, [], '仍有内嵌旧版项');
  assert.ok(all.every((c) => !c.path.startsWith('/l/')), '不应再有 /l/<id> 路径');
  const pv = (id) => [...new Set(all.filter((c) => c.id === id).map((c) => `${c.path}|${c.name}|${c.view}`))];
  assert.deepEqual(pv('cost_recalc'), ['/stock/cost-recalc|CostRecalc|true']);
  assert.deepEqual(pv('closing'), ['/stock/closing|StockClosing|true']);
  assert.deepEqual(pv('s_backup'), ['/settings/backup|SystemBackup|true']);
  assert.deepEqual(pv('s_init'), ['/settings/init|SystemInit|true']);
  assert.deepEqual(pv('overview'), ['/overview|Overview|true']);
  assert.ok(all.every((c) => !c.quick || !c.quick.legacyNew), '不应再有指向旧版的「+ 新增」');
});
