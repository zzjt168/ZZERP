import test from 'node:test';
import assert from 'node:assert/strict';
import {
  orderStatusLabel,
  orderPhase,
  normalizeOrderRow,
  listParams,
  sortRows,
  paginate,
  summarize,
  cleanRemark,
  blankOrder,
  blankLine,
  normalizeOrderDetail,
  editability,
  withCurrent,
  normalizeProductHit,
  matchScanCode,
  applyProductToLine,
  pickLastPrice,
  validateOrder,
  toBackendLines,
  toSavePayload,
  snapshot,
  runConfirmFlow,
  LIST_LIMIT,
  pageParams,
  DOC_KINDS,
  calcTotals,
  bookMapOf,
  stocktakeDiff,
  stocktakeImportLines,
  normalizeLine,
} from './saleOrder.js';

// 夹具取自本地后端（空库 + 演示数据）的真实响应字段，裁掉无关列
const rowDraft = {
  id: 3, doc_type: 'so', doc_no: 'XSDD2612120001', doc_date: '2026-12-12', partner_name: '演示客户（测试）',
  status: 'draft', gjp_state: null, total_qty: 30, total_amt: 264, warehouse: '默认仓', remark: '待确认',
  created_by: '陈犇', salesperson: '陈犇', paid_amt: 0,
};
const rowPosted = { ...rowDraft, id: 1, doc_no: 'XSDD2612100001', status: 'confirmed', gjp_state: '已过账', total_qty: 2500, total_amt: 1600, paid_amt: 200 };
const docPosted = {
  id: 1, doc_type: 'so', doc_no: 'XSDD2612100001', doc_date: '2026-12-10', partner_name: '深圳市宏达电子有限公司',
  status: 'confirmed', gjp_state: '已过账', warehouse: '默认仓', salesperson: '陈犇', salesman: '陈犇', created_by: '陈犇',
  remark: '12月首批\n[改单 by 陈犇 2026-12-10 09:00:00]', can_unaudit: true, can_force_delete: true, child_bill_nos: [],
  lines: [
    { id: 1, product_id: 1, sku: 'T-0001', product_name: '端子 2.54mm 公头', unit: 'PCS', qty: 2000, price: 0.5, discount: 1, amount: 1000, note: '', is_gift: 0 },
    { id: 2, product_id: 3, sku: 'H-0003', product_name: '胶壳 4P 白色', unit: 'PCS', qty: 500, price: 1.2, discount: 0.9, amount: 540, note: '加急', is_gift: 0 },
  ],
};

test('状态文案：口径同旧壳 statusText（订单）', () => {
  assert.equal(orderStatusLabel('draft', null), '草稿');
  assert.equal(orderStatusLabel('draft', '已过账'), '草稿');
  assert.equal(orderStatusLabel('confirmed', '已过账'), '已过账');
  assert.equal(orderStatusLabel('confirmed', '部分调用'), '部分调用');
  assert.equal(orderStatusLabel('confirmed', '全部调用'), '全部调用');
  assert.equal(orderStatusLabel('confirmed', ''), '已过账');
  assert.equal(orderStatusLabel('void', ''), '已红冲');
  assert.equal(orderStatusLabel('confirmed', '已作废'), '已红冲');
  assert.equal(orderStatusLabel('', ''), '草稿');
});

test('状态阶段', () => {
  assert.equal(orderPhase('草稿'), 'draft');
  assert.equal(orderPhase('已过账'), 'posted');
  assert.equal(orderPhase('部分调用'), 'partial');
  assert.equal(orderPhase('已完成'), 'done');
  assert.equal(orderPhase('全部调用'), 'done');
  assert.equal(orderPhase('已红冲'), 'void');
  assert.equal(orderPhase('其它'), 'other');
});

test('normalizeOrderRow', () => {
  const r = normalizeOrderRow(rowPosted);
  assert.equal(r.docNo, 'XSDD2612100001');
  assert.equal(r.phase, 'posted');
  assert.equal(r.totalAmt, 1600);
  assert.equal(r.paidAmt, 200);
  assert.equal(r.salesperson, '陈犇');
  const d = normalizeOrderRow({ ...rowDraft, salesperson: '', deposit_amt: 50, paid_amt: undefined, doc_date: '2026-12-12 10:00:00' });
  assert.equal(d.salesperson, '陈犇');
  assert.equal(d.paidAmt, 50);
  assert.equal(d.docDate, '2026-12-12');
  assert.equal(d.phase, 'draft');
});

