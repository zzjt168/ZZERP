// 第七批（新增只读报表页）e2e：毛利排行、客户排行、进货排行、供应商排行、销售退货排行、进货退货排行、进销存综合分析、客户分层、操作员日报、业务员业绩、复购率、铺货分析、库存分布、周转率、库龄、ABC、滞销、单据统计、草稿、价格跟踪；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch7.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const callAs = (tok) => async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': tok }, body: body ? JSON.stringify(body) : undefined })).json();
const call = callAs(login.token);

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const stamp = Date.now().toString().slice(-6);
const CUSTOMER = `P7客户${stamp}`;
const SUPPLIER = `P7供应商${stamp}`;
const SUPPLIER2 = `P7二供${stamp}`;
const CUSTOMER2 = `P7退货客${stamp}`;
const SKU_W = `P7W-${stamp}`;
const SKU_RT = `P7R-${stamp}`;
const SKU_N = `P7N-${stamp}`;
const PNAME_W = `P7 ${SKU_W}`;
const PNAME_RT = `P7 ${SKU_RT}`;
const PNAME_N = `P7 ${SKU_N}`;

// 数据准备
await call('/api/erp/partners', { name: CUSTOMER, kind: 'customer' });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier' });
await call('/api/erp/partners', { name: SUPPLIER2, kind: 'supplier' });
await call('/api/erp/partners', { name: CUSTOMER2, kind: 'customer' });
await call('/api/erp/products', { sku: SKU_W, name: PNAME_W, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_RT, name: PNAME_RT, unit: 'PCS', cost: 1, price: 2 });
await call('/api/erp/products', { sku: SKU_N, name: PNAME_N, unit: 'PCS', cost: 0.5, price: 1 });

const doc = async (type, partner, sku, qty, price) => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse: '默认仓',
    lines: [{ sku, product_name: 'P7 ' + sku, qty, price, unit: 'PCS', amount: qty * price }]
  });
  return res.doc;
};

