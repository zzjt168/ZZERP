// 第四批（财务单据 + 商品侧档案 + 移仓单）主路径 e2e：财务单据增删改审、商品侧档案增删/只读校验、移仓单新建与库存联动；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch4.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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

  // —— 准备账户：现金E4 + 银行E4
  const CASH = `现金E4${stamp}`;
  const BANK = `银行E4${stamp}`;
  await call('/api/erp/archives/settle', { name: CASH });
  await call('/api/erp/archives/settle', { name: BANK });

  // —— 其他费用单
  await goto(page, '/finance/other-expense');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他费用单列表可打开无错误');
  await page.locator('.lfb-add', { hasText: '新增其他费用单' }).click();
  await dlg(page).waitFor();
  await fillByLabel(page, /收款方/, `运输公司${stamp}`);
  await fillNumber(page, /费用金额/, '88');
  await fillByLabel(page, /备注/, 'e2e 运费');
  await selectDropdown(page, /付款账户/, CASH);
  await clickButton(page, '保存并审核');
  await confirmBox(page);
  await page.waitForTimeout(800);
  const otherExp = (await call('/api/erp/docs?type=other_expense&limit=200')).rows || [];
  const newExp = otherExp.find(r => r.partner_name === `运输公司${stamp}`);
  check(!!newExp && newExp.status === 'confirmed' && Number(newExp.total_amt) === 88 && newExp.settle_account === CASH, '其他费用单保存并审核成功');
  check((await page.locator('.so-table').innerText()).includes('已过账'), '列表出现「已过账」');
  const expRow = () => page.locator('.so-table .el-table__row', { hasText: `运输公司${stamp}` }).first();
  check((await expRow().locator('.col-ops .el-button', { hasText: '红冲' }).count()) === 1, '其他费用单行有「红冲」按钮');
  await expRow().locator('.col-ops .el-button', { hasText: '红冲' }).click();
  await confirmBox(page);
  await page.waitForTimeout(800);
  const stornoDoc = (await call('/api/erp/docs?type=other_expense&limit=200')).rows.find(r => r.partner_name === `运输公司${stamp}` && Number(r.total_amt) === -88);
  check(!!stornoDoc, '红冲生成对stornoDoc total_amt=-88');
  await page.screenshot({ path: `${out}/b4-other-expense-wide.png` });

  // —— 其他收入单
  await goto(page, '/finance/other-income');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他收入单列表可打开无错误');
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillNumber(page, /金额/, '20');
  await clickButton(page, '保存 (F2)');
  await page.waitForTimeout(600);
  const otherInc = (await call('/api/erp/docs?type=other_income&limit=200')).rows || [];
  const newInc = otherInc.filter(r => r.status === 'draft' && Number(r.total_amt) === 20)[0];
  check(!!newInc, '其他收入单保存草稿成功');
  const incRow = () => page.locator('.so-table .el-table__row', { hasText: '20.00' }).first();
  check((await incRow().locator('.col-ops .el-button', { hasText: '编辑' }).count()) >= 1, '草稿单有「编辑」按钮');
  check((await incRow().locator('.col-ops .el-button', { hasText: '审核' }).count()) >= 1, '草稿单有「审核」按钮');
  check((await incRow().locator('.col-ops .el-button', { hasText: '删除' }).count()) >= 1, '草稿单有「删除」按钮');
  await incRow().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  await page.waitForTimeout(600);
  const afterDel = (await call('/api/erp/docs?type=other_income&limit=200')).rows || [];
  check(!afterDel.some(r => r.id === newInc.id), '草稿单删除后消失');
  await page.screenshot({ path: `${out}/b4-other-income-wide.png` });

  // —— 账户转款单
  await goto(page, '/finance/transfer');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '账户转款单列表可打开无错误');
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  // 不填直接保存
  await clickButton(page, '保存 (F2)');
  await page.waitForTimeout(400);
  check(await dlg(page).locator('.el-form-item__error').first().isVisible(), '未填账户直接保存出现表单错误');
  // 转出=转入报错
  await selectDropdown(page, /转出账户/, CASH);
  await selectDropdown(page, /转入账户/, CASH);
  await clickButton(page, '保存 (F2)');
  await page.waitForTimeout(400);
  check(await dlg(page).locator('.el-message--error').isVisible() || await dlg(page).locator('.el-form-item__error').first().isVisible(), '转出=转入报错');
  // 正确填写
  await selectDropdown(page, /转出账户/, CASH);
  await selectDropdown(page, /转入账户/, BANK);
  await fillNumber(page, /金额/, '50');
  await clickButton(page, '保存并审核');
  await confirmBox(page);
  await page.waitForTimeout(800);
  const transfers = (await call('/api/erp/docs?type=transfer&limit=200')).rows || [];
  const newTr = transfers.find(r => Number(r.total_amt) === 50 && r.warehouse === CASH && r.warehouse_to === BANK && r.status === 'confirmed');
  check(!!newTr, '账户转款单保存并审核成功');
  check((await page.locator('.so-table').innerText()).includes('转出账户'), '列表表头含「转出账户」');
  check((await page.locator('.so-table').innerText()).includes('转入账户'), '列表表头含「转入账户」');
  await page.screenshot({ path: `${out}/b4-transfer-wide.png` });

  // —— 收款单带结算账户
  await goto(page, '/receipts');
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await page.locator('.el-form-item', { hasText: /客户/ }).first().locator('.el-select__wrapper').click();
  await page.waitForTimeout(400);
  await page.locator('.el-select-dropdown__item:visible', { hasText: '宏达' }).first().click();
  await page.waitForTimeout(600);
  await fillNumber(page, /金额/, '10');
  await selectDropdown(page, /收款账户/, CASH);
  await clickButton(page, '保存 (F2)');
  await page.waitForTimeout(600);
  const receipts = (await call('/api/erp/docs?type=receipt&limit=200')).rows || [];
  const newRec = receipts.filter(r => r.partner_name === '深圳市宏达电子有限公司' && Number(r.total_amt) === 10)[0];
  check(!!newRec && newRec.settle_account === CASH, '收款单结算账户保存成功');
  await page.screenshot({ path: `${out}/b4-receipt-wide.png` });

  await ctx.close();
}