test('listParams：type=so，日期区间/客户/状态/关键字，空值不带', () => {
  assert.deepEqual(listParams({}), { type: 'so', limit: LIST_LIMIT });
  assert.deepEqual(
    listParams({ range: ['2026-12-01', '2026-12-12'], partner: ' 宏达 ', status: 'posted', q: ' 端子 ', limit: 100 }),
    { type: 'so', limit: 100, d0: '2026-12-01', d1: '2026-12-12', partner: '宏达', status: 'posted', q: '端子' },
  );
  assert.deepEqual(listParams({ range: [], partner: '  ', status: '', q: '' }), { type: 'so', limit: LIST_LIMIT });
});

test('sortRows：数字/文本/稳定/取消排序；paginate；summarize', () => {
  const rows = [
    { docNo: 'B', totalAmt: 10, partner: '乙', totalQty: 1, paidAmt: 0 },
    { docNo: 'A', totalAmt: 30, partner: '甲', totalQty: 2, paidAmt: 5 },
    { docNo: 'C', totalAmt: 20, partner: '丙', totalQty: 3, paidAmt: 0 },
    { docNo: 'D', totalAmt: 20, partner: '丁', totalQty: 4, paidAmt: 0 },
  ];
  assert.deepEqual(sortRows(rows, 'totalAmt', 'desc').map((r) => r.docNo), ['A', 'C', 'D', 'B']);
  assert.deepEqual(sortRows(rows, 'totalAmt', 'asc').map((r) => r.docNo), ['B', 'C', 'D', 'A']);
  assert.deepEqual(sortRows(rows, 'docNo', 'asc').map((r) => r.docNo), ['A', 'B', 'C', 'D']);
  assert.equal(sortRows(rows, 'docNo', ''), rows);
  assert.equal(sortRows(rows, 'nope', 'asc'), rows);
  assert.deepEqual(paginate(rows, 2, 3).map((r) => r.docNo), ['D']);
  assert.deepEqual(paginate(rows, 1, 0).length, 4);
  assert.deepEqual(summarize(rows), { count: 4, totalQty: 10, totalAmt: 80, paidAmt: 5 });
  assert.deepEqual(summarize([]), { count: 0, totalQty: 0, totalAmt: 0, paidAmt: 0 });
});

test('cleanRemark 去掉后端追加的改单/弃审标记', () => {
  assert.equal(cleanRemark('备注\n[改单 by 陈犇 2026-12-10 09:00:00]'), '备注');
  assert.equal(cleanRemark('[改单 by x y]'), '');
  assert.equal(cleanRemark('a\n[弃审 @ 2026-12-12 by 陈犇]'), 'a');
  assert.equal(cleanRemark(null), '');
});

test('normalizeOrderDetail：行字段、折扣、权限位', () => {
  const o = normalizeOrderDetail(docPosted);
  assert.equal(o.phase, 'posted');
  assert.equal(o.remark, '12月首批');
  assert.equal(o.lines.length, 2);
  assert.equal(o.lines[1].discount, 0.9);
  assert.equal(o.lines[1].note, '加急');
  assert.equal(o.lines[0].productId, 1);
  assert.equal(o.canUnaudit, true);
  assert.equal(o.salesperson, '陈犇');
  const empty = normalizeOrderDetail({ ...docPosted, lines: [] });
  assert.equal(empty.lines.length, 1);
  assert.equal(empty.lines[0].sku, '');
});

test('blankOrder 默认值：日期今天、经手人当前用户、仓库默认仓、一行空明细', () => {
  const o = blankOrder({ user: '陈犇', today: '2026-12-12' });
  assert.equal(o.docDate, '2026-12-12');
  assert.equal(o.salesperson, '陈犇');
  assert.equal(o.warehouse, '默认仓');
  assert.equal(o.partner, '');
  assert.equal(o.lines.length, 1);
  assert.notEqual(blankLine().key, blankLine().key);
});

test('editability：仅草稿 + 有权限可编辑', () => {
  const draft = normalizeOrderDetail({ ...docPosted, status: 'draft', gjp_state: null });
  assert.equal(editability(draft, true).editable, true);
  assert.equal(editability(draft, false).editable, false);
  assert.match(editability(draft, false).reason, /权限/);
  const posted = normalizeOrderDetail(docPosted);
  assert.equal(editability(posted, true).editable, false);
  assert.match(editability(posted, true).reason, /弃审/);
  assert.equal(editability(blankOrder({}), true).editable, true);
});

test('withCurrent：当前值不在档案里也保留，避免下拉空白', () => {
  const opts = [{ name: 'A' }, { name: 'B' }];
  assert.deepEqual(withCurrent(opts, 'B').map((o) => o.name), ['A', 'B']);
  assert.deepEqual(withCurrent(opts, 'Z').map((o) => o.name), ['Z', 'A', 'B']);
  assert.deepEqual(withCurrent(opts, '').map((o) => o.name), ['A', 'B']);
  assert.deepEqual(withCurrent(null, 'Z').map((o) => o.name), ['Z']);
});