const confirm = async (id) => {
  await call('/api/erp/docs/confirm', {
    id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
};

// W 库存 70，C 净销售额 32.00，成本 15.00，毛利 17.00，毛利率 53.12%
await confirm((await doc('inbound', SUPPLIER, SKU_W, 100, 0.5)).id);
await confirm((await doc('outbound', CUSTOMER, SKU_W, 20, 1)).id);
await confirm((await doc('outbound', CUSTOMER, SKU_W, 10, 1.2)).id);

// RT 进货 50，销售退货 6，进货退货 4 → 净进货金额 46
await confirm((await doc('inbound', SUPPLIER2, SKU_RT, 50, 1)).id);
await confirm((await doc('sales_return', CUSTOMER2, SKU_RT, 3, 2)).id);
await confirm((await doc('purchase_return', SUPPLIER2, SKU_RT, 4, 1)).id);

// N 进了货但从没卖过
await confirm((await doc('inbound', SUPPLIER, SKU_N, 10, 0.5)).id);

// 草稿单
const draftDoc = await doc('outbound', CUSTOMER, SKU_W, 1, 1);
const draftId = draftDoc.id;

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
async function open(viewport, { touch = false, as = login } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter')).forEach((k) => localStorage.removeItem(k));
  }, [as.token, as.user]);
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => m.type() === 'error' && !/Optimize Dep|dynamically imported/.test(m.text()) && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  return { ctx, page, logs };
}
const rowsOf = (page) => page.locator('.zz-applist .el-table__body tr.el-table__row');
const goto = async (page, path) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  await page.locator('.so, .soe, .home').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
};
const fillByLabel = async (page, labelRegex, value) => {
  await page.locator('.el-form-item', { hasText: labelRegex }).first().locator('input, textarea').first().fill(value);
};
const clickButton = async (page, text) => {
  await page.locator('.lfb-chip:visible', { hasText: new RegExp(`^\\s*${text}\\s*$`) }).first().click();
  await page.waitForTimeout(800);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 毛利排行报表
  await goto(page, '/reports/gross-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '毛利排行报表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '毛利排行报表搜索W后恰1行');
  const grossText = await rowsOf(page).first().innerText();
  check(grossText.includes('32.00'), '毛利排行报表行含净销售额32.00');
  check(grossText.includes('17.00'), '毛利排行报表行含毛利17.00');
  check(grossText.includes('53.12%'), '毛利排行报表行含毛利率53.12%');
  const grossHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(grossHead.includes('排名'), '毛利排行报表表头含「排名」');
  check(grossHead.includes('净销售额'), '毛利排行报表表头含「净销售额」');
  check(grossHead.includes('毛利率'), '毛利排行报表表头含「毛利率」');

  // —— 客户排行报表
  await goto(page, '/reports/customer-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '客户排行报表列表可打开无错误');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '客户排行报表搜索客户后恰1行');
  const custText = await rowsOf(page).first().innerText();
  check(custText.includes('32.00'), '客户排行报表行含净销售额32.00');
  const custHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(custHead.includes('客户'), '客户排行报表表头含「客户」');
  check(custHead.includes('最近成交日'), '客户排行报表表头含「最近成交日」');

  // —— 进货排行报表
  await goto(page, '/reports/purchase-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货排行报表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '进货排行报表搜索W后恰1行');
  const purchText = await rowsOf(page).first().innerText();
  check(purchText.includes('50.00'), '进货排行报表行含净进货金额50.00');
  const purchHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(purchHead.includes('净进货金额'), '进货排行报表表头含「净进货金额」');

  // —— 供应商排行报表
  await goto(page, '/reports/supplier-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '供应商排行报表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SUPPLIER2);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '供应商排行报表搜索二供后恰1行');
  const supplText = await rowsOf(page).first().innerText();
  check(supplText.includes('46.00'), '供应商排行报表行含净进货金额46.00');
  const supplHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(supplHead.includes('供应商'), '供应商排行报表表头含「供应商」');

  // —— 销售退货排行
  await goto(page, '/reports/return-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售退货排行列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_RT);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '销售退货排行搜索RT后恰1行');
  const retText = await rowsOf(page).first().innerText();
  check(retText.includes('6.00'), '销售退货排行行含退货金额6.00');
  const retHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(retHead.includes('退货金额'), '销售退货排行表头含「退货金额」');

  // —— 进货退货排行
  await goto(page, '/reports/purchase-return-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货退货排行列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_RT);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '进货退货排行搜索RT后恰1行');
  const purchRetText = await rowsOf(page).first().innerText();
  check(purchRetText.includes('4.00'), '进货退货排行行含退货金额4.00');

  // —— 进销存综合分析
  await goto(page, '/reports/psi');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进销存综合分析列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '进销存综合分析搜索W后恰1行');
  const psiText = await rowsOf(page).first().innerText();
  check(psiText.includes('100'), '进销存综合分析行含期初数量100');
  check(psiText.includes('70'), '进销存综合分析行含期末数量70');
  const psiHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(psiHead.includes('期初数量'), '进销存综合分析表头含「期初数量」');
  check(psiHead.includes('本期入库'), '进销存综合分析表头含「本期入库」');
  check(psiHead.includes('期末金额'), '进销存综合分析表头含「期末金额」');

  // —— 客户分层管理
  await goto(page, '/reports/tier');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '客户分层管理列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '内容' }).count()) === 1, '客户分层管理含「内容」筛选组');
  await clickButton(page, '分层合计');
  await page.waitForTimeout(600);
  const tierTotalRows = await rowsOf(page).allTextContents();
  check(tierTotalRows.length >= 3, '客户分层管理分层合计至少3行');
  for (const row of tierTotalRows) {
    check(row.includes('分层合计'), `分层合计行含「分层合计」: ${row}`);
  }
  await clickButton(page, '分层合计'); // 再点一次取消
  await page.waitForTimeout(600);
  await clickButton(page, '客户明细');
  await page.waitForTimeout(600);
  const tierDetailRows = await rowsOf(page).allTextContents();
  for (const row of tierDetailRows) {
    check(!row.includes('（分层合计）'), `客户明细行不含「（分层合计）」: ${row}`);
  }
  const tierHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(tierHead.includes('分层'), '客户分层管理表头含「分层」');
  check(tierHead.includes('应收余额'), '客户分层管理表头含「应收余额」');

  // —— 操作员日报
  await goto(page, '/reports/op-daily');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '操作员日报列表可打开无错误');
  check((await rowsOf(page).count()) >= 1, '操作员日报至少1行');
  const opFirstText = await rowsOf(page).first().innerText();
  check(opFirstText.includes('陈犇'), '操作员日报第一行含操作员陈犇');
  const opHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(opHead.includes('操作员'), '操作员日报表头含「操作员」');
  check(opHead.includes('单据类型'), '操作员日报表头含「单据类型」');
  check(opHead.includes('已过账'), '操作员日报表头含「已过账」');
  const opFullText = await page.locator('.zz-applist').innerText();
  check(opFullText.includes('销售单') || opFullText.includes('进货单'), '操作员日报整表含中文单据类型');

  // —— 业务员业绩分析
  await goto(page, '/reports/sales-perf');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '业务员业绩分析列表可打开无错误');
  await page.locator('.lfb-search input').fill('陈犇');
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '业务员业绩分析搜索陈犇后恰1行');
  const perfHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(perfHead.includes('业务员'), '业务员业绩分析表头含「业务员」');
  check(perfHead.includes('实际销售金额'), '业务员业绩分析表头含「实际销售金额」');

  // —— 复购率统计
  await goto(page, '/reports/repurchase');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '复购率统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '复购率统计搜索客户后恰1行');
  const repurchaseText = await rowsOf(page).first().innerText();
  check(repurchaseText.includes('66.70%'), '复购率统计行含复购率66.70%（后端把草稿也算成交：3 单）');
  const repurchaseHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(repurchaseHead.includes('成交单数'), '复购率统计表头含「成交单数」');
  check(repurchaseHead.includes('复购率'), '复购率统计表头含「复购率」');
  await clickButton(page, '异常');
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '复购率统计点「异常」后0行');
  await clickButton(page, '正常');
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '复购率统计点「正常」后1行');

  // —— 铺货分析
  await goto(page, '/reports/dist-analysis');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '铺货分析列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '铺货分析搜索W后恰1行');
  const distText = await rowsOf(page).first().innerText();
  check(distText.includes('70'), '铺货分析行含铺货数量70');
  const distHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(distHead.includes('铺货仓库数'), '铺货分析表头含「铺货仓库数」');

  // —— 库存分布表
  await goto(page, '/stock/dist');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存分布表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '库存分布表搜索W后恰1行');
  const stockDistText = await rowsOf(page).first().innerText();
  check(stockDistText.includes('70'), '库存分布表行含本仓库存70');
  const stockDistHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(stockDistHead.includes('本仓库存'), '库存分布表表头含「本仓库存」');
  check(stockDistHead.includes('占用仓数'), '库存分布表表头含「占用仓数」');

  // —— 库存周转率报表
  await goto(page, '/stock/turnover');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存周转率报表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '库存周转率报表搜索W后恰1行');
  const turnoverText = await rowsOf(page).first().innerText();
  check(turnoverText.includes('70'), '库存周转率报表行含期末数量70');
  check(turnoverText.includes('30'), '库存周转率报表行含销售数量30');
  const turnoverHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(turnoverHead.includes('周转次数'), '库存周转率报表表头含「周转次数」');
  check(turnoverHead.includes('周转天数'), '库存周转率报表表头含「周转天数」');

  // —— 库存库龄分析
  await goto(page, '/stock/aging');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存库龄分析列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '库存库龄分析搜索W后恰1行');
  const agingHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(agingHead.includes('库龄分段'), '库存库龄分析表头含「库龄分段」');
  await clickButton(page, '0-30天');
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '库存库龄分析点「0-30天」后1行');
  await clickButton(page, '180天以上');
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '库存库龄分析点「180天以上」后0行');

  // —— 库存ABC分析
  await goto(page, '/stock/abc');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存ABC分析列表可打开无错误');
  await page.locator('.lfb-search input').fill(stamp);
  await page.waitForTimeout(800);
  const abcCount = await rowsOf(page).count();
  check(abcCount >= 3, `库存ABC分析搜索stamp后至少3行（实际${abcCount}）`);
  const abcHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(abcHead.includes('ABC'), '库存ABC分析表头含「ABC」');
  check(abcHead.includes('累计占比'), '库存ABC分析表头含「累计占比」');
  const abcTotalRows = await rowsOf(page).count();
  await clickButton(page, 'A');
  await page.waitForTimeout(600);
  const abcA = await rowsOf(page).count();
  await clickButton(page, 'B');
  await page.waitForTimeout(600);
  const abcB = await rowsOf(page).count();
  await clickButton(page, 'C');
  await page.waitForTimeout(600);
  const abcC = await rowsOf(page).count();
  check(abcA + abcB + abcC === abcTotalRows, `ABC筛选行数和等于总数：${abcA}+${abcB}+${abcC}=${abcA+abcB+abcC} === ${abcTotalRows}`);

  // —— 滞销 / 未销售分析
  await goto(page, '/stock/slow-moving');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '滞销/未销售分析列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_N);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '滞销分析搜索N后恰1行');
  const slowHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  const unSellColIndex = slowHead.findIndex((t) => t.includes('未销售天数'));
  check(unSellColIndex >= 0, '滞销分析表头含「未销售天数」');
  const slowNCells = await rowsOf(page).first().locator('td').allTextContents();
  check(slowNCells[unSellColIndex] === '', '滞销分析搜索N行的未销售天数为空');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '滞销分析搜索W后恰1行');
  const slowWCells = await rowsOf(page).first().locator('td').allTextContents();
  check(slowWCells[unSellColIndex] === '0', '滞销分析搜索W行的未销售天数为0');

  // —— 单据综合统计
  await goto(page, '/reports/doc-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '单据综合统计列表可打开无错误');
  check((await rowsOf(page).count()) >= 5, '单据综合统计至少5行');
  const docStatsFullText = await page.locator('.zz-applist').innerText();
  check(docStatsFullText.includes('销售单'), '单据综合统计整表含「销售单」');
  const docStatsHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(docStatsHead.includes('草稿'), '单据综合统计表头含「草稿」');
  check(docStatsHead.includes('已过账'), '单据综合统计表头含「已过账」');
  check(docStatsHead.includes('作废'), '单据综合统计表头含「作废」');

  // —— 业务草稿
  await goto(page, '/drafts');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '业务草稿列表可打开无错误');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) >= 1, '业务草稿搜索客户后至少1行');
  const draftRowsText = await rowsOf(page).allTextContents();
  for (const row of draftRowsText) {
    check(row.includes('草稿'), `草稿行含「草稿」: ${row}`);
  }
  check((await page.locator('.lfb-group', { hasText: '状态' }).count()) === 0, '业务草稿不含「状态」筛选组');
  await rowsOf(page).first().click();
  await page.waitForURL(`**/sales/outbound/${draftId}`);
  await page.waitForTimeout(600);
  await page.goto(web + '/drafts', { waitUntil: 'networkidle' });
  await page.waitForTimeout(600);

  // —— 价格跟踪报表
  await goto(page, '/reports/price-track');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '价格跟踪报表列表可打开无错误');
  const priceHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(priceHead.includes('供应商名称'), '价格跟踪报表表头含「供应商名称」');
  check(priceHead.includes('最近单价'), '价格跟踪报表表头含「最近单价」');
  await page.locator('.lfb-search input').fill(SUPPLIER);
  await page.waitForTimeout(800);
  const priceRows = await rowsOf(page).allTextContents();
  const hasWInPrice = priceRows.some((t) => t.includes(SKU_W) && t.includes('0.50'));
  check(hasWInPrice, '价格跟踪报表搜索供应商含W SKU和0.50');
  await clickButton(page, '销售价');
  await page.waitForTimeout(600);
  const salesHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesHead.includes('客户名称'), '价格跟踪报表点销售价后表头含「客户名称」');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  const salesRows = await rowsOf(page).allTextContents();
  const hasWInSales = salesRows.some((t) => t.includes(SKU_W));
  check(hasWInSales, '价格跟踪报表销售价搜索客户含W SKU');
  const salesRow = salesRows.find((t) => t.includes(SKU_W));
  if (salesRow) {
    await rowsOf(page).nth(salesRows.indexOf(salesRow)).click();
    await page.waitForURL(/\/sales\/outbound\/\d+/);
    await page.waitForTimeout(600);
    await page.goto(web + '/reports/price-track', { waitUntil: 'networkidle' });
    await page.waitForTimeout(600);
  }

  // —— 侧栏菜单检查
  await goto(page, '/stock/abc');
  if (!(await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*库存ABC分析\s*$/ }).count())) {
    await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*库存\s*$/ }).first().click();
    await page.waitForTimeout(600);
  }
  await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*库存ABC分析\s*$/ }).first().click();
  await page.waitForURL('**/stock/abc');
  await page.waitForTimeout(800);
  check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '侧栏点库存ABC分析进入 Vue 页，无 iframe');

  // —— 导出
  await goto(page, '/reports/gross-rank');
  const downloadPromise = page.waitForEvent('download');
  await page.locator('.lfb-actions .el-button', { hasText: '导出' }).first().click();
  await page.waitForTimeout(1000);
  const download = await downloadPromise;
  const fileName = download.suggestedFilename();
  check(fileName.includes('毛利排行报表'), `导出文件名含「毛利排行报表」: ${fileName}`);

  await ctx.close();
}

