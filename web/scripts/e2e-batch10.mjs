// 第十批（盘点单 + 账户调整单 + 凭证 + 通用扩展档案17页 + 地址管理 + 侧栏+入口 + 窄屏兼容）e2e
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
const SKU_A = `P10A-${stamp}`;
const SKU_B = `P10B-${stamp}`;
const SKU_C = `P10C-${stamp}`;
const PNAME_A = `P10 ${SKU_A}`;
const PNAME_B = `P10 ${SKU_B}`;
const PNAME_C = `P10 ${SKU_C}`;
const CUSTOMER = `P10客户${stamp}`;
const SUPPLIER = `P10供应商${stamp}`;

// 数据准备
await call('/api/erp/warehouses', { name: '二仓' });
await call('/api/erp/products', { sku: SKU_A, name: PNAME_A, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_B, name: PNAME_B, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_C, name: PNAME_C, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/partners', { name: CUSTOMER, kind: 'customer', contact: `联系人${stamp}`, phone: `13800${stamp}` });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier', contact: `联系人${stamp}`, phone: `13800${stamp}` });

const stockOf = async (sku, wh = '默认仓') => {
  const res = await call('/api/erp/inventory');
  const rows = res.rows || [];
  const row = rows.find(r => r.warehouse === wh && r.sku === sku);
  return row ? Number(row.stock_qty) : 0;
};