const goods = [
  normalizeProductHit({ id: 1, sku: 'T-0001', name: '端子 公头', unit: 'PCS', price: 0.5, stock_qty: 10, barcode: '6900000000011' }),
  normalizeProductHit({ id: 2, sku: 'T-0002', name: '端子 母座', unit: 'PCS', price: '0.6', barcode: '6900000000028', mem_code: 'DZMZ' }),
];

test('matchScanCode：条码/货号/助记码精确命中；唯一结果；否则 null', () => {
  assert.equal(matchScanCode(goods, '6900000000028').id, 2);
  assert.equal(matchScanCode(goods, 't-0001').id, 1);
  assert.equal(matchScanCode(goods, 'dzmz').id, 2);
  assert.equal(matchScanCode(goods, '端子'), null);
  assert.equal(matchScanCode([goods[0]], '端').id, 1);
  assert.equal(matchScanCode([], '1'), null);
  assert.equal(matchScanCode(goods, '  '), null);
});

test('applyProductToLine：带货号/品名/单位/销售价，数量空时置 1', () => {
  const l = applyProductToLine(blankLine(), goods[1]);
  assert.deepEqual([l.productId, l.sku, l.name, l.unit, l.price, l.qty], [2, 'T-0002', '端子 母座', 'PCS', 0.6, 1]);
  const l2 = blankLine();
  l2.qty = 5;
  assert.equal(applyProductToLine(l2, goods[0]).qty, 5);
});

test('pickLastPrice：仅在行价为空/仍是档案价时覆盖，不覆盖手改价', () => {
  assert.equal(pickLastPrice(0.6, 0.6, { found: true, price: 0.55 }), 0.55);
  assert.equal(pickLastPrice(0, 0.6, { found: true, price: 0.55 }), 0.55);
  assert.equal(pickLastPrice(0.7, 0.6, { found: true, price: 0.55 }), null);
  assert.equal(pickLastPrice(0.6, 0.6, { found: false }), null);
  assert.equal(pickLastPrice(0.6, 0.6, null), null);
  assert.equal(pickLastPrice(0.6, 0.6, { found: true, price: 0 }), null);
});

const okLine = (o = {}) => ({ ...blankLine(), sku: 'T-0001', name: '端子', unit: 'PCS', qty: 2, price: 0.5, ...o });

test('validateOrder：客户必选', () => {
  const v = validateOrder({ partner: ' ', lines: [okLine()] });
  assert.equal(v.ok, false);
  assert.equal(v.errors.partner, '请选择客户');
  assert.deepEqual(v.messages, ['请选择客户']);
});

test('validateOrder：至少一行有效明细（空行被忽略）', () => {
  const v = validateOrder({ partner: '甲', lines: [blankLine(), blankLine()] });
  assert.equal(v.ok, false);
  assert.match(v.errors.general, /至少填写一行有效明细/);
  assert.equal(validateOrder({ partner: '甲', lines: [] }).ok, false);
  assert.equal(validateOrder({ partner: '甲', lines: [blankLine(), okLine()] }).ok, true);
});

test('validateOrder：行级错误带行号', () => {
  const v = validateOrder({
    partner: '甲',
    lines: [okLine(), okLine({ qty: 0 }), { ...blankLine(), qty: 3 }, okLine({ price: -1 })],
  });
  assert.equal(v.ok, false);
  assert.deepEqual(v.errors.lines, { 1: '数量必须大于 0', 2: '未选择商品', 3: '单价不能为负数' });
  assert.deepEqual(v.messages, ['第 2 行数量必须大于 0', '第 3 行未选择商品', '第 4 行单价不能为负数']);
  assert.equal(v.errors.general, '');
});

test('toBackendLines：只发有效行，金额=数量×单价，仓库取表头', () => {
  const lines = toBackendLines([blankLine(), okLine({ qty: 3, price: 12.5, note: ' 急 ' }), okLine({ sku: '', qty: 2 })], '默认仓');
  assert.equal(lines.length, 1);
  assert.deepEqual(lines[0], {
    sku: 'T-0001', product_name: '端子', unit: 'PCS', qty: 3, price: 12.5, discount: 1, discount_price: 12.5,
    amount: 37.5, is_gift: 0, warehouse: '默认仓', note: '急',
  });
  const disc = toBackendLines([okLine({ qty: 10, price: 10.5, discount: 0.9 })], '');
  assert.equal(disc[0].discount_price, 9.45);
  assert.equal(disc[0].amount, 94.5);
  assert.equal(disc[0].warehouse, '默认仓');
});