// —— 商品侧档案
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // /goods/unit
  await goto(page, '/goods/unit');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '商品单位列表可打开无错误');
  const UNIT = `E4单位${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillByLabel(page, /^单位/, UNIT);
  await fillByLabel(page, /换算率/, '12');
  await clickButton(page, '保存');
  await page.waitForTimeout(800);
  const units = (await call('/api/erp/addon?kind=goods_unit')).rows || [];
  check(units.some(u => u.name === UNIT), '新增单位已落库');
  // 同名拦截
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillByLabel(page, /^单位/, UNIT);
  await clickButton(page, '保存');
  await page.waitForTimeout(400);
  check(await dlg(page).locator('.el-form-item__error').first().isVisible(), '同名单位被拦');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  // 删除
  await page.locator('.so-table .el-table__row', { hasText: UNIT }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  await page.waitForTimeout(600);
  const afterDel = (await call('/api/erp/addon?kind=goods_unit')).rows || [];
  check(!afterDel.some(u => u.name === UNIT), '单位删除后消失');
  await page.screenshot({ path: `${out}/b4-unit-wide.png` });

  // /goods/price-type
  await goto(page, '/goods/price-type');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '价格类型列表可打开无错误');
  const PT = `E4价格类型${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillByLabel(page, /类型名/, PT);
  await fillByLabel(page, /编码/, 'e4p');
  await clickButton(page, '保存');
  await page.waitForTimeout(600);
  const pts = (await call('/api/erp/addon?kind=price_type')).rows || [];
  check(pts.some(p => p.name === PT), '价格类型新增成功');
  await page.locator('.so-table .el-table__row', { hasText: PT }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  await page.waitForTimeout(600);
  const ptsAfter = (await call('/api/erp/addon?kind=price_type')).rows || [];
  check(!ptsAfter.some(p => p.name === PT), '价格类型删除后消失');

  // /goods/spec / /goods/nature / /goods/brand / /goods/price-level
  for (const path of ['/goods/spec', '/goods/nature', '/goods/brand', '/goods/price-level']) {
    await goto(page, path);
    check((await page.locator('.so-table .el-alert--error').count()) === 0, `${path} 可打开无错误`);
    check((await page.locator('.lfb-add').count()) === 0, `${path} 无新增按钮`);
    check((await rowsOf(page).locator('.col-ops .el-button', { hasText: '删除' }).count()) === 0, `${path} 无删除按钮`);
  }
  // /goods/brand 至少 1 行
  await goto(page, '/goods/brand');
  check((await rowsOf(page).count()) >= 1, '/goods/brand 至少 1 行');
  // /goods/price-level 表头含「成本」「售价」「批发价」
  await goto(page, '/goods/price-level');
  const tableHead = await page.locator('.el-table__header-wrapper th').allTextContents();
  check(tableHead.includes('成本'), '/goods/price-level 表头含「成本」');
  check(tableHead.includes('售价'), '/goods/price-level 表头含「售价」');
  check(tableHead.includes('批发价'), '/goods/price-level 表头含「批发价」');

  // 侧栏菜单项检查
  if (!(await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*商品单位\s*$/ }).count())) await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*商品\s*$/ }).first().click();
  await page.waitForTimeout(600);
  const menuText = (await page.locator('.zz-side .el-menu-item:visible').allTextContents()).map((t) => t.trim());
  check(menuText.includes('商品单位'), '侧栏含「商品单位」');
  check(menuText.includes('价格类型'), '侧栏含「价格类型」');
  check(menuText.includes('品牌管理'), '侧栏含「品牌管理」');
  check(menuText.includes('价格等级'), '侧栏含「价格等级」');
  await page.screenshot({ path: `${out}/b4-goods-menu-wide.png` });

  await ctx.close();
}

