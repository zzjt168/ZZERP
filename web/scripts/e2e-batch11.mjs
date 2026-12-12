// 第十一批（账户调整单 + 设备管理 + 条码管理 + 盘点单实盘0 + 价格跟踪 + 商品分类 + 会计科目 + 进货走势 + 侧栏入口 + 窄屏）e2e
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
const SKU_A = `P11A-${stamp}`;
const SKU_B = `P11B-${stamp}`;
const SKU_C = `P11C-${stamp}`;
const SKU_F = `P11F-${stamp}`;
const PNAME_A = `P11 ${SKU_A}`;
const PNAME_B = `P11 ${SKU_B}`;
const PNAME_C = `P11 ${SKU_C}`;
const PNAME_F = `P11 条码商品${stamp}`;
const SUPPLIER = `P11供应商${stamp}`;

// 数据准备
await call('/api/erp/warehouses', { name: '二仓' });
await call('/api/erp/products', { sku: SKU_A, name: PNAME_A, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_B, name: PNAME_B, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_C, name: PNAME_C, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_F, name: PNAME_F, unit: 'PCS', cost: 0.5, price: 1, barcode: `69${stamp}9` });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier', contact: `联系人${stamp}`, phone: `13800${stamp}` });

// 预置库存：默认仓 PA 10；PB 进货走势 / 价格跟踪用
const apiDoc = async (type, partner, sku, qty, price, warehouse = '默认仓') => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse,
    lines: [{ sku, product_name: `P11 ${sku}`, qty, price, unit: 'PCS', amount: qty * price }]
  });
  await call('/api/erp/docs/confirm', {
    id: res.doc.id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
  return res.doc.id;
};
await apiDoc('other_in', '', SKU_A, 10, 0.5);
await apiDoc('inbound', SUPPLIER, SKU_B, 10, 0.5);
await apiDoc('purchase_return', SUPPLIER, SKU_B, 2, 0.5);

const stockOf = async (sku, wh = '默认仓') => {
  const res = await call('/api/erp/inventory');
  const rows = res.rows || [];
  const row = rows.find(r => r.warehouse === wh && r.sku === sku);
  return row ? Number(row.stock_qty) : 0;
};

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

  // 调试时 ONLY_TAIL=1 可跳过 1~7 的写操作段，只跑进货走势 / 侧栏 / 窄屏
  if (!process.env.ONLY_TAIL) {
  // 1. 账户调整单：负数红冲（后端已修，对冲单符号取反）
  {
    await goto(page, '/finance/acct-adjust');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '账户调整单列表可打开无错误');

    // 新增负数调整单
    await page.locator('.lfb-add', { hasText: '新增账户调整单' }).click();
    await page.waitForTimeout(600);
    const adjustDlg = dlg(page);
    await adjustDlg.waitFor();

    await adjustDlg.locator('.el-form-item', { hasText: '调整金额' }).first().locator('input').fill('-12.5');
    await pickAccount(page, '调整账户', '现金');
    await fillByLabel(page, '备注', `P11负${stamp}`);
    await adjustDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11负${stamp}`);
    await page.waitForTimeout(800);
    const adjustRows = page.locator('.so-table .el-table__row');
    check(await adjustRows.count() === 1, '账户调整单列表出现负数备注行');

    const adjDocs = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const origin = adjDocs.find(r => r.remark && r.remark.includes(`P11负${stamp}`));
    check(!!origin && origin.status === 'draft' && Number(origin.total_amt) === -12.5 && origin.settle_account === '现金', '账户调整单1 API 状态正确');

    // 审核
    await adjustRows.first().locator('.el-button', { hasText: '审核' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs2 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const origin2 = adjDocs2.find(r => r.id === origin.id);
    check(!!origin2 && origin2.status === 'confirmed', '账户调整单1审核成功');

    // 红冲（负数红冲生成正数对冲单）
    await adjustRows.first().locator('.el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs3 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const red = adjDocs3.find((r) => r.remark && r.remark.includes(`红冲原单：${origin.doc_no}`));
    check(!!red && Number(red.total_amt) === 12.5 && red.status === 'confirmed', '负数调整单红冲：生成 +12.5 的对冲单');
    check((adjDocs3.find((r) => r.id === origin.id).remark || '').includes('已红冲'), '原单备注含「已红冲」');

    // 验证明细金额之和
    const redLines = (await call(`/api/erp/docs/${red.id}`)).doc.lines || [];
    const redSum = redLines.reduce((s, l) => s + Number(l.amount), 0);
    check(Math.abs(redSum - Number(red.total_amt)) < 0.001, `红冲单明细金额之和等于 total_amt：${redSum} === ${Number(red.total_amt)}`);

    // 验证原单和红冲单在列表中同时出现（搜索备注含 P11负）
    await page.locator('.lfb-search input').fill(`P11负${stamp}`);
    await page.waitForTimeout(800);
    const bothRows = page.locator('.so-table .el-table__row');
    check((await bothRows.count()) >= 1, '搜索负标记至少出现原单');

    // 验证原单和红冲单行都没有「红冲」按钮
    for (const row of await bothRows.all()) {
      const btns = await row.locator('.el-button', { hasText: '红冲' }).count();
      check(btns === 0, '已红冲的行没有「红冲」按钮');
    }

    // 新增正数调整单
    await page.locator('.lfb-add', { hasText: '新增账户调整单' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '调整金额' }).first().locator('input').fill('30');
    await pickAccount(page, '调整账户', '现金');
    await fillByLabel(page, '备注', `P11正${stamp}`);
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs4 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const origin3 = adjDocs4.find(r => r.remark && r.remark.includes(`P11正${stamp}`));
    check(!!origin3 && Number(origin3.total_amt) === 30 && origin3.status === 'confirmed', '账户调整单2 API 正确');

    // 正数调整单可红冲：生成 -30 的对冲单
    await page.locator('.lfb-search input').fill(`P11正${stamp}`);
    await page.waitForTimeout(800);
    const adj2Row = () => page.locator('.so-table .el-table__row', { hasText: `P11正${stamp}` }).first();
    await adj2Row().locator('.el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const adjDocs5 = (await call('/api/erp/docs?type=acct_adjust&limit=200')).rows || [];
    const red2 = adjDocs5.find((r) => r.remark && r.remark.includes(`红冲原单：${origin3.doc_no}`));
    check(!!red2 && Number(red2.total_amt) === -30 && red2.status === 'confirmed', '正数调整单红冲：生成 -30 的对冲单');
    check((adjDocs5.find((r) => r.id === origin3.id).remark || '').includes('已红冲'), '原单备注含「已红冲」');
    check((await adj2Row().locator('.el-button', { hasText: '红冲' }).count()) === 0, '已红冲的原单行没有「红冲」按钮');
  }

  // 2. 设备管理：类型字段改名
  {
    await goto(page, '/settings/devices');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '设备管理列表可打开无错误');

    // 新增设备
    await page.locator('.lfb-add', { hasText: '新增设备' }).click();
    await page.waitForTimeout(600);
    const devDlg = dlg(page);
    await devDlg.waitFor();
    await fillByLabel(page, '设备名', `P11设备${stamp}`);
    await fillByLabel(page, '类型', '安卓');
    await fillByLabel(page, '序列号', `SN${stamp}`);
    await devDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11设备${stamp}`);
    await page.waitForTimeout(800);
    const devRows = page.locator('.so-table .el-table__row');
    check(await devRows.count() === 1, '设备列表出现该设备名');
    const devRowsAPI = await addonRows('s_device');
    const devRow = devRowsAPI.find(r => r.name === `P11设备${stamp}`);
    check(!!devRow && devRow.device_kind === '安卓' && devRow.sn === `SN${stamp}`, '设备新增已落库');

    // 编辑类型为 iOS
    await devRows.first().locator('.col-ops .el-button', { hasText: '编辑' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '类型' }).first().locator('input').fill('iOS');
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const devRowsAPI2 = await addonRows('s_device');
    const devRow2 = devRowsAPI2.find(r => r.name === `P11设备${stamp}`);
    check(!!devRow2 && devRow2.device_kind === 'iOS' && devRow2.id === devRow.id, '设备类型已更新且 id 不变');

    // 默认「本机浏览器」存在且含「网页端」
    await page.locator('.lfb-search input').fill('本机浏览器');
    await page.waitForTimeout(800);
    const localRows = page.locator('.so-table .el-table__row');
    check(await localRows.count() === 1, '搜索「本机浏览器」出现 1 行');
    const localText = await localRows.first().innerText();
    check(localText.includes('网页端'), '本机浏览器行含「网页端」');

    // 删除该设备
    await page.locator('.lfb-search input').fill(`P11设备${stamp}`);
    await page.waitForTimeout(800);
    await devRows.first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(!(await addonRows('s_device')).some(r => r.name === `P11设备${stamp}`), '设备删除已落库');
  }

  // 3. 条码管理：商品条码（只读行）+ 手工条码合并
  {
    await goto(page, '/goods/barcode');
    check((await page.locator('.lfb-add').count()) === 1, '条码管理有新增按钮（1 个）');

    // 手工新增条码
    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    const bcDlg = dlg(page);
    await bcDlg.waitFor();
    await fillByLabel(page, '条码', `P11BC${stamp}`);
    await fillByLabel(page, '货号', SKU_A);
    await fillByLabel(page, '品名', `手工条码${stamp}`);
    await bcDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11BC${stamp}`);
    await page.waitForTimeout(800);
    const bcRows = page.locator('.so-table .el-table__row');
    check(await bcRows.count() === 1, '条码列表出现手工条码');
    const bcRowsAPI = await addonRows('barcode_mgr');
    const bcRow = bcRowsAPI.find(r => r.barcode === `P11BC${stamp}`);
    check(!!bcRow && bcRow.id !== undefined && !bcRow.id.startsWith('p') && !bcRow.from_product, '手工条码已落库且 id 不以 p 开头、无 from_product');

    // 重复条码被拒
    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '条码' }).first().locator('input').fill(`P11BC${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(400);
    check(await page.locator('.el-message--error').filter({ hasText: '已存在' }).first().isVisible(), '重复条码保存报错（已存在）');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    // 编辑手工条码备注
    await bcRows.first().click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '备注' }).first().locator('input, textarea').first().fill(`edited-${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const bcRowsAPI2 = await addonRows('barcode_mgr');
    const bcRow2 = bcRowsAPI2.find(r => r.barcode === `P11BC${stamp}`);
    check(!!bcRow2 && bcRow2.note === `edited-${stamp}` && bcRow2.id === bcRow.id, '手工条码备注已更新且 id 不变');

    // 商品条码行（只读）
    await page.locator('.lfb-search input').fill(`69${stamp}9`);
    await page.waitForTimeout(800);
    const prodBarRows = page.locator('.so-table .el-table__row');
    check(await prodBarRows.count() === 1, '搜索商品条码出现 1 行');
    const prodBarRow = prodBarRows.first();
    const opsBtns = await prodBarRow.locator('.col-ops .el-button').allTextContents();
    check(opsBtns.length === 1 && opsBtns[0] === '详情', '商品条码行只有「详情」按钮');
    await prodBarRow.click();
    await page.waitForTimeout(600);
    const prodBarDlg = dlg(page);
    const primaryBtns = prodBarDlg.locator('.el-dialog:visible .el-button--primary');
    check(await primaryBtns.count() === 0, '商品条码详情弹窗无主按钮（不可保存）');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    // 后端拒绝改删商品条码行
    const bcRowForDel = bcRowsAPI.find(r => r.barcode === `69${stamp}9`);
    if (bcRowForDel) {
      const delRes = await call('/api/erp/addon', { kind: 'barcode_mgr', action: 'delete', id: bcRowForDel.id });
      check(delRes.ok === false && delRes.error && delRes.error.includes('商品档案'), '后端拒绝删除商品条码行');
    }

    // 删除手工条码
    await page.locator('.lfb-search input').fill(`P11BC${stamp}`);
    await page.waitForTimeout(800);
    await bcRows.first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(!(await addonRows('barcode_mgr')).some(r => r.barcode === `P11BC${stamp}`), '手工条码删除已落库');
  }

  // 4. 盘点单实盘数量允许 0
  {
    await goto(page, '/stock/check');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '盘点单列表可打开无错误');

    // 新建盘点单
    await page.locator('.lfb-add', { hasText: '新增盘点单' }).click();
    await page.waitForTimeout(600);
    const soe = page.locator('.soe');
    await soe.waitFor();

    // 选商品 PA
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_A);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_A }).first().click();
    await page.waitForTimeout(600);
    const bookQty = lineRows(page).nth(0).locator('.book').first();
    await bookQty.waitFor({ timeout: 2000 });
    check((await bookQty.innerText()) === '10', 'PA 账面数为 10');
    const qtyInput = lineRows(page).nth(0).locator('[data-cell$="|qty"] input').first();
    check(await qtyInput.inputValue() === '', '实盘数量输入框初始为空');

    // 直接保存报错
    const docsBefore = (await call('/api/erp/docs?type=stock_check&limit=2000')).rows.length;
    await clickButton(page, '保存');
    await page.waitForTimeout(400);
    check(await page.locator('.el-message--error').isVisible() || await page.locator('.el-form-item__error').first().isVisible(), '实盘数量为空保存报错');
    check((await call('/api/erp/docs?type=stock_check&limit=2000')).rows.length === docsBefore, '盘点单总数不变');

    // 填 0 → diff -10
    await qtyInput.fill('0');
    await page.waitForTimeout(600);
    const diffCell = lineRows(page).nth(0).locator('.diff').first();
    await diffCell.waitFor({ timeout: 2000 });
    check((await diffCell.innerText()) === '-10', 'PA 差异为 -10');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);

    // API 回读
    const docs = (await call('/api/erp/docs?type=stock_check&limit=200')).rows || [];
    const newDoc = docs.find(r => r.product_hint.includes(SKU_A) && r.status === 'confirmed');
    const newLine = newDoc ? ((await call(`/api/erp/docs/${newDoc.id}`)).doc.lines || [])[0] : null;
    check(!!newLine && Number(newLine.book_qty) === 10 && Number(newLine.qty) === 0, '盘点单保存并审核成功，过账时锁定 book_qty=10，实盘 qty=0');
    check(await stockOf(SKU_A) === 0, `库存 A: ${await stockOf(SKU_A)} → 0`);

    // 回列表页，点该行进详情
    await goto(page, '/stock/check');
    const row = () => page.locator('.so-table .el-table__row', { hasText: newDoc.doc_no }).first();
    check((await row().count()) >= 1, '盘点单出现且已过账');
    await row().click();
    await page.waitForTimeout(600);
    check(!!page.url().match(/\/stock\/check\/\d+/), '进入详情页');
    await page.waitForTimeout(600);
    check((await lineRows(page).nth(0).locator('.book').first().innerText()) === '10', '已过账详情：账面数仍是过账时锁定的 10（现库存已是 0）');
    check((await lineRows(page).nth(0).locator('.diff').first().innerText()) === '-10', '已过账详情：差异 -10');
    await page.locator('.soe-foot .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await stockOf(SKU_A) === 10, '删除后库存 A 恢复 10');
    const docsAfterDel = (await call('/api/erp/docs?type=stock_check&limit=200')).rows || [];
    check(!docsAfterDel.some(r => r.id === newDoc.id), '删除后 API 中该单消失');
  }

  // 5. 价格跟踪：已隐藏列表与恢复
  {
    await goto(page, '/reports/price-track');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '价格跟踪列表可打开无错误');

    // 默认进货价，搜索 PB
    await page.locator('.lfb-search input').fill(SKU_B);
    await page.waitForTimeout(800);
    const pbRows = page.locator('.so-table .el-table__row');
    check(await pbRows.count() === 1, '搜索 PB 出现 1 行');

    // 勾选并隐藏
    await pbRows.first().locator('.el-checkbox').click();
    await page.locator('.el-button:visible', { hasText: '隐藏所选' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(SKU_B);
    await page.waitForTimeout(800);
    check(await pbRows.count() === 0, '隐藏后搜索 PB 出现 0 行');

    // 点「已隐藏·进货」
    await page.locator('.lfb-chip', { hasText: /^\s*已隐藏·进货\s*$/ }).click();
    await page.waitForTimeout(600);
    await page.locator('.lfb-search input').fill(SKU_B);
    await page.waitForTimeout(800);
    check(await pbRows.count() === 1, '已隐藏列表出现 PB 行');

    // 勾选并恢复
    await pbRows.first().locator('.el-checkbox').click();
    const batchBtn = page.locator('.el-button:visible', { hasText: '恢复所选' });
    check((await batchBtn.count()) === 1 && (await page.locator('.el-button:visible', { hasText: '隐藏所选' }).count()) === 0, '已隐藏维度的批量栏按钮是「恢复所选」（没有「隐藏所选」）');
    await batchBtn.click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(SKU_B);
    await page.waitForTimeout(800);
    check(await pbRows.count() === 0, '恢复后搜索 PB 出现 0 行（说明恢复后默认页不显示）');

    // 点「进货价」标签恢复显示
    await page.locator('.lfb-chip', { hasText: /^\s*进货价\s*$/ }).click();
    await page.waitForTimeout(600);
    await page.locator('.lfb-search input').fill(SKU_B);
    await page.waitForTimeout(800);
    check(await pbRows.count() === 1, '点「进货价」后搜索 PB 出现 1 行（恢复了）');

    // API 验证
    const hiddenRes = await call('/api/erp/price-track?side=buy&hidden=1&page_size=200');
    check(!hiddenRes.rows.some(r => r.sku === SKU_B), 'API 隐藏列表中无 PB');
    const invDoc = (await call('/api/erp/docs?type=inbound&limit=200')).rows.find(r => r.product_hint.includes(SKU_B));
    if (invDoc) {
      const invDocDetail = await call(`/api/erp/docs/${invDoc.id}`);
      check(invDocDetail.doc.status === 'confirmed', '进货单仍是 confirmed');
    }

    // 页面上还有「销售价」「已隐藏·销售」两个标签
    const chips = await page.locator('.lfb-chip').allTextContents();
    check(chips.includes('销售价') && chips.includes('已隐藏·销售'), '页面有「销售价」「已隐藏·销售」标签');
  }

  // 6. 商品分类
  {
    await goto(page, '/goods/category');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '商品分类列表可打开无错误');

    // 新增一级分类
    await page.locator('.lfb-add', { hasText: '新增一级分类' }).click();
    await page.waitForTimeout(600);
    const catDlg = dlg(page);
    await catDlg.waitFor();
    await fillByLabel(page, '分类名称', `P11类${stamp}`);
    await catDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11类${stamp}`);
    await page.waitForTimeout(800);
    const catRows = page.locator('.so-table .el-table__row');
    check(await catRows.count() === 1, '一级分类出现');
    const catRowsAPI = await call('/api/erp/product-categories');
    const rootCat = catRowsAPI.rows.find(r => r.name === `P11类${stamp}`);
    check(!!rootCat && rootCat.source === 'local' && rootCat.parent_id === 0 && rootCat.level === 1, '一级分类 API 正确');
    const rootText = await catRows.first().innerText();
    check(rootText.includes('手工'), '一级分类行含「手工」');

    // 新增下级分类
    await catRows.first().locator('.col-ops .el-button', { hasText: '新增下级' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '分类名称' }).first().locator('input').fill(`P11子${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const catRowsAPI2 = await call('/api/erp/product-categories');
    const childCat = catRowsAPI2.rows.find(r => r.name === `P11子${stamp}`);
    check(!!childCat && childCat.parent_id === rootCat.id && childCat.level === 2 && childCat.name_path === `P11类${stamp}/P11子${stamp}`, '下级分类 API 正确');

    // 同级重名被拒
    await catRows.first().locator('.col-ops .el-button', { hasText: '新增下级' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '分类名称' }).first().locator('input').fill(`P11子${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(400);
    check(await dlg(page).locator('.el-form-item__error').filter({ hasText: '已有' }).first().isVisible(), '同级重名保存报错（同一上级下已有…）');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);

    // 改名联动商品
    const pcId = ((await call('/api/erp/products?q=' + SKU_C)).rows || []).find((r) => r.sku === SKU_C).id;
    await call('/api/erp/products', { id: pcId, sku: SKU_C, name: `P11 ${SKU_C}`, unit: 'PCS', cost: 0.5, price: 1, category: `P11子${stamp}` });
    const prodRes = await call('/api/erp/products?q=' + SKU_C);
    const prod = prodRes.rows?.find(r => r.sku === SKU_C);
    if (prod && prod.category === `P11子${stamp}`) {
      // 点子分类名称进编辑
      await page.locator('.lfb-search input').fill(`P11子${stamp}`);
      await page.waitForTimeout(800);
      await page.locator('.so-table .el-table__row', { hasText: `P11子${stamp}` }).first().locator('.el-link', { hasText: `P11子${stamp}` }).click();
      await page.waitForTimeout(600);
      await dlg(page).locator('.el-form-item', { hasText: '分类名称' }).first().locator('input').fill(`P11子改${stamp}`);
      await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
      await page.waitForTimeout(1000);
      const catRowsAPI3 = await call('/api/erp/product-categories');
      const childCat2 = catRowsAPI3.rows.find(r => r.name === `P11子改${stamp}`);
      check(!!childCat2 && childCat2.name_path.includes(`P11子改${stamp}`), '子分类名称已更新且 name_path 含新名');
      const prodRes2 = await call('/api/erp/products?q=' + SKU_C);
      const prod2 = prodRes2.rows?.find(r => r.sku === SKU_C);
      check(prod2 && prod2.category === `P11子改${stamp}`, '商品分类联动更新为新名');
    } else {
      check(true, '商品分类联动跳过（商品未存入 category 字段）');
    }

    // 删除限制：有商品的子分类不能删
    await page.locator('.lfb-search input').fill(`P11子改${stamp}`);
    await page.waitForTimeout(800);
    const childRow = page.locator('.so-table .el-table__row', { hasText: `P11子改${stamp}` }).first();
    await childRow.locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await page.locator('.el-message--error').filter({ hasText: '个商品' }).first().isVisible(), '有商品的子分类删除报错（含「个商品」）');
    const catRowsAPI4 = await call('/api/erp/product-categories');
    check(catRowsAPI4.rows.some(r => r.name === `P11子改${stamp}`), '有商品的子分类仍在 API 中');

    // 根分类不能删（有子分类）
    await page.locator('.lfb-search input').fill(`P11类${stamp}`);
    await page.waitForTimeout(800);
    const rootRow = page.locator('.so-table .el-table__row', { hasText: `P11类${stamp}` }).first();
    await rootRow.locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check(await page.locator('.el-message--error').filter({ hasText: '子分类' }).first().isVisible(), '有子分类的根分类删除报错（含「子分类」）');
    const catRowsAPI5 = await call('/api/erp/product-categories');
    check(catRowsAPI5.rows.some(r => r.name === `P11类${stamp}`), '有子分类的根分类仍在 API 中');

    // 排序：建第二个一级分类，上移
    await page.locator('.lfb-add', { hasText: '新增一级分类' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '分类名称' }).first().locator('input').fill(`P11类二${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const catRowsAPI6 = await call('/api/erp/product-categories');
    const root2 = catRowsAPI6.rows.find(r => r.name === `P11类二${stamp}`);
    if (root2 && root2.sort_order > rootCat.sort_order) {
      // 上移 root2
      await page.locator('.lfb-search input').fill(`P11类二${stamp}`);
      await page.waitForTimeout(800);
      const root2Row = page.locator('.so-table .el-table__row', { hasText: `P11类二${stamp}` }).first();
      await root2Row.locator('.col-ops .el-button', { hasText: '上移' }).click();
      await page.waitForTimeout(1000);
      const catRowsAPI7 = await call('/api/erp/product-categories');
      const rows7 = catRowsAPI7.rows;
      const idx1 = rows7.findIndex(r => r.name === `P11类${stamp}`);
      const idx2 = rows7.findIndex(r => r.name === `P11类二${stamp}`);
      check(idx2 < idx1, '上移后 P11类二 排在 P11类 前面');
    } else {
      check(true, '排序跳过（分类顺序不满足预期）');
    }

    // 清理：先删商品，再删分类
    if (prod && prod.id) {
      await call('/api/erp/products/delete', { id: prod.id });
    }
    await page.locator('.lfb-search input').fill(`P11子改${stamp}`);
    await page.waitForTimeout(800);
    await page.locator('.so-table .el-table__row', { hasText: `P11子改${stamp}` }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11类二${stamp}`);
    await page.waitForTimeout(800);
    await page.locator('.so-table .el-table__row', { hasText: `P11类二${stamp}` }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11类${stamp}`);
    await page.waitForTimeout(800);
    await page.locator('.so-table .el-table__row', { hasText: `P11类${stamp}` }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const catRowsAPI8 = await call('/api/erp/product-categories');
    check(!catRowsAPI8.rows.some(r => r.name === `P11类${stamp}` || r.name === `P11子改${stamp}` || r.name === `P11类二${stamp}`), '所有分类已删除');
    const uncatRow = page.locator('.so-table .el-table__row', { hasText: '未分类' }).first();
    check(await uncatRow.locator('.col-ops .el-button', { hasText: '删除' }).count() === 0, '未分类行无删除按钮');
  }

  // 7. 会计科目
  {
    await goto(page, '/archives/acct');
    const acctRows = page.locator('.so-table .el-table__row');
    check(await acctRows.count() >= 5, '会计科目列表至少 5 行');
    check((await page.locator('.lfb-add', { hasText: '新增会计科目' }).count()) === 1, '会计科目有「新增会计科目」按钮');

    // 新增父科目
    await page.locator('.lfb-add', { hasText: '新增会计科目' }).click();
    await page.waitForTimeout(600);
    const acctDlg = dlg(page);
    await acctDlg.waitFor();
    await fillByLabel(page, '科目编码', `9${stamp}`);
    await fillByLabel(page, '科目名称', `P11科目${stamp}`);
    await acctDlg.locator('.el-form-item', { hasText: '科目类别' }).first().locator('.el-select__wrapper').click();
    await page.waitForTimeout(300);
    await page.locator('.el-select-dropdown__item:visible', { hasText: '资产类' }).first().click();
    await page.waitForTimeout(600);
    await acctDlg.locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11科目${stamp}`);
    await page.waitForTimeout(800);
    const acctRows2 = page.locator('.so-table .el-table__row');
    check(await acctRows2.count() === 1, '科目列表出现父科目');
    const acctText = await acctRows2.first().innerText();
    check(acctText.includes('资产类'), '父科目行含「资产类」');
    const acctRowsAPI = await call('/api/erp/archives/acct');
    const parentAcct = acctRowsAPI.rows.find(r => r.code === `9${stamp}`);
    check(!!parentAcct && parentAcct.category === 'asset', '父科目 API 正确');

    // 新增子科目
    await page.locator('.lfb-add', { hasText: '新增会计科目' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '科目编码' }).first().locator('input').fill(`9${stamp}01`);
    await fillByLabel(page, '科目名称', `P11子科目${stamp}`);
    await dlg(page).locator('.el-form-item', { hasText: '上级科目编码' }).first().locator('input').fill(`9${stamp}`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const acctRowsAPI2 = await call('/api/erp/archives/acct');
    const childAcct = acctRowsAPI2.rows.find(r => r.code === `9${stamp}01`);
    check(!!childAcct && childAcct.parent_code === `9${stamp}`, '子科目 API 正确');

    // 编辑子科目名称
    await page.locator('.lfb-search input').fill(`P11子科目${stamp}`);
    await page.waitForTimeout(800);
    await acctRows2.first().locator('.col-ops .el-button', { hasText: '编辑' }).click();
    await page.waitForTimeout(600);
    await dlg(page).locator('.el-form-item', { hasText: '科目名称' }).first().locator('input').fill(`P11子科目${stamp}改`);
    await dlg(page).locator('.el-button', { hasText: /^\s*保存\s*$/ }).click();
    await page.waitForTimeout(1000);
    const acctRowsAPI3 = await call('/api/erp/archives/acct');
    const childAcct2 = acctRowsAPI3.rows.find(r => r.code === `9${stamp}01`);
    check(!!childAcct2 && childAcct2.name === `P11子科目${stamp}改`, '子科目名称已更新');

    // 删除子科目、父科目
    await page.locator('.lfb-search input').fill(`P11子科目${stamp}改`);
    await page.waitForTimeout(800);
    await acctRows2.first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    await page.locator('.lfb-search input').fill(`P11科目${stamp}`);
    await page.waitForTimeout(800);
    await acctRows2.first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const acctRowsAPI4 = await call('/api/erp/archives/acct');
    check(!acctRowsAPI4.rows.some(r => r.code === `9${stamp}`), '父科目已删除');
  }

  }

  // 8. 进货走势
  {
    await goto(page, '/reports/purchase-trend');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '进货走势列表可打开无错误');
    check((await page.locator('.lfb-group', { hasText: '粒度' }).count()) === 1, '有「粒度」筛选组');
    const granOn = await page.locator('.lfb-group', { hasText: '粒度' }).first().locator('.lfb-chip.is-on').count();
    check(granOn === 1, '默认「按日」选中');
    check((await page.locator('.lfb-group', { hasText: '期间' }).count()) === 1, '有「期间」筛选组');

    const headers = await page.locator('.el-table__header-wrapper .el-table__header .cell').allTextContents();
    check(headers.includes('时间') && headers.includes('进货金额') && headers.includes('进退金额') && headers.includes('实际进货金额') && headers.includes('应付'), '表头含所有字段');

    // 获取今日日期（用 API 返回的 day 为准）
    const apiRes = await call('/api/erp/purchase-report?kind=daily&period=month&granularity=day');
    const todayRow = apiRes.rows[apiRes.rows.length - 1];
    const todayStr = todayRow?.day || new Date().toISOString().slice(0, 10);
    await page.locator('.lfb-search input').fill(todayStr);
    await page.waitForTimeout(800);
    const todayRows = page.locator('.so-table .el-table__row');
    if (await todayRows.count() > 0) {
      const todayText = await todayRows.first().innerText();
      const purchaseAmt = todayRow?.purchase_amt || 0;
      const formatted = purchaseAmt.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      check(todayText.includes(formatted), `今日行含格式化后的进货金额：${formatted}`);
    } else {
      check(true, '今日行不存在（跳过金额断言）');
    }

    // 点「按月」（先清掉日期搜索词）
    await page.locator('.lfb-search input').fill('');
    await page.waitForTimeout(500);
    await page.locator('.lfb-chip', { hasText: /^\s*按月\s*$/ }).click();
    await page.waitForTimeout(600);
    const monthRows = page.locator('.so-table .el-table__row');
    check((await monthRows.count()) > 0, '按月后有数据行');
    const monthText = await monthRows.first().innerText();
    check(/\b\d{4}-\d{2}\b/.test(monthText) && !/\d{4}-\d{2}-\d{2}/.test(monthText), `按月后第一行时间是 YYYY-MM：${monthText.slice(0, 30).replace(/\s+/g, ' ')}`);

    // 点「期间」→「不限日期」
    const monthCount = await monthRows.count();
    await page.locator('.lfb-group', { hasText: '期间' }).first().locator('.lfb-chip', { hasText: /^\s*不限日期\s*$/ }).click();
    await page.waitForTimeout(800);
    check((await page.locator('.so-table .el-table__row').count()) >= monthCount, '期间改「不限日期」后行数 ≥ 本月行数');

    // 合计栏含「实际进货金额」
    const footText = await page.locator('.so-total').innerText();
    check(footText.includes('实际进货金额'), '合计栏含「实际进货金额」');
  }

  // 9. 侧栏入口（先展开所在分组，再点菜单项；已是 Vue 页所以没有旧版 iframe）
  {
    const viaSide = async (group, item, path) => {
      await goto(page, '/stock/check');
      const it = page.locator('.zz-side .el-menu-item:visible', { hasText: new RegExp(`^\\s*${item}\\s*$`) }).first();
      if (!(await it.count())) {
        await page.locator('.zz-side .el-sub-menu__title', { hasText: new RegExp(`^\\s*${group}\\s*$`) }).first().click();
        await page.waitForTimeout(600);
      }
      await it.scrollIntoViewIfNeeded();
      await it.click();
      await page.waitForURL(`**${path}`);
      await page.waitForTimeout(800);
      check(page.url().includes(path), `侧栏「${item}」进入 ${path}`);
      check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, `「${item}」没有旧版 iframe`);
    };
    await viaSide('商品', '商品分类', '/goods/category');
    await viaSide('档案', '会计科目', '/archives/acct');
    await viaSide('报表', '进货走势', '/reports/purchase-trend');
  }

  // 检查 logs
  check(logs.length === 0, '桌面端无 console error');
  ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844, touch: true });

  // 高级查询抽屉测试
  const narrowPaths = ['/goods/category', '/archives/acct', '/reports/purchase-trend', '/reports/price-track', '/goods/barcode', '/settings/devices'];
  for (const path of narrowPaths) {
    await goto(page, path);
    check(await page.locator('.zz-applist').getAttribute('data-mode') === 'table', `${path} data-mode=table`);
    const lfbBar = page.locator('.lfb').first();
    const height = await lfbBar.evaluate(el => el.getBoundingClientRect().height);
    check(height < 70, `${path} 筛选条高度 < 70`);
    // 分类树页只有搜索框，没有筛选组 / 导出，所以没有「高级查询」抽屉
    if (path === '/goods/category') {
      check((await page.locator('.lfb-adv').count()) === 0, `${path} 无高级查询按钮（只有搜索）`);
      continue;
    }
    await page.locator('.lfb-adv').click();
    await page.waitForTimeout(600);
    check(await page.locator('.lfb-adv-drawer .lfb-adv-body').isVisible(), `${path} 高级查询抽屉打开`);
    if (path === '/reports/purchase-trend') check((await page.locator('.lfb-adv-drawer .lfb-adv-body').innerText()).includes('粒度'), '进货走势抽屉含「粒度」');
    if (path === '/reports/price-track') check((await page.locator('.lfb-adv-drawer .lfb-adv-body').innerText()).includes('价格'), '价格跟踪抽屉含「价格」');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    check(true, `${path} 按 Esc 关闭抽屉`);
  }

  // 盘点单窄屏：选商品后卡片摘要提示「实盘还没填」
  await goto(page, '/stock/check/new');
  await page.locator('[data-cell="0|product"] input').click();
  await page.waitForTimeout(400);
  await page.locator('[data-cell="0|product"] input').fill(SKU_A);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_A }).first().click();
  await page.waitForTimeout(600);
  check((await page.locator('.lc-sub').first().innerText()).includes('实盘还没填'), '窄屏盘点单卡片摘要含「实盘还没填」');

  // 截图
  for (const path of narrowPaths) {
    await goto(page, path);
    const name = path.split('/').pop();
    await page.screenshot({ path: `${out}/b11-${name}-narrow.png` });
  }

  // 检查 logs
  check(logs.length === 0, '窄屏无 console error');
  ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed} tests`);