test('toSavePayload：新单 POST /api/erp/docs（含 type/salesperson）；老单走 update（不发 salesperson）', () => {
  const form = { ...blankOrder({ user: '陈犇', today: '2026-12-12' }), partner: ' 宏达 ', remark: ' 备注 ', lines: [okLine({ qty: 4, price: 2.5 })] };
  const c = toSavePayload(form);
  assert.equal(c.path, '/api/erp/docs');
  assert.deepEqual(
    { ...c.body, lines: undefined },
    { type: 'so', salesperson: '陈犇', partner: '宏达', warehouse: '默认仓', doc_date: '2026-12-12', note: '备注', lines: undefined },
  );
  assert.equal(c.body.lines[0].amount, 10);
  const u = toSavePayload({ ...form, id: 7 });
  assert.equal(u.path, '/api/erp/docs/update');
  assert.equal(u.body.id, 7);
  assert.equal('salesperson' in u.body, false);
  assert.equal('type' in u.body, false);
});

test('snapshot：忽略空行/行 key/下拉缓存，改任一提交字段即变化', () => {
  const a = { ...blankOrder({ user: 'u', today: '2026-12-12' }), lines: [okLine(), blankLine()] };
  const base = snapshot(a);
  const b = JSON.parse(JSON.stringify(a));
  b.lines[0].key = 'other';
  b.lines[0]._opts = [1, 2, 3];
  b.lines.push({ ...blankLine() });
  assert.equal(snapshot(b), base);
  b.lines[0].qty = 3;
  assert.notEqual(snapshot(b), base);
  const c = JSON.parse(JSON.stringify(a));
  c.partner = '甲';
  assert.notEqual(snapshot(c), base);
});

test('runConfirmFlow：直接成功', async () => {
  const calls = [];
  const j = await runConfirmFlow(async (f) => (calls.push(f), { ok: true, doc: { id: 1 } }), async () => true);
  assert.deepEqual(calls, [{}]);
  assert.equal(j.doc.id, 1);
});

test('runConfirmFlow：need_confirm → 询问 → 带 force_<kind> 重试', async () => {
  const calls = [];
  const asks = [];
  const j = await runConfirmFlow(
    async (f) => {
      calls.push({ ...f });
      if (!f.force_zero_amount) return { ok: false, need_confirm: 'zero_amount', error: '有 1 行金额为 0' };
      if (!f.force_below_cost) return { ok: false, need_confirm: 'below_cost', error: '低于成本' };
      return { ok: true, doc: { id: 9 } };
    },
    async (tip, kind) => (asks.push([tip, kind]), true),
  );
  assert.equal(j.doc.id, 9);
  assert.deepEqual(asks, [['有 1 行金额为 0', 'zero_amount'], ['低于成本', 'below_cost']]);
  assert.deepEqual(calls[2], { force_zero_amount: true, force_below_cost: true });
});

test('runConfirmFlow：用户取消 → cancelled；普通错误原样抛；轮数上限', async () => {
  await assert.rejects(
    runConfirmFlow(async () => ({ ok: false, need_confirm: 'zero_amount', error: 'x' }), async () => false),
    (e) => e.cancelled === true && /已取消/.test(e.message),
  );
  await assert.rejects(runConfirmFlow(async () => ({ ok: false, error: '无权限' }), async () => true), /无权限/);
  await assert.rejects(
    runConfirmFlow(async () => ({ ok: false, need_confirm: 'k', error: 'x' }), async () => true, 3),
    /次数过多/,
  );
});

test('进货订单（po）：同一套适配，类型 / 往来方 / 取价口径不同', async () => {
  const m = await import('./saleOrder.js');
  assert.equal(m.docKind('po').type, 'po');
  assert.equal(m.docKind('po').writePerm, 'erp.purchase.write');
  assert.equal(m.docKind('nope').type, 'so', '未知 kind 回落销售订单');
  assert.equal(m.listParams({ type: 'po', q: 'x' }).type, 'po');
  assert.equal(m.listParams({}).type, 'so');
  const { path, body } = m.toSavePayload({ id: 0, partner: '东莞胶壳厂', warehouse: '默认仓', docDate: '2026-12-12', salesperson: '陈犇', remark: '', lines: [] }, 'po');
  assert.equal(path, '/api/erp/docs');
  assert.equal(body.type, 'po');
  assert.equal(m.toSavePayload({ id: 5, partner: 'x', lines: [] }, 'po').path, '/api/erp/docs/update');
  assert.equal(m.validateOrder({ partner: '', lines: [] }, '供应商').errors.partner, '请选择供应商');
  const hit = m.normalizeProductHit({ id: 1, sku: 'A', name: 'a', price: 5, cost: 3 });
  assert.equal(hit.cost, 3);
  assert.equal(m.applyProductToLine(m.blankLine(), hit, 'cost').price, 3, '进货取采购价');
  assert.equal(m.applyProductToLine(m.blankLine(), hit).price, 5, '销售取销售价');
  assert.equal(m.editability({ id: 0, phase: 'draft' }, false, 'po').reason, '您的岗位无进货开单权限');
  assert.equal(m.editability({ id: 0, phase: 'draft' }, false).reason, '您的岗位无销售开单权限');
});

