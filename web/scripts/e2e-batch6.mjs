// 第六批（新增页面）e2e：销售订单执行、进货订单执行、未完成订单、库存预警、预警统计、负库存、零库存、经营历程、历史库存查询；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch6.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const CUSTOMER = `P6客户${stamp}`;
const SUPPLIER = `P6供应商${stamp}`;
const SKU_W = `P6W-${stamp}`;
const SKU_N = `P6N-${stamp}`;
const SKU_Z = `P6Z-${stamp}`;
const PNAME_W = `P6 ${SKU_W}`;
const PNAME_N = `P6 ${SKU_N}`;
const PNAME_Z = `P6 ${SKU_Z}`;

// 数据准备
await call('/api/erp/partners', { name: CUSTOMER, kind: 'customer' });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier' });
await call('/api/erp/products', { sku: SKU_W, name: PNAME_W, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_N, name: PNAME_N, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_Z, name: PNAME_Z, unit: 'PCS', cost: 0.5, price: 1 });

const doc = async (type, partner, sku, qty) => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse: '默认仓',
    lines: [{ sku, product_name: 'P6 ' + sku, qty, price: 1, unit: 'PCS', amount: qty }]
  });
  await call('/api/erp/docs/confirm', {
    id: res.doc.id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
  return res.doc;
};

// W 库存 5，低于预警线 10
await doc('inbound', SUPPLIER, SKU_W, 5);
// N 库存 -3（负库存）
await doc('outbound', CUSTOMER, SKU_N, 3);
// Z 库存 0
await doc('inbound', SUPPLIER, SKU_Z, 4);
await doc('outbound', CUSTOMER, SKU_Z, 4);
// 销售订单（未转单）
const soDoc = await call('/api/erp/docs', {
  type: 'so',
  partner: CUSTOMER,
  warehouse: '默认仓',
  lines: [{ sku: SKU_W, product_name: PNAME_W, qty: 50, price: 1, unit: 'PCS', amount: 50 }]
});
const soId = soDoc.doc.id;
// 进货订单（未转单）
const poDoc = await call('/api/erp/docs', {
  type: 'po',
  partner: SUPPLIER,
  warehouse: '默认仓',
  lines: [{ sku: SKU_W, product_name: PNAME_W, qty: 40, price: 1, unit: 'PCS', amount: 40 }]
});
const poId = poDoc.doc.id;
for (const id of [soId, poId]) await call('/api/erp/docs/confirm', { id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });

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
  await page.locator('.el-button', { hasText: text }).first().click();
  await page.waitForTimeout(600);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 销售订单执行表
  await goto(page, '/reports/so-exec');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '销售订单执行表列表可打开无错误');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售订单执行表搜索客户后恰1行');
  const soExecText = await rowsOf(page).first().innerText();
  check(soExecText.includes('50'), '销售订单执行表行含「50」');
  check(soExecText.includes(CUSTOMER), '销售订单执行表行含客户名');
  const soExecHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(soExecHead.includes('订单编号'), '销售订单执行表表头含「订单编号」');
  check(soExecHead.includes('执行状态'), '销售订单执行表表头含「执行状态」');
  check(soExecHead.includes('订货数量'), '销售订单执行表表头含「订货数量」');
  check(soExecHead.includes('未转数量'), '销售订单执行表表头含「未转数量」');
  check(soExecHead.includes('执行进度'), '销售订单执行表表头含「执行进度」');
  check((await page.locator('.lfb-group', { hasText: '执行' }).count()) === 1, '销售订单执行表含「执行」筛选组');
  await page.locator('.lfb-group', { hasText: '执行' }).locator('.lfb-chip', { hasText: '已完成' }).first().click();
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '销售订单执行表点「已完成」后0行');
  await page.locator('.lfb-group', { hasText: '执行' }).locator('.lfb-chip', { hasText: '未完成' }).first().click();
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '销售订单执行表点「未完成」后1行');
  const soExecTotal = await page.locator('.so-total').innerText();
  check(soExecTotal.includes('未转数量'), '销售订单执行表合计栏含「未转数量」');
  await rowsOf(page).first().click();
  await page.waitForURL(`**/sales/orders/${soId}`);
  await page.waitForTimeout(600);
  await page.goto(web + '/reports/so-exec', { waitUntil: 'networkidle' });
  await page.waitForTimeout(600);

  // —— 进货订单执行表
  await goto(page, '/reports/po-exec');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货订单执行表列表可打开无错误');
  await page.locator('.lfb-search input').fill(SUPPLIER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '进货订单执行表搜索供应商后恰1行');
  const poExecHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(poExecHead.includes('供应商'), '进货订单执行表表头含「供应商」');
  await rowsOf(page).first().click();
  await page.waitForURL(`**/purchase/orders/${poId}`);
  await page.waitForTimeout(600);
  await page.goto(web + '/reports/po-exec', { waitUntil: 'networkidle' });
  await page.waitForTimeout(600);

  // —— 未完成订单表
  await goto(page, '/reports/open-orders');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '未完成订单表列表可打开无错误');
  await page.locator('.lfb-search input').fill(stamp);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 2, '未完成订单表搜索stamp后恰2行');
  const openHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(openHead.includes('订单编号'), '未完成订单表表头含「订单编号」');
  check(openHead.includes('类型'), '未完成订单表表头含「类型」');
  const openText = await rowsOf(page).first().innerText();
  check(openText.includes('销售订单') || openText.includes('进货订单'), '未完成订单表行含「销售订单」或「进货订单」');
  const openTotal = await page.locator('.so-total').innerText();
  check(openTotal.includes('订单数'), '未完成订单表合计栏含「订单数」');

  // —— 库存预警
  await goto(page, '/stock/warning');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存预警列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '库存预警搜索W后恰1行');
  const warningText = await rowsOf(page).first().innerText();
  check(warningText.includes('5'), '库存预警行含库存值5');
  check(warningText.includes('10'), '库存预警行含预警线10');
  const warningHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(warningHead.includes('现有库存'), '库存预警表头含「现有库存」');
  check(warningHead.includes('预警线'), '库存预警表头含「预警线」');
  check(warningHead.includes('缺口'), '库存预警表头含「缺口」');
  const warningTotal = await page.locator('.so-total').innerText();
  check(warningTotal.includes('预警商品'), '库存预警合计栏含「预警商品」');
  await page.locator('.lfb-search input').fill(SKU_N);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '库存预警搜索N后0行（负库存不计入预警）');

  // —— 库存预警统计
  await goto(page, '/stock/warning-stats');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存预警统计列表可打开无错误');
  check((await rowsOf(page).count()) >= 1, '库存预警统计至少1行');
  const statsHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(statsHead.includes('仓库'), '库存预警统计表头含「仓库」');
  check(statsHead.includes('预警商品数'), '库存预警统计表头含「预警商品数」');
  const statsRowsText = await rowsOf(page).allTextContents();
  check(statsRowsText.some((t) => t.includes('默认仓')), '库存预警统计含「默认仓」行');

  // —— 负库存查询
  await goto(page, '/stock/negative');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '负库存查询列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_N);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '负库存查询搜索N后恰1行');
  const negativeText = await rowsOf(page).first().innerText();
  check(negativeText.includes('-3'), '负库存查询行含-3');
  const negativeHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(negativeHead.includes('负库存数量'), '负库存查询表头含「负库存数量」');
  const negativeTotal = await page.locator('.so-total').innerText();
  check(negativeTotal.includes('负库存合计'), '负库存查询合计栏含「负库存合计」');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '负库存查询搜索W后0行');

  // —— 零库存查询
  await goto(page, '/stock/zero');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '零库存查询列表可打开无错误');
  await page.locator('.lfb-search input').fill(SKU_Z);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '零库存查询搜索Z后恰1行');
  const zeroHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(zeroHead.includes('账面库存'), '零库存查询表头含「账面库存」');
  check(zeroHead.includes('空库天数'), '零库存查询表头含「空库天数」');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 0, '零库存查询搜索W后0行');

  // —— 经营历程
  await goto(page, '/history');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '经营历程列表可打开无错误');
  await page.locator('.lfb-search input').fill(CUSTOMER);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) >= 3, '经营历程搜索客户后至少3行');
  const historyHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(historyHead.includes('单据类型'), '经营历程表头含「单据类型」');
  check(historyHead.includes('单据编号'), '经营历程表头含「单据编号」');
  await page.locator('.lfb-group', { hasText: '类别' }).locator('.lfb-chip', { hasText: '订单' }).first().click();
  await page.waitForTimeout(600);
  const orderRows = await rowsOf(page).allTextContents();
  for (const row of orderRows) {
    check(row.includes('销售订单') || row.includes('进货订单'), `经营历程订单筛选后行含订单类型：${row}`);
  }
  const rowCountAfterOrder = await rowsOf(page).count();
  check(rowCountAfterOrder > 0 && rowCountAfterOrder < 3, '经营历程点订单后行数减少');
  await page.locator('.lfb-group', { hasText: '类别' }).locator('.lfb-chip', { hasText: '全部' }).first().click();
  await page.waitForTimeout(600);
  await page.locator('.lfb-group', { hasText: '类别' }).locator('.lfb-chip', { hasText: '订单' }).first().click();
  await page.waitForTimeout(600);
  await rowsOf(page).first().click();
  await page.waitForURL(/\/(sales|purchase)\/orders\/\d+/);
  await page.waitForTimeout(600);
  await page.goto(web + '/history', { waitUntil: 'networkidle' });
  await page.waitForTimeout(600);

  // —— 历史库存查询
  await goto(page, '/stock/history');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '历史库存查询列表可打开无错误');
  check((await rowsOf(page).count()) === 0, '历史库存查询初始无数据行');
  const emptyText = await page.locator('.zz-applist').first().innerText();
  check(emptyText.includes('输入商品编号'), '历史库存查询空态含「输入商品编号」');
  await page.locator('.lfb-search input').fill(SKU_W);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '历史库存查询搜索W后恰1行');
  const shHead = await page.locator('.zz-applist .el-table__header th').allTextContents();
  check(shHead.includes('业务日期'), '历史库存查询表头含「业务日期」');
  check(shHead.includes('单据类型'), '历史库存查询表头含「单据类型」');
  check(shHead.includes('入库数量'), '历史库存查询表头含「入库数量」');
  check(shHead.includes('出库数量'), '历史库存查询表头含「出库数量」');
  check(shHead.includes('变动后库存'), '历史库存查询表头含「变动后库存」');
  const shText = await rowsOf(page).first().innerText();
  check(shText.includes('进货单'), '历史库存查询行含「进货单」');
  check(shText.includes('5'), '历史库存查询行含库存5');
  const shSum = await page.locator('.sh-sum').innerText();
  check(shSum.includes('期末'), '历史库存查询汇总含「期末」');
  check(shSum.includes('5'), '历史库存查询汇总期末含5');
  await page.locator('.lfb-search input').fill(`P6N-${stamp.slice(0, 5)}`);
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 1, '历史库存查询搜索N前缀后恰1行');
  const shNText = await rowsOf(page).first().innerText();
  check(shNText.includes('销售单'), '历史库存查询搜索N前缀行含「销售单」');
  await page.locator('.lfb-search input').fill(stamp);
  await page.waitForTimeout(600);
  check((await page.locator('.sh-cands').count()) === 1, '历史库存查询搜索stamp出现候选区');
  const cands = await page.locator('.sh-cands button').allTextContents();
  check([SKU_W, SKU_N, SKU_Z].every((k) => cands.some((t) => t.includes(k))), '历史库存查询候选区含W、N、Z');
  await page.locator('.sh-cands button', { hasText: SKU_Z }).first().click();
  await page.waitForTimeout(600);
  check((await rowsOf(page).count()) === 2, '历史库存查询选Z后恰2行');
  const shZSum = await page.locator('.sh-sum').innerText();
  check(shZSum.includes('0'), '历史库存查询选Z汇总期末含0');
  const downloadPromise = page.waitForEvent('download');
  await page.locator('.lfb-actions .el-button', { hasText: '导出' }).first().click();
  await page.waitForTimeout(1000);
  const download = await downloadPromise;
  const fileName = download.suggestedFilename();
  check(fileName.includes('历史库存查询'), `导出文件名含「历史库存查询」: ${fileName}`);

  // —— 侧栏菜单检查
  await goto(page, '/stock/history');
  if (!(await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*库存预警\s*$/ }).count())) {
    await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*库存\s*$/ }).first().click();
    await page.waitForTimeout(600);
  }
  await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*库存预警\s*$/ }).first().click();
  await page.waitForURL('**/stock/warning');
  await page.waitForTimeout(800);
  check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '侧栏点库存预警进入 Vue 页，无 iframe');

  await ctx.close();
}

