// 第五批（只读报表页）e2e：销售分析、进货分析、销售明细、进货明细、销售日报、销售排行、仓库库存汇总、利润分析；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch5.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const SKU = `R5-${stamp}`;
const PNAME = `R5 报表端子${stamp}`;
const CUSTOMER = `R5客户${stamp}`;
const SUPPLIER = `R5供应商${stamp}`;

// 数据准备
await call('/api/erp/products', { sku: SKU, name: PNAME, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/partners', { name: CUSTOMER, kind: 'customer' });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier' });
await call('/api/erp/warehouses', { name: '二仓' });

// 进货单
const inboundDoc = await call('/api/erp/docs', {
  type: 'inbound',
  partner: SUPPLIER,
  warehouse: '默认仓',
  lines: [{ sku: SKU, product_name: PNAME, qty: 100, price: 0.5, unit: 'PCS', amount: 50 }]
});
await call('/api/erp/docs/confirm', { id: inboundDoc.doc.id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });

// 销售单1：数量20 单价1
const saleDoc1 = await call('/api/erp/docs', {
  type: 'outbound',
  partner: CUSTOMER,
  warehouse: '默认仓',
  lines: [{ sku: SKU, product_name: PNAME, qty: 20, price: 1, unit: 'PCS', amount: 20 }]
});
await call('/api/erp/docs/confirm', { id: saleDoc1.doc.id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });

// 销售单2：数量10 单价1.2
const saleDoc2 = await call('/api/erp/docs', {
  type: 'outbound',
  partner: CUSTOMER,
  warehouse: '默认仓',
  lines: [{ sku: SKU, product_name: PNAME, qty: 10, price: 1.2, unit: 'PCS', amount: 12 }]
});
await call('/api/erp/docs/confirm', { id: saleDoc2.doc.id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });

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
const dlg = (page) => page.locator('.el-dialog:visible');
const confirmBox = async (page) => {
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(900);
};
const fillByLabel = async (page, labelRegex, value) => {
  await dlg(page).locator('.el-form-item', { hasText: labelRegex }).first().locator('input, textarea').first().fill(value);
};
const selectDropdown = async (page, labelRegex, optionText) => {
  await dlg(page).locator('.el-form-item', { hasText: labelRegex }).first().locator('.el-select__wrapper').click();
  await page.waitForTimeout(400);
  await page.locator('.el-select-dropdown__item:visible', { hasText: optionText }).first().click();
  await page.waitForTimeout(600);
};
const fillNumber = async (page, labelRegex, value) => {
  await dlg(page).locator('.el-form-item', { hasText: labelRegex }).first().locator('.el-input-number input').fill(value);
};
const clickButton = async (page, text) => {
  await page.locator('.el-button', { hasText: text }).first().click();
  await page.waitForTimeout(600);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 销售分析
  await goto(page, '/reports/sales');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售分析列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '销售分析含「期间」筛选组');
  check((await page.locator('.lfb-group:has-text("期间") .lfb-chip.is-on', { hasText: '本月' }).count()) === 1, '销售分析「本月」标签选中态');
  check((await page.locator('.zz-applist .el-table__header th').allTextContents()).includes('序号'), '销售分析表头含「序号」');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售分析搜索客户后恰1行');
  const salesRow = () => page.locator('.zz-applist .el-table__row').first();
  const salesText = await salesRow().innerText();
  check(salesText.includes('32.00'), '销售分析行含「32.00」');
  check(salesText.includes('17.00'), '销售分析行含「17.00」');
  check(salesText.includes('53.12%'), '销售分析行含「53.12%」');
  const salesHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesHead.includes('客户名称'), '销售分析表头含「客户名称」');
  check(salesHead.includes('实际销售额'), '销售分析表头含「实际销售额」');
  check(salesHead.includes('销售毛利'), '销售分析表头含「销售毛利」');
  check(salesHead.includes('毛利率'), '销售分析表头含「毛利率」');
  check(salesHead.includes('应收余额'), '销售分析表头含「应收余额」');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '按商品' }).first().click();
  await page.waitForTimeout(600);
  const salesHeadByProd = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesHeadByProd.includes('商品编号'), '销售分析按商品表头含「商品编号」');
  check(salesHeadByProd.includes('商品名称'), '销售分析按商品表头含「商品名称」');
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售分析按商品搜索SKU后恰1行');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '按业务员' }).first().click();
  await page.waitForTimeout(600);
  const salesHeadBySales = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesHeadBySales.includes('业务员'), '销售分析按业务员表头含「业务员」');
  const totalText = await page.locator('.so-total').innerText();
  check(totalText.includes('销售额'), '销售分析合计栏含「销售额」');
  check(totalText.includes('毛利'), '销售分析合计栏含「毛利」');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '按客户' }).first().click();
  await page.waitForTimeout(800);
  await page.locator('.lfb-group', { hasText: '期间' }).locator('.lfb-chip', { hasText: '上月' }).first().click();
  await page.waitForTimeout(600);
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '销售分析上月搜索客户后0行');
  await page.locator('.lfb-group', { hasText: '期间' }).locator('.lfb-chip', { hasText: '本月' }).first().click();
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(1200);
  check((await rowsOf(page).count()) === 1, '销售分析切回本月搜索客户后1行');
  await page.screenshot({ path: `${out}/b5-sales-wide.png` });

  // —— 进货分析
  await goto(page, '/reports/purchase');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货分析列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '进货分析含「期间」筛选组');
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '进货分析搜索SKU后恰1行');
  const purchaseText = await rowsOf(page).first().innerText();
  check(purchaseText.includes('100'), '进货分析行含「100」');
  check(purchaseText.includes('50.00'), '进货分析行含「50.00」');
  const purchaseHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(purchaseHead.includes('进货数量'), '进货分析表头含「进货数量」');
  check(purchaseHead.includes('进货金额'), '进货分析表头含「进货金额」');
  const purchaseTotal = await page.locator('.so-total').innerText();
  check(purchaseTotal.includes('进货金额'), '进货分析合计栏含「进货金额」');
  await page.screenshot({ path: `${out}/b5-purchase-wide.png` });

  // —— 销售明细表
  await goto(page, '/reports/sales-detail');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售明细表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '销售明细表含「期间」筛选组');
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 2, '销售明细表搜索SKU后恰2行');
  const salesDetailHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesDetailHead.includes('单据编号'), '销售明细表表头含「单据编号」');
  check(salesDetailHead.includes('销售数量'), '销售明细表表头含「销售数量」');
  check(salesDetailHead.includes('销售金额'), '销售明细表表头含「销售金额」');
  check(salesDetailHead.includes('实际金额'), '销售明细表表头含「实际金额」');
  check(salesDetailHead.includes('成本金额'), '销售明细表表头含「成本金额」');
  const salesDetailText = await rowsOf(page).first().innerText();
  check(salesDetailText.includes(CUSTOMER), '销售明细表行含客户名');
  const salesDetailTotal = await page.locator('.so-total').innerText();
  check(salesDetailTotal.includes('销售金额'), '销售明细表合计栏含「销售金额」');
  await page.screenshot({ path: `${out}/b5-sales-detail-wide.png` });

  // —— 进货明细表
  await goto(page, '/reports/purchase-detail');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货明细表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '进货明细表含「期间」筛选组');
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '进货明细表搜索SKU后恰1行');
  const purchaseDetailText = await rowsOf(page).first().innerText();
  check(purchaseDetailText.includes(SUPPLIER), '进货明细表行含供应商名');
  check(purchaseDetailText.includes('进货单'), '进货明细表行含「进货单」');
  const purchaseDetailHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(purchaseDetailHead.includes('进货数量'), '进货明细表表头含「进货数量」');
  check(purchaseDetailHead.includes('实际金额'), '进货明细表表头含「实际金额」');
  await page.screenshot({ path: `${out}/b5-purchase-detail-wide.png` });

  // —— 销售日报
  await goto(page, '/reports/sales-daily');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售日报列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '销售日报含「期间」筛选组');
  const salesDailyHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(salesDailyHead.includes('日期'), '销售日报表头含「日期」');
  check(salesDailyHead.includes('出库金额'), '销售日报表头含「出库金额」');
  check(salesDailyHead.includes('实际销售'), '销售日报表头含「实际销售」');
  check((await rowsOf(page).count()) >= 1, '销售日报至少1行');
  await page.locator('.lfb-group', { hasText: '粒度' }).locator('.lfb-chip', { hasText: '按月' }).first().click();
  await page.waitForTimeout(600);
  const firstRowText = await rowsOf(page).first().innerText();
  check(/(^|\s)\d{4}-\d{2}(\s|$)/.test(firstRowText) && !/\d{4}-\d{2}-\d{2}/.test(firstRowText), `销售日报按月第一行日期是 YYYY-MM（${firstRowText.replace(/\s+/g, ' ').slice(0, 30)}）`);
  await page.screenshot({ path: `${out}/b5-sales-daily-wide.png` });

  // —— 销售排行报表
  await goto(page, '/reports/sales-rank');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售排行报表列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '销售排行报表含「期间」筛选组');
  const rankHeadByProd = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(rankHeadByProd.includes('排名'), '销售排行报表默认商品排行表头含「排名」');
  check(rankHeadByProd.includes('实际销售额'), '销售排行报表默认商品排行表头含「实际销售额」');
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售排行报表搜索SKU后恰1行');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '客户排行' }).first().click();
  await page.waitForTimeout(600);
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售排行报表按客户搜索客户名后恰1行');
  const rankCustomerText = await rowsOf(page).first().innerText();
  check(rankCustomerText.includes('32.00'), '销售排行报表客户排行行含「32.00」');
  await page.screenshot({ path: `${out}/b5-sales-rank-wide.png` });

  // —— 仓库库存汇总
  await goto(page, '/stock/warehouse-summary');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '仓库库存汇总列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 0, '仓库库存汇总不含「期间」筛选组');
  const warehouseHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(warehouseHead.includes('仓库'), '仓库库存汇总表头含「仓库」');
  check(warehouseHead.includes('实际库存'), '仓库库存汇总表头含「实际库存」');
  check(warehouseHead.includes('可用库存'), '仓库库存汇总表头含「可用库存」');
  const warehouseTotal = await page.locator('.so-total').innerText();
  check(warehouseTotal.includes('实际库存'), '仓库库存汇总合计栏含「实际库存」');
  check((await rowsOf(page).count()) >= 1, '仓库库存汇总至少1行');
  await page.screenshot({ path: `${out}/b5-warehouse-summary-wide.png` });

  // —— 利润分析
  await goto(page, '/reports/profit');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '利润分析列表可打开无错误');
  check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '利润分析含「期间」筛选组');
  const profitHeadBySales = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(profitHeadBySales.includes('销售毛利'), '利润分析默认按业务员表头含「销售毛利」');
  check(profitHeadBySales.includes('毛利率'), '利润分析默认按业务员表头含「毛利率」');
  check((await rowsOf(page).count()) >= 1, '利润分析至少1行');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '按客户' }).first().click();
  await page.waitForTimeout(600);
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '利润分析按客户搜索客户名后恰1行');
  const profitCustomerText = await rowsOf(page).first().innerText();
  check(profitCustomerText.includes('32.00'), '利润分析按客户行含「32.00」');
  check(profitCustomerText.includes('17.00'), '利润分析按客户行含「17.00」');
  check(profitCustomerText.includes('53.12%'), '利润分析按客户行含「53.12%」');
  await page.locator('.lfb-group', { hasText: /维度|排行/ }).locator('.lfb-chip', { hasText: '按商品' }).first().click();
  await page.waitForTimeout(600);
  await page.locator('.lfb-search input').fill(SKU);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '利润分析按商品搜索SKU后恰1行');
  const profitProdText = await rowsOf(page).first().innerText();
  check(profitProdText.includes(PNAME), '利润分析按商品行含商品名');
  await page.screenshot({ path: `${out}/b5-profit-wide.png` });

  // —— 侧栏菜单检查
  await goto(page, '/reports/sales');
  if (!(await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*销售分析\s*$/ }).count())) await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*销售\s*$/ }).first().click();
  await page.waitForTimeout(600);
  const salesMenuItems = (await page.locator('.zz-side .el-menu-item:visible').allTextContents()).map((x) => x.trim());
  check(salesMenuItems.includes('销售分析'), '侧栏销售分组含「销售分析」');
  // 销售日报 / 排行 / 明细在「报表」分组的「销售」列里
  await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*报表\s*$/ }).first().click();
  await page.waitForTimeout(600);
  const reportItems = (await page.locator('.zz-side .el-menu-item:visible').allTextContents()).map((x) => x.trim());
  for (const name of ['销售日报', '销售排行报表', '销售明细表', '进货明细表', '利润分析']) check(reportItems.includes(name), `侧栏报表分组含「${name}」`);
  await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*销售日报\s*$/ }).first().click();
  await page.waitForURL('**/reports/sales-daily');
  await page.waitForTimeout(600);
  check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '点「销售日报」进入 Vue 页，无 iframe');
  await page.screenshot({ path: `${out}/b5-sales-menu-wide.png` });

  // —— 导出
  await goto(page, '/reports/sales-detail');
  const downloadPromise = page.waitForEvent('download');
  await page.locator('.lfb-actions .el-button', { hasText: '导出' }).first().click();
  await page.waitForTimeout(1000);
  const download = await downloadPromise;
  const fileName = download.suggestedFilename();
  check(fileName.includes('销售明细表'), `导出文件名含「销售明细表」: ${fileName}`);
  await page.screenshot({ path: `${out}/b5-sales-detail-export-wide.png` });

  await ctx.close();
}

// —— 窄屏
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });

  for (const [path, name] of [
    ['/reports/sales', '销售分析'],
    ['/reports/purchase', '进货分析'],
    ['/reports/sales-detail', '销售明细表'],
    ['/reports/purchase-detail', '进货明细表'],
    ['/reports/sales-daily', '销售日报'],
    ['/reports/sales-rank', '销售排行报表'],
    ['/stock/warehouse-summary', '仓库库存汇总'],
    ['/reports/profit', '利润分析']
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `窄屏${name}默认表格`);
    check(barH < 70, `窄屏${name}筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `窄屏${name}有数据行：${await rowsOf(page).count()}`);
    if (path !== '/stock/warehouse-summary') {
      await page.locator('.lfb-adv').click();
      await page.locator('.lfb-adv-drawer .lfb-adv-body').waitFor();
      await page.waitForTimeout(400);
      check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '期间' }).isVisible(), `窄屏${name}高级查询抽屉含「期间」`);
      await page.keyboard.press('Escape');
      await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    }
    await page.screenshot({ path: `${out}/b5-${path.split('/').pop()}-narrow.png` });
  }

  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