test('正式单（进货单 / 销售单 / 两种退货单）：同一套适配，无弃审、走红冲，往来方与取价各自口径', async () => {
  const m = await import('./saleOrder.js');
  const want = {
    inbound: ['erp.purchase.receive', 'supplier', 'cost', 'buy', '/purchase/inbound'],
    purchase_return: ['erp.purchase.receive', 'supplier', 'cost', 'buy', '/purchase/returns'],
    outbound: ['erp.sales.ship', 'customer', 'price', 'sell', '/sales/outbound'],
    sales_return: ['erp.sales.return', 'customer', 'price', 'sell', '/sales/returns'],
  };
  for (const [k, [perm, partner, priceKey, side, path]] of Object.entries(want)) {
    const K = m.docKind(k);
    assert.equal(K.type, k);
    assert.equal(K.order, false);
    assert.equal(K.recall, false);
    assert.equal(K.writePerm, perm);
    assert.equal(K.partnerKind, partner);
    assert.equal(K.priceKey, priceKey);
    assert.equal(K.priceSide, side);
    assert.equal(K.listPath, path);
    assert.equal(K.newPath, `${path}/new`);
    assert.deepEqual(K.statusOptions.map((o) => o.value), ['draft', 'posted', 'red']);
    assert.equal(m.toSavePayload({ id: 0, partner: 'x', lines: [] }, k).body.type, k);
  }
  assert.equal(m.docKind('so').recall, true);
  assert.deepEqual(m.docKind('so').statusOptions.map((o) => o.value), ['draft', 'posted', 'partial', 'done']);
  const posted = { id: 1, phase: 'posted', statusLabel: '已过账' };
  assert.equal(m.editability(posted, true, 'so').reason, '「已过账」订单不能直接修改，请先弃审');
  assert.equal(m.editability(posted, true, 'outbound').reason, '「已过账」销售单不能直接修改，更正请用「红冲」');
  assert.equal(m.orderPhase('已结算'), 'done');
  assert.equal(m.orderPhase('红冲单'), 'void');
});

test('订单转单：行键取货号（没有就用品名）、本次数量默认=订货数量、同货号合并、≤0 不转', async () => {
  const m = await import('./saleOrder.js');
  assert.equal(m.docKind('so').convertTo, 'outbound');
  assert.equal(m.docKind('po').convertTo, 'inbound');
  assert.equal(m.docKind('so').convertText, '转销售单');
  assert.equal(m.docKind('inbound').convertTo, undefined, '正式单不能再转单');
  assert.equal(m.convertKey({ sku: ' T-1 ', name: 'x' }), 'T-1');
  assert.equal(m.convertKey({ sku: '', name: ' 品名 ' }), '品名');
  const lines = m.convertLines([
    { sku: 'T-1', name: '端子', unit: 'PCS', qty: 10, price: 0.5 },
    { sku: '', name: '无货号商品', qty: 3, price: 2 },
    { sku: '', name: '', qty: 5 },
    { sku: 'T-2', name: '零数量', qty: 0 },
  ]);
  assert.deepEqual(lines.map((l) => [l.key, l.ordered, l.qty]), [['T-1', 10, 10], ['无货号商品', 3, 3]]);
  lines[0].qty = 4;
  assert.deepEqual(m.toConvertQtys(lines), { 'T-1': 4, 无货号商品: 3 });
  lines[1].qty = 0;
  assert.deepEqual(m.toConvertQtys(lines), { 'T-1': 4 });
  assert.deepEqual(m.toConvertQtys([{ key: 'A', qty: 1 }, { key: 'A', qty: 2 }]), { A: 3 }, '同货号多行合并');
  assert.equal(m.toConvertQtys([{ key: 'A', qty: 0 }]), null);
  assert.equal(m.toConvertQtys([]), null);
  assert.equal(m.normalizeOrderRow({ can_convert: 1 }).canConvert, true);
  assert.equal(m.normalizeOrderRow({}).canConvert, false);
  assert.equal(m.normalizeOrderDetail({ can_convert: true, convert_remaining_qty: 7 }).convertRemaining, 7);
});