const apiDoc = async (type, partner, sku, qty, price, warehouse = '默认仓') => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse,
    lines: [{ sku, product_name: `P10 ${sku}`, qty, price, unit: 'PCS', amount: qty * price }]
  });
  await call('/api/erp/docs/confirm', {
    id: res.doc.id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
  return res.doc.id;
};

// 预置库存：默认仓 PA 10、PB 20、PC 8；二仓 PA 4
await apiDoc('other_in', '', SKU_A, 10, 0.5, '默认仓');
await apiDoc('other_in', '', SKU_B, 20, 0.5, '默认仓');
await apiDoc('other_in', '', SKU_C, 8, 0.5, '默认仓');
await apiDoc('other_in', '', SKU_A, 4, 0.5, '二仓');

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
const lineRows = (page) => page.locator('.soe .el-table__body tr.el-table__row');
const goto = async (page, path) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  await page.locator('.so, .soe, .home, .zz-page').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
};
const fillByLabel = async (page, labelRegex, value) => {
  await page.locator('.el-form-item', { hasText: labelRegex }).first().locator('input, textarea').first().fill(value);
};
const clickButton = async (page, text) => {
  await page.locator('.el-button:visible', { hasText: text }).first().click();
  await page.waitForTimeout(700);
};
const dlg = (page) => page.locator('.el-dialog:visible').first();
const confirmBox = async (page) => {
  while (await page.locator('.el-message-box__btns .el-button--primary').count()) {
    await page.locator('.el-message-box__btns .el-button--primary').click();
    await page.waitForTimeout(900);
  }
};
const pickAccount = async (page, label, value) => {
  await dlg(page).locator('.el-form-item', { hasText: label }).first().locator('.el-select__wrapper').click();
  await page.waitForTimeout(300);
  await page.keyboard.type(value);
  await page.waitForTimeout(300);
  await page.keyboard.press('Enter');
  await page.waitForTimeout(400);
};
const addonRows = async (key) => ((await call(`/api/erp/addon?kind=${key}`)).rows || []);

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // 1. 盘点单新建（调试时可用 SKIP_CHECK=1 跳过这一大段）
  if (!process.env.SKIP_CHECK) {
    await goto(page, '/stock/check');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '盘点单列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    check(page.url().includes('/stock/check/new'), '点击新增进入 /stock/check/new');
    const soe = page.locator('.soe');
    await soe.waitFor();
    check((await soe.innerText()).includes('导入全仓商品'), '盘点单开单页含「导入全仓商品」');
    check((await soe.innerText()).includes('仓库'), '盘点单开单页含「仓库」');
    check(!(await soe.innerText()).includes('客户'), '盘点单开单页不含「客户」');

    // 盘盈：PA 数量 12 → 账面 10，差异 +2
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_A);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_A }).first().click();
    await page.waitForTimeout(600);
    const bookQty = lineRows(page).nth(0).locator('.book').first();
    await bookQty.waitFor({ timeout: 2000 });
    check((await bookQty.innerText()) === '10', 'PA 账面数为 10');
    await page.locator('[data-cell="0|qty"] input').fill('12');
    await page.waitForTimeout(600);
    const diffCell = lineRows(page).nth(0).locator('.diff').first();
    await diffCell.waitFor({ timeout: 2000 });
    check((await diffCell.innerText()) === '+2', 'PA 差异为 +2');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);

    // API 回读
    const docs = (await call('/api/erp/docs?type=stock_check&limit=200')).rows || [];
    const newDoc = docs.find(r => r.product_hint.includes(SKU_A) && r.status === 'confirmed');
    const newLine = newDoc ? ((await call(`/api/erp/docs/${newDoc.id}`)).doc.lines || [])[0] : null;
    check(!!newLine && Number(newLine.book_qty) === 10 && Number(newLine.qty) === 12, '盘点单1保存并审核成功，过账时锁定 book_qty=10，实盘 qty=12');
    check(await stockOf(SKU_A) === 12, `库存 A: ${await stockOf(SKU_A)} → 12`);

    // 回列表页，点该行进详情
    await goto(page, '/stock/check');
    const row = () => page.locator('.so-table .el-table__row', { hasText: newDoc.doc_no }).first();
    check((await row().count()) >= 1, '盘点单出现且已过账');
    await row().click();
    await page.waitForTimeout(600);
    check(!!page.url().match(/\/stock\/check\/\d+/), '进入详情页');
    await page.waitForTimeout(600);
    check((await lineRows(page).nth(0).locator('.book').first().innerText()) === '10', '已过账详情：账面数仍是过账时锁定的 10（现库存已是 12）');
    check((await lineRows(page).nth(0).locator('.diff').first().innerText()) === '+2', '已过账详情：差异 +2');
    const footBtns = await page.locator('.soe-foot .el-button').allTextContents();
    check(footBtns.includes('删除'), '盘点单详情页有「删除」按钮');
    check(!footBtns.includes('红冲'), '盘点单详情页无「红冲」按钮');
    check(!footBtns.includes('弃审'), '盘点单详情页无「弃审」');
    await page.locator('.soe-foot .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await stockOf(SKU_A) === 10, '删除后库存 A 恢复 10');
    const docsAfterDel = (await call('/api/erp/docs?type=stock_check&limit=200')).rows || [];
    check(!docsAfterDel.some(r => r.id === newDoc.id), '删除后 API 中该单消失');

    // 盘亏：PB 数量 15 → 账面 20，差异 -5
    await goto(page, '/stock/check');
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_B);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_B }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('15');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await stockOf(SKU_B) === 15, `库存 B: ${await stockOf(SKU_B)} → 15`);

    // 数量为空：PC
    await goto(page, '/stock/check');
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_C);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
    await page.waitForTimeout(600);
    const docsBefore = (await call('/api/erp/docs?type=stock_check&limit=2000')).rows.length;
    await page.locator('[data-cell="0|qty"] input').fill('');
    await clickButton(page, '保存');
    await page.waitForTimeout(400);
    check(await page.locator('.el-message--error').isVisible() || await page.locator('.el-form-item__error').first().isVisible(), '数量为空保存报错');
    check((await call('/api/erp/docs?type=stock_check&limit=2000')).rows.length === docsBefore, '盘点单总数不变');

    // 导入全仓商品
    await goto(page, '/stock/check');
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    await page.locator('.soe-linebar .el-button', { hasText: '导入全仓商品' }).click();
    await page.waitForTimeout(800);
    await confirmBox(page);
    await page.waitForTimeout(1500);
    const rows = lineRows(page);
    const invRows = (await call('/api/erp/inventory')).rows || [];
    const expectedRows = invRows.filter(r => r.warehouse === '默认仓' && Number(r.stock_qty) > 0).length;
    check(await rows.count() === expectedRows, `导入全仓商品行数正确：${await rows.count()} === ${expectedRows}`);
    const text = await page.locator('.soe').innerText();
    check(text.includes(SKU_A) && text.includes(SKU_B) && text.includes(SKU_C), '表格含 PA、PB、PC');
    const pcRow = rows.filter({ hasText: SKU_C }).first();
    const pcQtyInput = pcRow.locator('[data-cell$="|qty"] input').first();
    await pcQtyInput.waitFor({ timeout: 2000 });
    check(await pcQtyInput.inputValue() === '8', 'PC 数量输入框值为 8');
    await pcQtyInput.fill('6');
    await page.waitForTimeout(600);
    const pcDiff = pcRow.locator('.diff').first();
    await pcDiff.waitFor({ timeout: 2000 });
    check((await pcDiff.innerText()) === '-2', 'PC 差异为 -2');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await stockOf(SKU_C) === 6, `库存 C: ${await stockOf(SKU_C)} → 6`);
    check(await stockOf(SKU_A) === 10, '库存 A 仍为 10');
    check(await stockOf(SKU_B) === 15, '库存 B 仍为 15');

    // 换仓库导入
    await goto(page, '/stock/check');
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    await page.locator('.el-form-item', { hasText: '仓库' }).first().locator('.el-select__wrapper').click();
    await page.waitForTimeout(600);
    await page.locator('.el-select-dropdown__item:visible', { hasText: '二仓' }).first().click();
    await page.waitForTimeout(600);
    await page.locator('.soe-linebar .el-button', { hasText: '导入全仓商品' }).click();
    await page.waitForTimeout(800);
    await confirmBox(page);
    await page.waitForTimeout(1500);
    const rows2 = lineRows(page);
    const invRows2 = (await call('/api/erp/inventory')).rows || [];
    const expectedRows2 = invRows2.filter(r => r.warehouse === '二仓' && Number(r.stock_qty) > 0).length;
    check(await rows2.count() === expectedRows2, `二仓导入行数正确：${await rows2.count()} === ${expectedRows2}`);
    const paRow2 = rows2.filter({ hasText: SKU_A }).first();
    const paQtyInput2 = paRow2.locator('[data-cell$="|qty"] input').first();
    await paQtyInput2.waitFor({ timeout: 2000 });
    check(await paQtyInput2.inputValue() === '4', 'PA 数量输入框值为 4');
    await page.locator('.soe-foot .el-button', { hasText: '取消' }).click();
    await confirmBox(page);
    await page.waitForTimeout(600);
  }

  // 2. 账户调整单 / 会计凭证
  {
    // 账户调整单
    await goto(page, '/finance/acct-adjust');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '账户调整单列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增账户调整单' }).click();
    await page.waitForTimeout(600);
    const adjustDlg = dlg(page);
    await adjustDlg.waitFor();

    // 金额 0 报错
    await adjustDlg.locator('.el-form-item', { hasText: '调整金额' }).first().locator('input').fill('0');
    await adjustDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(400);
    check(await adjustDlg.locator('.el-form-item__error').isVisible() || await page.locator('.el-message--error').isVisible(), '调整金额为 0 报错');
    await adjustDlg.locator('.el-form-item', { hasText: '调整金额' }).first().locator('input').fill('-12.5');
    await pickAccount(page, '调整账户', '现金');
    await fillByLabel(page, '备注', `P10调整${stamp}`);
    await adjustDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P10调整${stamp}`);
    await page.waitForTimeout(800);
    const adjustRows = page.locator('.so-table .el-table__row');
    check(await adjustRows.count() === 1, '账户调整单列表出现该备注行');
    const adjDocs = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const adjDoc = adjDocs.find(r => r.remark && r.remark.includes(`P10调整${stamp}`));
    check(!!adjDoc && adjDoc.status === 'draft' && Number(adjDoc.total_amt) === -12.5 && adjDoc.settle_account === '现金', '账户调整单1 API 状态正确');

    // 审核
    await adjustRows.first().locator('.el-button', { hasText: '审核' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs2 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const adjDoc2 = adjDocs2.find(r => r.id === adjDoc.id);
    check(!!adjDoc2 && adjDoc2.status === 'confirmed', '账户调整单1审核成功');
    const adjRows2 = page.locator('.so-table .el-table__row', { hasText: `P10调整${stamp}` });
    check(await adjRows2.count() === 1, '审核后列表仍存在该行');

    // 负数调整单现在可以红冲（后端第十一批已修：符号取反；详见 e2e-batch11）
    check((await adjRows2.first().locator('.el-button', { hasText: '红冲' }).count()) === 1, '负数调整单行有「红冲」按钮');

    // 新增一张正数调整单
    await page.locator('.lfb-add', { hasText: '新增账户调整单' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '调整金额' }).first().locator('input').fill('30');
    await pickAccount(page, '调整账户', '现金');
    await fillByLabel(page, '备注', `P10调整2${stamp}`);
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs4 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const adjDoc4 = adjDocs4.find(r => r.remark && r.remark.includes(`P10调整2${stamp}`));
    check(!!adjDoc4 && Number(adjDoc4.total_amt) === 30 && adjDoc4.status === 'confirmed', '账户调整单2 API 正确');

    // 正数调整单可红冲：生成 -30 的对冲单，原单标「已红冲」，原单行不再有「红冲」按钮
    await page.locator('.lfb-search input').fill(`P10调整2${stamp}`);
    await page.waitForTimeout(800);
    const adj2Row = () => page.locator('.so-table .el-table__row', { hasText: `P10调整2${stamp}` }).first();
    await adj2Row().locator('.el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs5 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const redDoc = adjDocs5.find((r) => r.remark && r.remark.includes(`红冲原单：${adjDoc4.doc_no}`));
    check(!!redDoc && Number(redDoc.total_amt) === -30 && redDoc.status === 'confirmed', '正数调整单红冲：生成 -30 的对冲单');
    check((adjDocs5.find((r) => r.id === adjDoc4.id).remark || '').includes('已红冲'), '原单备注含「已红冲」');
    check((await adj2Row().locator('.el-button', { hasText: '红冲' }).count()) === 0, '已红冲的原单行没有「红冲」按钮');

    // 会计凭证
    await goto(page, '/finance/voucher');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '会计凭证列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增会计凭证' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '金额' }).first().locator('input').fill('100');
    await pickAccount(page, '关联账户', '现金');
    await fillByLabel(page, '备注', `P10凭证${stamp}`);
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const voucherDocs = (await call('/api/erp/docs?type=voucher&limit=200')).rows || [];
    const voucherDoc = voucherDocs.find(r => r.remark && r.remark.includes(`P10凭证${stamp}`));
    check(!!voucherDoc && Number(voucherDoc.total_amt) === 100 && voucherDoc.status === 'confirmed', '会计凭证1 API 正确');
    const voucherRows = page.locator('.so-table .el-table__row', { hasText: `P10凭证${stamp}` });
    check(await voucherRows.count() === 1, '凭证1列表出现');
    const redBtns2 = await voucherRows.first().locator('.el-button', { hasText: '红冲' }).count();
    check(redBtns2 === 0, '凭证行无「红冲」按钮');
    const cancelBtns = await voucherRows.first().locator('.el-button', { hasText: '作废' }).count();
    check(cancelBtns === 1, '凭证行有「作废」按钮');

    // 作废
    await voucherRows.first().locator('.el-button', { hasText: '作废' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const voucherDocs2 = (await call('/api/erp/docs?type=voucher&limit=200')).rows || [];
    const voucherDoc2 = voucherDocs2.find(r => r.id === voucherDoc.id);
    check(voucherDoc2 && voucherDoc2.status === 'void', '凭证1作废成功');
    const voucherRows2 = page.locator('.so-table .el-table__row', { hasText: `P10凭证${stamp}` });
    const cancelBtns2 = await voucherRows2.first().locator('.el-button', { hasText: '作废' }).count();
    check(cancelBtns2 === 0, '作废后无「作废」按钮');

    // 新建草稿凭证并删除
    await page.locator('.lfb-add', { hasText: '新增会计凭证' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '金额' }).first().locator('input').fill('5');
    await pickAccount(page, '关联账户', '现金');
    await fillByLabel(page, '备注', `P10凭证草稿${stamp}`);
    await clickButton(page, '保存');
    await page.waitForTimeout(1000);
    const draftVoucherRows = page.locator('.so-table .el-table__row', { hasText: `P10凭证草稿${stamp}` });
    check(await draftVoucherRows.count() === 1, '凭证草稿出现');
    await draftVoucherRows.first().locator('.el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const draftVoucherRows2 = page.locator('.so-table .el-table__row', { hasText: `P10凭证草稿${stamp}` });
    check(await draftVoucherRows2.count() === 0, '凭证草稿删除后消失');
  }

  // 3. 通用扩展档案 17 页
  const archives = [
    { path: '/ws/list', key: 'ws_list', addText: '新增网店', fields: [['店铺名', 'MARK'], ['平台', '淘宝']], pick: (r, m) => r.name === m && r.platform === '淘宝', dup: true },
    { path: '/ws/map', key: 'ws_map', addText: '新增对应', fields: [['网店货号', 'MARK'], ['本机货号', SKU_A], ['品名', `对应品${stamp}`]], pick: (r, m) => r.remote_sku === m && r.local_sku === SKU_A },
    { path: '/ws/orders', key: 'ws_order', addText: '登记网店订单', fields: [['网店单号', 'MARK'], ['买家', `买家${stamp}`], ['金额', '88.8']], pick: (r, m) => r.order_no === m && Number(r.amt) === 88.8 },
    { path: '/ws/after', key: 'ws_after', addText: '登记售后单', fields: [['售后单号', 'MARK'], ['原因', '质量']], pick: (r, m) => r.after_no === m && r.reason === '质量' },
    { path: '/ws/out', key: 'ws_out', addText: '登记出库单', fields: [['出库单号', 'MARK'], ['货号', SKU_A], ['数量', '3']], pick: (r, m) => r.out_no === m && r.sku === SKU_A && String(r.qty) === '3' },
    { path: '/ws/in', key: 'ws_in', addText: '登记入库单', fields: [['入库单号', 'MARK'], ['货号', SKU_A], ['数量', '4']], pick: (r, m) => r.in_no === m && String(r.qty) === '4' },
    { path: '/sms/packages', key: 'sms_pkg', addText: '新增套餐', fields: [['套餐', 'MARK'], ['总量', '500']], pick: (r, m) => r.name === m && String(r.quota) === '500', dup: true },
    { path: '/sms/push', key: 'sms_push', addText: '新增推送规则', fields: [['事件', 'MARK'], ['模板', '发货通知']], pick: (r, m) => r.event === m && r.tpl === '发货通知' },
    { path: '/settings/migrate', key: 's_migrate', addText: '新增模板', fields: [['模板名', 'MARK'], ['单据类型', 'outbound'], ['模板内容', `{{doc_no}} ${stamp}`]], pick: (r, m) => r.name === m && r.doc_type === 'outbound', dup: true },
    { path: '/reports/paytong', key: 'r_paytong', addText: '登记流水', fields: [['流水号', 'MARK'], ['渠道', '微信'], ['金额', '66']], pick: (r, m) => r.trade_no === m && Number(r.amt) === 66 }
  ];

  for (const { path, key, addText, fields, pick, dup } of archives) {
    const mark = `P10${key}${stamp}`;
    await goto(page, path);
    check((await page.locator('.so-table .el-alert--error').count()) === 0, `${path} 列表无错误`);

    // 新增
    await page.locator('.lfb-add', { hasText: addText }).click();
    await dlg(page).waitFor();
    for (const [label, val] of fields) {
      await dlg(page).locator('.el-form-item', { hasText: label }).first().locator('input, textarea').first().fill(val === 'MARK' ? mark : val);
    }
    await dlg(page).locator('.el-button--primary').click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(mark);
    await page.waitForTimeout(800);
    check((await page.locator('.so-table').innerText()).includes(mark), `${path} 新增后列表出现 ${mark}`);
    const row = (await addonRows(key)).find((r) => pick(r, mark));
    check(!!row, `${path} 新增已落库（字段值与填的一致）`);

    // 同名拦截（只对 dup=true 的页）
    if (dup) {
      await page.locator('.lfb-add', { hasText: addText }).click();
      await dlg(page).waitFor();
      for (const [label, val] of fields) {
        await dlg(page).locator('.el-form-item', { hasText: label }).first().locator('input, textarea').first().fill(val === 'MARK' ? mark : val);
      }
      await dlg(page).locator('.el-button--primary').click();
      await page.waitForTimeout(400);
      check(await dlg(page).locator('.el-form-item__error').first().isVisible(), `${path} 同名被拦`);
      await page.keyboard.press('Escape');
      await page.waitForTimeout(500);
    }

    // 编辑备注
    await page.locator('.so-table .el-table__row', { hasText: mark }).first().click();
    await dlg(page).waitFor();
    await dlg(page).locator('.el-form-item', { hasText: '备注' }).first().locator('input, textarea').first().fill(`edited-${stamp}`);
    await dlg(page).locator('.el-button--primary').click();
    await page.waitForTimeout(1000);
    const edited = (await addonRows(key)).find((r) => pick(r, mark));
    check(edited && edited.note === `edited-${stamp}` && (!row || edited.id === row.id), `${path} 编辑备注已落库（同一行 id 不变）`);

    // 删除
    await page.locator('.so-table .el-table__row', { hasText: mark }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(!(await addonRows(key)).some((r) => pick(r, mark)), `${path} 删除已落库`);
  }

  // 短信设置（单例）：没有新增 / 删除，只能编辑那一条
  {
    await goto(page, '/sms/settings');
    check((await page.locator('.lfb-add').count()) === 0, '短信设置无新增按钮');
    check((await rowsOf(page).count()) === 1, '短信设置只有 1 行');
    check((await rowsOf(page).first().locator('.col-ops .el-button', { hasText: '删除' }).count()) === 0, '短信设置行没有「删除」按钮');
    const before = (await addonRows('sms_set'))[0];
    await rowsOf(page).first().click();
    await dlg(page).waitFor();
    const signInput = dlg(page).locator('.el-form-item', { hasText: '默认签名' }).first().locator('input').first();
    await signInput.fill(`P10签${stamp}`);
    await dlg(page).locator('.el-button--primary').click();
    await page.waitForTimeout(1000);
    const smsSetRows = await addonRows('sms_set');
    check(smsSetRows.length === 1 && smsSetRows[0].id === before.id && smsSetRows[0].sign_default === `P10签${stamp}`, '短信设置已更新（仍是同一条）');
    check(smsSetRows[0].provider === before.provider && smsSetRows[0].enabled === before.enabled, '其它字段没被冲掉');
    // 恢复原值
    await call('/api/erp/addon', { kind: 'sms_set', ...before });
    check((await addonRows('sms_set'))[0].sign_default === before.sign_default, '短信设置已恢复原值');
  }

  // 群发短信
  {
    const pkgUsedBefore = Number((await addonRows('sms_pkg'))[0]?.used || 0);
    await goto(page, '/sms/mass');
    await page.locator('.lfb-add', { hasText: '新增群发' }).click();
    await page.waitForTimeout(600);
    const massDlg = dlg(page);
    const phoneInput = massDlg.locator('.el-form-item', { hasText: '手机号' }).first().locator('textarea').first();
    await phoneInput.fill(`1380000${stamp.slice(-4)}1,1380000${stamp.slice(-4)}2`);
    await fillByLabel(page, '签名', '润邦电子');
    await fillByLabel(page, '正文', `P10群发${stamp}`);
    await massDlg.locator('.el-button--primary').click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P10群发${stamp}`);
    await page.waitForTimeout(800);
    const massRows = page.locator('.so-table .el-table__row');
    check(await massRows.count() === 1, '群发列表出现该正文行');
    const massRowsAPI = await addonRows('sms_mass');
    check(massRowsAPI.some(r => r.content && r.content.includes(`P10群发${stamp}`)), '群发 API 有该行');
    const detailRowsAPI = await addonRows('sms_detail');
    const detailRows = detailRowsAPI.filter(r => r.content && r.content.includes(`P10群发${stamp}`));
    check(detailRows.length === 2 && detailRows.every(r => ['1380000' + stamp.slice(-4) + '1', '1380000' + stamp.slice(-4) + '2'].includes(r.phone)), '明细 API 有 2 行且手机号正确');
    const pkgUsedAfter = Number((await addonRows('sms_pkg'))[0]?.used || 0);
    if ((await addonRows('sms_pkg')).length > 0) {
      check(pkgUsedAfter === pkgUsedBefore + 2, `套餐使用量增加 2：${pkgUsedBefore} → ${pkgUsedAfter}`);
    }
    const volRowsAPI = await addonRows('sms_vol');
    const now = new Date();
    const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`; // 后端按本机本地日期记「今日」，不能用 UTC 日期（本机时区在 UTC 零点前后会差一天）
    const todayVol = volRowsAPI.find(r => r.day === today);
    check(todayVol && todayVol.cnt >= 2, `今日发送量至少 2：${todayVol?.cnt || 0}`);
    // 点开群发行
    await massRows.first().click();
    await page.waitForTimeout(600);
    const dialog = page.locator('.el-dialog:visible').first();
    const primaryBtns = dialog.locator('.el-dialog:visible .el-button--primary');
    check(await primaryBtns.count() === 0, '群发详情弹窗无主按钮');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(600);

    // /sms/detail
    await goto(page, '/sms/detail');
    check((await page.locator('.lfb-add').count()) === 0, '短信明细无新增按钮');
    await page.locator('.lfb-search input').fill(`1380000${stamp.slice(-4)}1`);
    await page.waitForTimeout(800);
    const detailRows2 = page.locator('.so-table .el-table__row');
    check(await detailRows2.count() === 1, '短信明细搜索手机号出现 1 行');

    // /sms/volume
    await goto(page, '/sms/volume');
    check((await page.locator('.lfb-add').count()) === 0, '发送量无新增按钮');
    const volRows2 = page.locator('.so-table .el-table__row');
    check(await volRows2.count() >= 1, '发送量至少 1 行');
    const volHeaders = await page.locator('.el-table__header-wrapper .el-table__header .cell').allTextContents();
    check(volHeaders.includes('条数') && volHeaders.includes('成功') && volHeaders.includes('失败'), '发送量表头含「条数」「成功」「失败」');
  }

  // 只读展示页
  {
    const readOnlyPaths = ['/services/buy', '/services/mall', '/stock/rfid'];
    for (const path of readOnlyPaths) {
      await goto(page, path);
      check((await page.locator('.lfb-add').count()) === 0, `${path} 无新增按钮`);
      check((await page.locator('.so-table .el-alert--error').count()) === 0, `${path} 列表无错误`);
      const rows = page.locator('.so-table .el-table__row');
      check(await rows.count() >= 1, `${path} 至少 1 行`);
    }
  }

  // 地址管理
  {
    await goto(page, '/archives/address');
    check((await page.locator('.lfb-add').count()) === 0, '地址管理无新增按钮');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '地址管理列表无错误');
    await page.locator('.lfb-search input').fill(CUSTOMER);
    await page.waitForTimeout(800);
    const addrRows = page.locator('.so-table .el-table__row');
    check(await addrRows.count() === 1, '搜索客户出现 1 行');
    const addrText = await addrRows.first().innerText();
    check(addrText.includes(`联系人${stamp}`) && addrText.includes(`13800${stamp}`), '地址行含联系人和电话');
    await page.locator('.lfb-chip', { hasText: '供应商' }).click();
    await page.waitForTimeout(400);
    await page.locator('.lfb-search input').fill(CUSTOMER);
    await page.waitForTimeout(800);
    check(await addrRows.count() === 0, '筛选供应商后搜索客户出现 0 行');
    await page.locator('.lfb-search input').fill(SUPPLIER);
    await page.waitForTimeout(800);
    check(await addrRows.count() === 1, '搜索供应商出现 1 行');
    const headers = await page.locator('.el-table__header-wrapper .el-table__header .cell').allTextContents();
    check(headers.includes('往来单位') && headers.includes('联系人') && headers.includes('电话'), '表头含「往来单位」「联系人」「电话」');
  }

  // 侧栏「+」与入口
  {
    await goto(page, '/stock/check');
    const checkPlus = page.locator('.zz-menu-plus[aria-label="新增盘点单"]').first();
    await checkPlus.scrollIntoViewIfNeeded();
    check(await checkPlus.isVisible(), '盘点单侧栏有「+」');
    await checkPlus.click();
    await page.waitForTimeout(900);
    check(page.url().includes('/stock/check/new'), '点「+」进入 /stock/check/new');
    check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '点「+」后无旧版 iframe');

    await goto(page, '/finance/acct-adjust');
    const adjustPlus = page.locator('.zz-menu-plus[aria-label="新增账户调整单"]').first();
    await adjustPlus.scrollIntoViewIfNeeded();
    check(await adjustPlus.isVisible(), '账户调整单侧栏有「+」');
    await adjustPlus.click();
    await page.waitForTimeout(900);
    check(page.url().includes('/finance/acct-adjust'), '点「+」后仍在列表页');
    check(await page.locator('.el-dialog:visible').isVisible(), '点「+」弹出新增弹窗');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(600);
    check(await page.locator('.el-dialog:visible').count() === 0, 'Esc 关闭弹窗');
  }

  // 检查 logs
  check(logs.length === 0, '桌面端无 console error');
  ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844, touch: true });

  // 盘点单新建窄屏：能打开、有「导入全仓商品」、选了商品后卡片摘要带「账面」
  await goto(page, '/stock/check/new');
  check(await page.locator('.soe').isVisible(), '/stock/check/new 窄屏可打开');
  check(await page.locator('.soe-linebar .el-button', { hasText: '导入全仓商品' }).isVisible(), '窄屏有「导入全仓商品」按钮');
  await page.locator('[data-cell="0|product"] input').click();
  await page.waitForTimeout(400);
  await page.locator('[data-cell="0|product"] input').fill(SKU_C);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
  await page.waitForTimeout(600);
  check((await page.locator('.lc-sub').first().innerText()).includes('账面'), '窄屏卡片摘要含「账面」');

  // 高级查询抽屉测试
  for (const path of ['/finance/acct-adjust', '/finance/voucher', '/ws/list', '/sms/mass', '/sms/volume', '/archives/address']) {
    await goto(page, path);
    check(await page.locator('.zz-applist').getAttribute('data-mode') === 'table', `${path} data-mode=table`);
    const lfbBar = page.locator('.lfb').first();
    const height = await lfbBar.evaluate(el => el.getBoundingClientRect().height);
    check(height < 70, `${path} 筛选条高度 < 70`);
    await page.locator('.lfb-adv').click();
    await page.waitForTimeout(600);
    check(await page.locator('.lfb-adv-drawer .lfb-adv-body').isVisible(), `${path} 高级查询抽屉打开`);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    check(true, `${path} 按 Esc 关闭抽屉`);
  }

  // 截图
  const narrowPaths = ['/stock/check/new', '/finance/acct-adjust', '/finance/voucher', '/ws/list', '/sms/mass', '/sms/volume', '/archives/address'];
  for (const path of narrowPaths) {
    await goto(page, path);
    const name = path.split('/').pop();
    await page.screenshot({ path: `${out}/b10-${name}-narrow.png` });
  }

  // 检查 logs
  check(logs.length === 0, '窄屏无 console error');
  ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed} tests`);
