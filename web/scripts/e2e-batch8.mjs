// 第八批（新增只读报表页）e2e：20个只读报表页；窄屏一行筛选条；导出校验。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch8.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const CUSTOMER = `P8客户${stamp}`;
const SUPPLIER = `P8供应商${stamp}`;
const SUPPLIER2 = `P8二供${stamp}`;
const SKU_W = `P8W-${stamp}`;
const PNAME_W = `P8 ${SKU_W}`;

// 数据准备
await call('/api/erp/partners', { name: CUSTOMER, kind: 'customer' });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier' });
await call('/api/erp/partners', { name: `P8运输${stamp}`, kind: 'supplier' });
await call('/api/erp/products', { sku: SKU_W, name: PNAME_W, unit: 'PCS', cost: 0.5, price: 1 });

const doc = async (type, partner, sku, qty, price, warehouse = '默认仓', warehouse_to = undefined) => {
  const lines = [{ sku, product_name: 'P8 ' + sku, qty, price, unit: 'PCS', amount: qty * price }];
  const body = { type, partner, warehouse, lines };
  if (warehouse_to) body.warehouse_to = warehouse_to;
  const res = await call('/api/erp/docs', body);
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

// W 库存：100 inbound + 5 other_in = 105；outbound 30；other_out 2；stock_transfer 3（默认仓→二仓）
// 净销售额：32.00，成本 15.00，毛利 17.00，毛利率 53.12%
await confirm((await doc('inbound', SUPPLIER, SKU_W, 100, 0.5)).id);
await confirm((await doc('outbound', CUSTOMER, SKU_W, 20, 1)).id);
await confirm((await doc('outbound', CUSTOMER, SKU_W, 10, 1.2)).id);
await confirm((await doc('other_in', '期初', SKU_W, 5, 0.5)).id);
await confirm((await doc('other_out', '', SKU_W, 2, 0.5)).id);

// 创建二仓
await call('/api/erp/warehouses', { name: '二仓' });
await confirm((await doc('stock_transfer', '', SKU_W, 3, 0, '默认仓', '二仓')).id);

// 资金单
const cashDoc = async (type, partner, amount) => {
  const res = await call('/api/erp/docs', { type, partner, warehouse: '默认仓', amount });
  await confirm(res.doc.id);
};
await cashDoc('receipt', CUSTOMER, 200);
await cashDoc('payment', SUPPLIER, 100);
await cashDoc('other_expense', `P8运输${stamp}`, 30);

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

  // —— 进货单统计
  await goto(page, '/reports/inbound-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货单统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '进货单统计搜索W后恰1行');
  const inboundText = await rowsOf(page).first().innerText();
  check(inboundText.includes('100'), '进货单统计行含数量100');
  check(inboundText.includes('50.00'), '进货单统计行含金额50.00');
  const inboundHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(inboundHead.includes('商品名称'), '进货单统计表头含「商品名称」');
  check(inboundHead.includes('商品编号'), '进货单统计表头含「商品编号」');
  check(inboundHead.includes('笔数'), '进货单统计表头含「笔数」');
  check(inboundHead.includes('数量'), '进货单统计表头含「数量」');
  check(inboundHead.includes('金额'), '进货单统计表头含「金额」');
  await clickButton(page, '按仓库');
  await page.waitForTimeout(600);
  const inboundHead2 = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(inboundHead2.includes('仓库'), '进货单统计点「按仓库」后表头含「仓库」');
  await page.locator('.lfb-search input').fill('');
  await clickButton(page, '按日期');
  await page.waitForTimeout(600);
  const inboundHead3 = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(inboundHead3.includes('业务日期'), '进货单统计点「按日期」后表头含「业务日期」');
  const dateText = await rowsOf(page).first().locator('td').nth(inboundHead3.indexOf('业务日期')).innerText();
  check(dateText.match(/^\d{4}-\d{2}-\d{2}$/), `进货单统计日期格式正确: ${dateText}`);

  // —— 销售单统计
  await goto(page, '/reports/outbound-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售单统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '销售单统计搜索W后恰1行');
  const outboundText = await rowsOf(page).first().innerText();
  check(outboundText.includes('30'), '销售单统计行含数量30');
  check(outboundText.includes('32.00'), '销售单统计行含净销售额32.00');

  // —— 移仓单统计
  await goto(page, '/reports/transfer-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '移仓单统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '移仓单统计搜索W后恰1行');
  const transferText = await rowsOf(page).first().innerText();
  check(transferText.includes('3'), '移仓单统计行含数量3');

  // —— 其他入库单统计
  await goto(page, '/reports/other-in-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他入库单统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '其他入库单统计搜索W后恰1行');
  const otherInText = await rowsOf(page).first().innerText();
  check(otherInText.includes('5'), '其他入库单统计行含数量5');

  // —— 其他出库单统计
  await goto(page, '/reports/other-out-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他出库单统计列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '其他出库单统计搜索W后恰1行');
  const otherOutText = await rowsOf(page).first().innerText();
  check(otherOutText.includes('2'), '其他出库单统计行含数量2');

  // —— 拆装单统计
  await goto(page, '/reports/asm-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '拆装单统计列表可打开无错误');
  const asmHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(asmHead.includes('笔数'), '拆装单统计表头含「笔数」');

  // —— 商品销售分析
  await goto(page, '/reports/product-sales');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '商品销售分析列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '维度' }).first().locator('.lfb-chip.is-on', { hasText: '按商品' }).count()) === 1, '商品销售分析「按商品」选中态');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '商品销售分析搜索W后恰1行');
  const prodSalesText = await rowsOf(page).first().innerText();
  check(prodSalesText.includes('32.00'), '商品销售分析行含净销售额32.00');
  check(prodSalesText.includes('17.00'), '商品销售分析行含毛利17.00');

  // —— 客户销售分析
  await goto(page, '/reports/customer-sales');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '客户销售分析列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '维度' }).first().locator('.lfb-chip.is-on', { hasText: '按客户' }).count()) === 1, '客户销售分析「按客户」选中态');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '客户销售分析搜索客户后恰1行');
  const custSalesText = await rowsOf(page).first().innerText();
  check(custSalesText.includes('32.00'), '客户销售分析行含净销售额32.00');

  // —— 收款统计
  await goto(page, '/reports/receipt-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '收款统计列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '收款统计不含「期间」组');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '收款统计搜索客户后恰1行');
  const receiptText = await rowsOf(page).first().innerText();
  check(receiptText.includes('200.00'), '收款统计行含收款金额200.00');
  const receiptHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(receiptHead.includes('收款笔数'), '收款统计表头含「收款笔数」');
  check(receiptHead.includes('收款金额'), '收款统计表头含「收款金额」');

  // —— 付款统计
  await goto(page, '/reports/payment-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '付款统计列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '付款统计不含「期间」组');
  await page.locator('.lfb-search input').fill(SUPPLIER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '付款统计搜索供应商后恰1行');
  const paymentText = await rowsOf(page).first().innerText();
  check(paymentText.includes('100.00'), '付款统计行含付款金额100.00');

  // —— 费用报表
  await goto(page, '/reports/expense');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '费用报表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '费用报表不含「期间」组');
  check((await page.locator('.lfb-group', { hasText: '分段' }).count()) === 1, '费用报表含「分段」组');
  await clickButton(page, '按月');
  await page.waitForTimeout(600);
  const expenseRows = await rowsOf(page).allTextContents();
  const hasMonth = expenseRows.every((t) => t.match(/\d{4}-\d{2}/));
  check(hasMonth, '费用报表按月后所有行第二列含月份');
  await clickButton(page, '按月'); // 再点一次取消
  await page.waitForTimeout(600);
  await clickButton(page, '按科目 / 摘要');
  await page.waitForTimeout(600);
  await page.locator('.lfb-search input').fill(`P8运输${stamp}`);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '费用报表按科目搜索运输后恰1行');
  const expenseTransText = await rowsOf(page).first().innerText();
  check(expenseTransText.includes('30.00'), '费用报表行含金额30.00');

  // —— 收入报表
  await goto(page, '/reports/income');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '收入报表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '收入报表不含「期间」组');
  check((await rowsOf(page).count()) >= 1, '收入报表至少1行');
  const incomeHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(incomeHead.includes('月份'), '收入报表表头含「月份」');
  check(incomeHead.includes('收款金额'), '收入报表表头含「收款金额」');

  // —— 赠品报表
  await goto(page, '/reports/gift');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '赠品报表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '赠品报表不含「期间」组');
  const giftHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(giftHead.includes('销售单号'), '赠品报表表头含「销售单号」');

  // —— 分享历史
  await goto(page, '/reports/share-history');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '分享历史列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '分享历史不含「期间」组');
  const shareHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(shareHead.includes('分享时间'), '分享历史表头含「分享时间」');

  // —— 成本重算报告
  await goto(page, '/stock/cost-report');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '成本重算报告列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '成本重算报告不含「期间」组');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 2, '成本重算报告搜索W后 2 行（默认仓 + 二仓）');
  const costText = await rowsOf(page).first().innerText();
  check((await page.locator('.zz-applist .el-table__body').innerText()).includes('70'), '成本重算报告含默认仓库存 70');
  const costHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(costHead.includes('成本均价'), '成本重算报告表头含「成本均价」');
  check(costHead.includes('库存成本'), '成本重算报告表头含「库存成本」');

  // —— 往来统计
  await goto(page, '/reports/partner-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '往来统计列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '往来统计不含「期间」组');
  check((await page.locator('.lfb-group', { hasText: '往来' }).first().locator('.lfb-chip.is-on', { hasText: '客户应收' }).count()) === 1, '往来统计默认「客户应收」选中态');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '往来统计搜索客户后恰1行');
  const partnerText = await rowsOf(page).first().innerText();
  check(partnerText.includes('32.00'), '往来统计行含净销售额32.00');
  check(partnerText.includes('200.00'), '往来统计行含收款金额200.00');
  await clickButton(page, '供应商应付');
  await page.waitForTimeout(600);
  const partnerHead2 = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(partnerHead2.includes('供应商'), '往来统计点「供应商应付」后表头含「供应商」');
  check(partnerHead2.includes('应付余额'), '往来统计点「供应商应付」后表头含「应付余额」');
  await page.locator('.lfb-search input').fill(SUPPLIER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '往来统计搜索供应商后恰1行');
  const partnerSupText = await rowsOf(page).first().innerText();
  check(partnerSupText.includes('50.00'), '往来统计行含应付余额50.00');

  // —— 客户分析报表
  await goto(page, '/reports/customer-analysis');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '客户分析报表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '客户分析报表含「期间」组');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(800);
  check((await rowsOf(page).count()) === 1, '客户分析报表搜索客户后恰1行');
  const custAnalysisText = await rowsOf(page).first().innerText();
  check(custAnalysisText.includes('32.00'), '客户分析报表行含净销售额32.00');
  const custAnalysisHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(custAnalysisHead.includes('交易次数'), '客户分析报表表头含「交易次数」');
  check(custAnalysisHead.includes('环比'), '客户分析报表表头含「环比」');
  check(custAnalysisHead.includes('同比'), '客户分析报表表头含「同比」');

  // —— 利润表
  await goto(page, '/reports/finance-pl');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '利润表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '利润表含「期间」组');
  check((await page.locator('.lfb-group', { hasText: '内容' }).count()) === 1, '利润表含「内容」组');
  check((await rowsOf(page).count()) >= 4, '利润表至少4行');
  await clickButton(page, '收入构成');
  await page.waitForTimeout(600);
  const plIncomeRows = await rowsOf(page).allTextContents();
  const incomeAllContain = plIncomeRows.every((t) => t.includes('收入构成'));
  check(incomeAllContain, '利润表收入构成行均含「收入构成」');
  await clickButton(page, '支出构成');
  await page.waitForTimeout(600);
  const plExpenseRows = await rowsOf(page).allTextContents();
  const expenseAllContain = plExpenseRows.every((t) => t.includes('支出构成'));
  check(expenseAllContain, '利润表支出构成行均含「支出构成」');
  await clickButton(page, '汇总');
  await page.waitForTimeout(600);
  const plSummaryText = await page.locator('.zz-applist').innerText();
  check(plSummaryText.includes('营业利润'), '利润表汇总行含「营业利润」');
  const plHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(plHead.includes('项目'), '利润表表头含「项目」');
  check(plHead.includes('本期发生'), '利润表表头含「本期发生」');

  // —— 资产负债表
  await goto(page, '/reports/finance-balance');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '资产负债表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '资产负债表含「期间」组');
  check((await rowsOf(page).count()) >= 8, '资产负债表至少8行');
  const balanceFullText = await page.locator('.zz-applist').innerText();
  check(balanceFullText.includes('资产合计'), '资产负债表整表含「资产合计」');
  check(balanceFullText.includes('应收账款'), '资产负债表整表含「应收账款」');
  check(balanceFullText.includes('存货'), '资产负债表整表含「存货」');
  const balanceHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(balanceHead.includes('期初'), '资产负债表表头含「期初」');
  check(balanceHead.includes('期末'), '资产负债表表头含「期末」');

  // —— 现金流量表
  await goto(page, '/reports/finance-cf');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '现金流量表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '现金流量表含「期间」组');
  check((await rowsOf(page).count()) >= 1, '现金流量表至少1行');
  const cfFullText = await page.locator('.zz-applist').innerText();
  check(cfFullText.includes('现金'), '现金流量表整表含「现金」');
  const cfHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(cfHead.includes('资金流入'), '现金流量表表头含「资金流入」');
  check(cfHead.includes('资金流出'), '现金流量表表头含「资金流出」');

  // —— 侧栏别名：现金流量表
  await goto(page, '/reports/finance-cf');
  if (!(await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*现金流量表\s*$/ }).count())) {
    await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*报表\s*$/ }).first().click();
    await page.waitForTimeout(600);
  }
  const cfItem = page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*现金流量表\s*$/ }).first();
  await cfItem.scrollIntoViewIfNeeded();
  await cfItem.click();
  await page.waitForURL('**/reports/finance-cf');
  await page.waitForTimeout(800);
  check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '侧栏点现金流量表进入 Vue 页，无 iframe');

  // —— 导出
  await goto(page, '/reports/outbound-stats');
  const downloadPromise = page.waitForEvent('download');
  await page.locator('.lfb-actions .el-button', { hasText: '导出' }).first().click();
  await page.waitForTimeout(1000);
  const download = await downloadPromise;
  const fileName = download.suggestedFilename();
  check(fileName.includes('销售单统计'), `导出文件名含「销售单统计」: ${fileName}`);

  await ctx.close();
}

// —— 窄屏
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });

  for (const [path, name] of [
    ['/reports/inbound-stats', '进货单统计'],
    ['/reports/customer-sales', '客户销售分析'],
    ['/reports/expense', '费用报表'],
    ['/reports/partner-stats', '往来统计'],
    ['/reports/customer-analysis', '客户分析报表'],
    ['/reports/finance-pl', '利润表'],
    ['/reports/finance-balance', '资产负债表'],
    ['/reports/finance-cf', '现金流量表']
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `窄屏${name}默认表格`);
    check(barH < 70, `窄屏${name}筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `窄屏${name}有数据行：${await rowsOf(page).count()}`);
    await page.locator('.lfb-adv').click();
    await page.locator('.lfb-adv-drawer .lfb-adv-body').waitFor();
    await page.waitForTimeout(400);
    if (path === '/reports/finance-pl') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '内容' }).isVisible(), `窄屏${name}高级查询抽屉含「内容」`);
    if (path === '/reports/partner-stats') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '往来' }).isVisible(), `窄屏${name}高级查询抽屉含「往来」`);
    await page.keyboard.press('Escape');
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    await page.screenshot({ path: `${out}/b8-${path.split('/').pop()}-narrow.png` });
  }

  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