test('移仓单：没有往来方 / 单价，要调入仓库（≠调出仓库），已过账可删（反冲库存）', async () => {
  const m = await import('./saleOrder.js');
  const K = m.docKind('stock_transfer');
  assert.equal(K.type, 'stock_transfer');
  assert.equal(K.editOnly, true);
  assert.equal(K.noPartner, true);
  assert.equal(K.noPrice, true);
  assert.equal(K.toWarehouse, true);
  assert.equal(K.deletePosted, true);
  assert.equal(K.writePerm, 'erp.stock_moves.write');
  assert.equal(K.newPath, '/stock/transfer/new');
  const opts = { noPartner: true, toWarehouse: true };
  const line = { ...m.blankLine(), sku: 'T-1', name: '端子', qty: 5 };
  const form = { ...m.blankOrder({ user: '陈犇', today: '2026-12-12' }), warehouse: '默认仓', lines: [line] };
  assert.equal(m.validateOrder(form, '', opts).errors.warehouseTo, '请选择调入仓库');
  assert.equal(m.validateOrder({ ...form, warehouseTo: '默认仓' }, '', opts).errors.warehouseTo, '调入仓库不能和调出仓库相同');
  assert.equal(m.validateOrder({ ...form, warehouseTo: '二仓' }, '', opts).ok, true, '不要往来方也能过');
  assert.equal(m.validateOrder({ ...form, warehouseTo: '二仓' }, '客户').errors.partner, '请选择客户', '普通单据仍要往来方');
  const { path, body } = m.toSavePayload({ ...form, warehouseTo: ' 二仓 ' }, 'stock_transfer');
  assert.equal(path, '/api/erp/docs');
  assert.equal(body.type, 'stock_transfer');
  assert.equal(body.warehouse, '默认仓');
  assert.equal(body.warehouse_to, '二仓');
  assert.equal(body.lines.length, 1);
  assert.equal(m.normalizeOrderDetail({ id: 3, status: 'draft', warehouse: '默认仓', warehouse_to: '二仓', lines: [] }).warehouseTo, '二仓');
  assert.notEqual(m.snapshot({ ...form, warehouseTo: 'a' }), m.snapshot({ ...form, warehouseTo: 'b' }));
});

import { PRICE_STEP, QUICK_QTYS, QTY_STEP, boxQtyOf, stepValue } from './saleOrder.js';

test('stepValue：±步长，不低于 0，4 位小数收口无浮点尾巴', () => {
  assert.equal(stepValue(0, 1), 1);
  assert.equal(stepValue(3, -1), 2);
  assert.equal(stepValue(0, -1), 0);
  assert.equal(stepValue(0.1, PRICE_STEP), 0.2);
  assert.equal(stepValue(0.2, PRICE_STEP) , 0.3);
  assert.equal(stepValue('2.5', QTY_STEP), 3.5);
  assert.equal(stepValue(null, 1), 1);
});

test('快捷数量 1 / 5 / 10', () => {
  assert.deepEqual(QUICK_QTYS, [1, 5, 10]);
});

test('boxQtyOf：取名字带「箱」且换算率 > 1 的最大值；没有 → 0', () => {
  assert.equal(boxQtyOf([{ unit_name: '个', rate: 1, is_base: 1 }, { unit_name: '盘', rate: 13000 }, { unit_name: '箱', rate: 52000 }]), 52000);
  assert.equal(boxQtyOf([{ unit_name: 'PCS', rate: 1 }]), 0);
  assert.equal(boxQtyOf([{ unit_name: '箱', rate: 1 }]), 0);
  assert.equal(boxQtyOf(undefined), 0);
});

test('normalizeProductHit / applyProductToLine 带上整箱规格；没有多单位时为 0', () => {
  const hit = normalizeProductHit({ id: 1, sku: 'T', name: 'n', unit: '个', price: 1, units: [{ unit_name: '箱', rate: 100 }] });
  assert.equal(hit.boxQty, 100);
  const line = { qty: 0 };
  applyProductToLine(line, hit, 'price');
  assert.equal(line.boxQty, 100);
  assert.equal(line.qty, 1);
  assert.equal(normalizeProductHit({ sku: 'x' }).boxQty, 0);
});