// —— 窄屏
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });

  for (const [path, name] of [
    ['/reports/gross-rank', '毛利排行报表'],
    ['/reports/tier', '客户分层管理'],
    ['/reports/repurchase', '复购率统计'],
    ['/stock/aging', '库存库龄分析'],
    ['/stock/abc', '库存ABC分析'],
    ['/stock/slow-moving', '滞销/未销售分析'],
    ['/reports/doc-stats', '单据综合统计'],
    ['/drafts', '业务草稿'],
    ['/reports/price-track', '价格跟踪报表']
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `窄屏${name}默认表格`);
    check(barH < 70, `窄屏${name}筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `窄屏${name}有数据行：${await rowsOf(page).count()}`);
    await page.locator('.lfb-adv').click();
    await page.locator('.lfb-adv-drawer .lfb-adv-body').waitFor();
    await page.waitForTimeout(400);
    if (path === '/reports/tier') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '内容' }).isVisible(), `窄屏${name}高级查询抽屉含「内容」`);
    if (path === '/reports/price-track') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '价格' }).isVisible(), `窄屏${name}高级查询抽屉含「价格」`);
    await page.keyboard.press('Escape');
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    await page.screenshot({ path: `${out}/b7-${path.split('/').pop()}-narrow.png` });
  }

  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