// —— 窄屏
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });

  for (const [path, name] of [
    ['/reports/so-exec', '销售订单执行表'],
    ['/reports/open-orders', '未完成订单表'],
    ['/stock/warning', '库存预警'],
    ['/stock/negative', '负库存查询'],
    ['/stock/zero', '零库存查询'],
    ['/history', '经营历程'],
    ['/stock/history', '历史库存查询']
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `窄屏${name}默认表格`);
    check(barH < 70, `窄屏${name}筛选条一行（高 ${Math.round(barH)}px）`);
    if (path !== '/stock/history') {
      check((await rowsOf(page).count()) >= 1, `窄屏${name}有数据行：${await rowsOf(page).count()}`);
    }
    await page.locator('.lfb-adv').click();
    await page.locator('.lfb-adv-drawer .lfb-adv-body').waitFor();
    await page.waitForTimeout(400);
    if (path === '/stock/history') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '日期' }).isVisible(), `窄屏${name}高级查询抽屉含「日期」`);
    if (path === '/history') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '类别' }).isVisible(), `窄屏${name}高级查询抽屉含「类别」`);
    if (path === '/reports/so-exec') check(await page.locator('.lfb-adv-drawer .lfb-adv-body', { hasText: '执行' }).isVisible(), `窄屏${name}高级查询抽屉含「执行」`);
    await page.keyboard.press('Escape');
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    if (path === '/stock/history') {
      await page.locator('.lfb-search input').fill(SKU_W);
      await page.waitForTimeout(800);
      check((await rowsOf(page).count()) === 1, `窄屏${name}搜索后有数据`);
    }
    await page.screenshot({ path: `${out}/b6-${path.split('/').pop()}-narrow.png` });
  }

  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