test('第九批：其他入库 / 其他出库 / 库存调整单 配置，库存调整单数量可正可负', () => {
  for (const k of ['other_in', 'other_out', 'stock_adjust']) {
    const K = DOC_KINDS[k];
    assert.equal(K.editOnly, true);
    assert.equal(K.noPartner, true);
    assert.equal(K.writePerm, 'erp.inventory.write');
    assert.equal(K.newPath, `${K.listPath}/new`);
  }
  assert.equal(DOC_KINDS.other_out.noPrice, true);
  assert.equal(DOC_KINDS.other_in.noPrice, undefined);
  assert.equal(DOC_KINDS.stock_adjust.signedQty, true);
  assert.equal(DOC_KINDS.other_in.signedQty, undefined);

  const form = { partner: '', lines: [{ sku: 'A', qty: -2, price: 1, discount: 1 }, { sku: '', qty: 0 }] };
  assert.equal(validateOrder(form, '', { noPartner: true }).ok, false);
  assert.equal(validateOrder(form, '', { noPartner: true, signedQty: true }).ok, true);
  const zero = validateOrder({ partner: '', lines: [{ sku: 'A', qty: 0 }] }, '', { noPartner: true, signedQty: true });
  assert.equal(zero.ok, false);
  assert.match(zero.messages[0], /不能为 0/);
  assert.equal(toBackendLines([{ sku: 'A', qty: -2, price: 1, discount: 1 }, { sku: 'B', qty: 0 }], '默认仓', true).length, 1);
  assert.equal(toBackendLines([{ sku: 'A', qty: -2, price: 1, discount: 1 }], '默认仓').length, 0);
  assert.equal(toBackendLines([{ sku: 'A', qty: -2, price: 1, discount: 1 }], '默认仓', true)[0].qty, -2);
  assert.deepEqual(calcTotals([{ sku: 'A', qty: -2, price: 1, discount: 1 }, { sku: 'B', qty: 5, price: 1, discount: 1 }], true), { count: 2, totalQty: 3, totalAmt: 5 });
  assert.equal(toSavePayload({ id: 0, partner: '', warehouse: '默认仓', docDate: '', lines: [{ sku: 'A', qty: -1, price: 0, discount: 1 }] }, 'stock_adjust').body.lines[0].qty, -1);
});

test('第十批：盘点单配置 / 账面数 / 差异 / 导入全仓 / 校验', () => {
  const K = DOC_KINDS.stock_check;
  assert.equal(K.editOnly, true);
  assert.equal(K.noPartner, true);
  assert.equal(K.stocktake, true);
  assert.equal(K.deletePosted, true);
  assert.equal(K.writePerm, 'erp.stocktake.write');
  assert.equal(K.listPath, '/stock/check');

  const stock = [
    { sku: 'B', name: '乙', unit: 'PCS', warehouse: '默认仓', qty: 5, cost: 0.5, productId: 2 },
    { sku: 'A', name: '甲', unit: 'PCS', warehouse: '默认仓', qty: 10, cost: 1.2, productId: 1 },
    { sku: 'A', name: '甲', unit: 'PCS', warehouse: '二仓', qty: 3, cost: 1.2, productId: 1 },
    { sku: 'Z', name: '零', unit: 'PCS', warehouse: '默认仓', qty: 0, cost: 1 },
    { sku: 'N', name: '负', unit: 'PCS', warehouse: '默认仓', qty: -2, cost: 1 },
  ];
  assert.equal(bookMapOf(stock, '默认仓').get('A'), 10);
  assert.equal(bookMapOf(stock, '二仓').get('A'), 3);
  assert.equal(bookMapOf(stock, '').get('B'), 5);
  const lines = stocktakeImportLines(stock, '默认仓');
  assert.deepEqual(lines.map((l) => l.sku), ['A', 'B']);
  assert.equal(lines[0].qty, 10);
  assert.equal(lines[0].bookQty, 10);
  assert.equal(lines[0].price, 1.2);
  assert.equal(stocktakeDiff(12, 10), 2);
  assert.equal(stocktakeDiff(7, 10), -3);
  assert.equal(stocktakeDiff(0.1 + 0.2, 0.3), 0);

  // 实盘数量：必须填；0 合法（盘到没有了）；负数不行
  const blank = validateOrder({ partner: '', lines: [{ sku: 'A', qty: null }] }, '', { noPartner: true, stocktake: true });
  assert.equal(blank.ok, false);
  assert.match(blank.messages[0], /请填写实盘数量/);
  assert.equal(validateOrder({ partner: '', lines: [{ sku: 'A', qty: 0 }] }, '', { noPartner: true, stocktake: true }).ok, true);
  assert.match(validateOrder({ partner: '', lines: [{ sku: 'A', qty: -1 }] }, '', { noPartner: true, stocktake: true }).messages[0], /不能为负/);
  assert.equal(validateOrder({ partner: '', lines: [{ sku: 'A', qty: 3 }, { sku: '', qty: null }] }, '', { noPartner: true, stocktake: true }).ok, true);
  // 盘点单明细：qty 0 的行会提交，没填（null）的行不提交
  assert.deepEqual(toBackendLines([{ sku: 'A', qty: 0, price: 1, discount: 1 }, { sku: 'B', qty: null, price: 1, discount: 1 }], '默认仓', 'count').map((l) => [l.sku, l.qty]), [['A', 0]]);
  assert.equal(toBackendLines([{ sku: 'A', qty: 0, price: 1, discount: 1 }], '默认仓').length, 0, '其它单据数量 0 仍不提交');
  assert.equal(toSavePayload({ id: 0, partner: '', warehouse: '默认仓', docDate: '', lines: [{ sku: 'A', qty: 0, price: 0, discount: 1 }] }, 'stock_check').body.lines.length, 1);
  assert.deepEqual(calcTotals([{ sku: 'A', qty: 0, price: 1 }, { sku: 'B', qty: null, price: 1 }, { sku: 'C', qty: 4, price: 1 }], 'count'), { count: 2, totalQty: 4, totalAmt: 4 });
  assert.equal(applyProductToLine({ qty: null }, { sku: 'A', name: 'a', cost: 1 }, 'cost', { blankQty: true }).qty, null);
  assert.equal(applyProductToLine({ qty: 0 }, { sku: 'A', name: 'a', cost: 1 }, 'cost').qty, 1);
  assert.equal(normalizeLine({ sku: 'A', qty: 4, book_qty: 6 }).bookQty, 6);
  assert.equal(normalizeLine({ sku: 'A', qty: 4 }).bookQty, null);
});