// —— 移仓单新建
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // 准备数据
  const SKU = `E4-${stamp}`;
  const PNAME = `E4 移仓端子${stamp}`;
  await call('/api/erp/products', { sku: SKU, name: PNAME, unit: 'PCS', cost: 0.5, price: 1 });
  await call('/api/erp/warehouses', { name: '二仓' });
  const otherIn = await call('/api/erp/docs', { type: 'other_in', partner: '期初', warehouse: '默认仓', lines: [{ sku: SKU, product_name: PNAME, qty: 100, price: 0.5, unit: 'PCS', amount: 50 }] });
  await call('/api/erp/docs/confirm', { id: otherIn.doc.id });
  await page.waitForTimeout(800);

  // 列表页
  await goto(page, '/stock/transfer');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '移仓单列表可打开无错误');
  await page.locator('.lfb-add', { hasText: '新增移仓单' }).click();
  await page.waitForTimeout(600);
  check(page.url().includes('/stock/transfer/new'), '点击新增进入 /stock/transfer/new');
  const soe = page.locator('.soe');
  await soe.waitFor();
  check((await soe.innerText()).includes('调出仓库'), '移仓单开单页含「调出仓库」');
  check((await soe.innerText()).includes('调入仓库'), '移仓单开单页含「调入仓库」');
  check(!(await soe.innerText()).includes('客户'), '移仓单开单页不含「客户」');
  check(!(await soe.innerText()).includes('单价'), '移仓单开单页不含「单价」');
  check(!(await soe.innerText()).includes('金额'), '移仓单开单页不含「金额」');

  // 不选调入仓库保存
  await clickButton(page, '保存 (F2)');
  await page.waitForTimeout(400);
  check(await page.locator('.el-message--error').isVisible() || await page.locator('.el-form-item__error').first().isVisible(), '未选调入仓库保存报错');
  // 选调入仓库
  await page.locator('.el-form-item', { hasText: /调入仓库/ }).first().locator('.el-select__wrapper').click();
  await page.waitForTimeout(400);
  await page.locator('.el-select-dropdown__item:visible', { hasText: '二仓' }).first().click();
  await page.waitForTimeout(600);
  // 商品选择
  await page.locator('[data-cell="0|product"] input').click();
  await page.waitForTimeout(400);
  await page.locator('[data-cell="0|product"] input').fill(SKU);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SKU }).first().click();
  await page.waitForTimeout(600);
  // 数量
  await page.locator('[data-cell="0|qty"] input').fill('30');
  await clickButton(page, '保存并审核');
  await confirmBox(page);
  await page.waitForTimeout(800);

  // 断言
  const transfers = (await call('/api/erp/docs?type=stock_transfer&limit=200')).rows || [];
  const newTr = transfers.find(r => r.product_hint.includes(SKU) && r.status === 'confirmed' && r.warehouse === '默认仓' && r.warehouse_to === '二仓');
  check(!!newTr, '移仓单保存并审核成功');
  const inv = (await call('/api/erp/inventory')).rows || [];
  const defaultInv = inv.find(r => r.warehouse === '默认仓' && r.sku === SKU);
  const ercangInv = inv.find(r => r.warehouse === '二仓' && r.sku === SKU);
  check(defaultInv && Number(defaultInv.stock_qty) === 70, '默认仓库存 100→70');
  check(ercangInv && Number(ercangInv.stock_qty) === 30, '二仓库存 0→30');
  await page.screenshot({ path: `${out}/b4-transfer-stock-wide.png` });

  // 回列表页
  await goto(page, '/stock/transfer');
  const trRow = () => page.locator('.so-table .el-table__row', { hasText: '已过账' }).first();
  check((await trRow().count()) >= 1, '移仓单出现且已过账');
  await trRow().click();
  await page.waitForTimeout(600);
  check(page.url().includes('/stock/transfer/'), '进入详情页');
  const footBtns = await page.locator('.soe-foot .el-button').allTextContents();
  check(footBtns.includes('删除'), '已过账移仓单详情页有「删除」按钮');
  check(!footBtns.includes('弃审'), '已过账移仓单详情页无「弃审」');
  check(!footBtns.includes('红冲'), '已过账移仓单详情页无「红冲」');
  await page.locator('.soe-foot .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  await page.waitForTimeout(800);
  const afterDel = (await call('/api/erp/docs?type=stock_transfer&limit=200')).rows || [];
  check(!afterDel.some(r => r.id === newTr.id), '移仓单删除后消失');
  const invAfter = (await call('/api/erp/inventory')).rows || [];
  const defaultInvAfter = invAfter.find(r => r.warehouse === '默认仓' && r.sku === SKU);
  const ercangInvAfter = invAfter.find(r => r.warehouse === '二仓' && r.sku === SKU);
  check(defaultInvAfter && Number(defaultInvAfter.stock_qty) === 100, '删除后默认仓库存恢复 100');
  check(!ercangInvAfter || Number(ercangInvAfter.stock_qty) === 0, '删除后二仓库存归零');
  await page.screenshot({ path: `${out}/b4-transfer-delete-wide.png` });

  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  // 桌面段把自己的移仓单删了：窄屏要有一张移仓单才能看到数据行
  const nsku = `E4N-${stamp}`;
  await call('/api/erp/products', { sku: nsku, name: `E4 窄屏端子${stamp}`, unit: 'PCS', cost: 0.5, price: 1 });
  const ni = await call('/api/erp/docs', { type: 'other_in', partner: '期初', warehouse: '默认仓', lines: [{ sku: nsku, product_name: `E4 窄屏端子${stamp}`, qty: 10, price: 0.5, unit: 'PCS', amount: 5 }] });
  await call('/api/erp/docs/confirm', { id: ni.doc.id });
  const nt = await call('/api/erp/docs', { type: 'stock_transfer', partner: '', warehouse: '默认仓', warehouse_to: '二仓', lines: [{ sku: nsku, product_name: `E4 窄屏端子${stamp}`, qty: 2, price: 0, unit: 'PCS', amount: 0 }] });
  await call('/api/erp/docs/confirm', { id: nt.doc.id });

  // /finance/transfer
  await goto(page, '/finance/transfer');
  for (const [path, name] of [['/finance/transfer', '账户转款单'], ['/finance/other-expense', '其他费用单'], ['/stock/transfer', '移仓单'], ['/goods/unit', '商品单位'], ['/goods/price-level', '价格等级']]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `窄屏${name}默认表格`);
    check(barH < 70, `窄屏${name}筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `窄屏${name}有数据行：${await rowsOf(page).count()}`);
    await page.screenshot({ path: `${out}/b4-${path.split('/').pop()}-narrow.png` });
  }

  // /stock/transfer/new
  await goto(page, '/stock/transfer/new');
  const soe = page.locator('.soe');
  await soe.waitFor();
  check(await soe.isVisible(), '窄屏移仓单新建页可打开');
  await page.screenshot({ path: `${out}/b4-transfer-new-narrow.png` });

  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