test('拆装单 / 分量盘点单：库存调整单 / 盘点单 + 备注标签', async () => {
  const { DOC_KINDS, allocateAsmCost, stripTag, withTag } = await import('./saleOrder.js');
  assert.equal(DOC_KINDS.asm_doc.type, 'stock_adjust');
  assert.equal(DOC_KINDS.asm_doc.tag, '[拆装]');
  assert.equal(DOC_KINDS.asm_doc.signedQty, true);
  assert.equal(DOC_KINDS.batch_check.type, 'stock_check');
  assert.equal(DOC_KINDS.batch_check.stocktake, true);
  assert.equal(DOC_KINDS.asm_doc.newPath, '/assembly/doc/new');
  assert.equal(DOC_KINDS.batch_check.tableKey, 'batch_check');
  assert.equal(withTag('', '[拆装]'), '[拆装]');
  assert.equal(withTag('做套装', '[拆装]'), '[拆装] 做套装');
  assert.equal(withTag('[拆装] 已有', '[拆装]'), '[拆装] 已有');
  assert.equal(withTag('x', ''), 'x');
  assert.equal(stripTag('[拆装] 做套装', '[拆装]'), '做套装');
  assert.equal(stripTag('做套装', ''), '做套装');
  assert.equal(stripTag('[拆装]', '[拆装]'), '');
  const r = allocateAsmCost([
    { sku: 'A', qty: -2, price: 10 }, { sku: 'B', qty: -1, price: 5 }, { sku: 'C', qty: 3, price: 0 }, { sku: 'D', qty: 2, price: 0 },
  ]);
  assert.deepEqual(r, { unitCost: 5, totalCost: 25, madeCount: 2 });
  assert.equal(allocateAsmCost([{ sku: 'A', qty: 2, price: 1 }]), null);
  assert.equal(allocateAsmCost([{ sku: 'A', qty: -2, price: 1 }]), null);
  assert.equal(allocateAsmCost(null), null);
});

test('pageParams：筛选同 listParams，带 offset / limit；排序列走白名单；仓库多选逗号拼接', () => {
  assert.deepEqual(pageParams({ type: 'so' }, { offset: 0, limit: 50 }), { type: 'so', limit: 50, offset: 0 });
  assert.deepEqual(
    pageParams({ type: 'po', q: ' 端子 ', status: 'draft' }, { offset: 100, limit: 20, sort: 'totalAmt', order: 'desc', warehouses: ['一仓', ' ', '二仓'] }),
    { type: 'po', limit: 20, offset: 100, q: '端子', status: 'draft', sort: 'totalAmt', order: 'desc', warehouses: '一仓,二仓' },
  );
  // 不认识的列 / 没有方向 → 不带排序；负 offset 归零
  assert.deepEqual(pageParams({}, { offset: -5, limit: 10, sort: 'nope', order: 'asc' }), { type: 'so', limit: 10, offset: 0 });
  assert.deepEqual(pageParams({}, { sort: 'docNo', order: '' }), { type: 'so', limit: 50, offset: 0 });
});
