// 第二批 B（付款单 / 库存业务单据只读列表）主路径 e2e：付款单能开能审能红冲；移仓 / 盘点 / 库存调整 / 其他入库 / 其他出库列表能看明细、没有新增钮、侧栏「+」仍进旧版内嵌新建；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch2b.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { ADV_DRAWER, openAdv } from './lfb.mjs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const call = async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': login.token }, body: body ? JSON.stringify(body) : undefined })).json();

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const stamp = Date.now().toString().slice(-6);
const SUP = `付款供应商${stamp}`;
const SKU = `E2B-${stamp}`;

// 灌数据
await call('/api/erp/partners', { name: SUP, kind: 'supplier', contact: '周', phone: '13900000008' });
await call('/api/erp/products', { sku: SKU, name: `E2B 测试端子${stamp}`, unit: 'PCS', cost: 0.3, price: 0.6 });
await call('/api/erp/warehouses', { name: '二仓' });
const line = (qty, extra = {}) => ({ sku: SKU, product_name: `E2B 测试端子${stamp}`, qty, price: 0.3, unit: 'PCS', amount: qty * 0.3, ...extra });
const mk = async (type, body) => {
  const d = await call('/api/erp/docs', { type, partner: '', warehouse: '默认仓', note: `e2e ${type}`, ...body });
  if (d.ok) await call('/api/erp/docs/confirm', { id: d.doc.id });
  return d;
};
const oi = await mk('other_in', { lines: [line(100)] });
const ot = await mk('other_out', { lines: [line(5)] });
const tr = await mk('stock_transfer', { warehouse: '默认仓', warehouse_to: '二仓', lines: [line(20)] });
const ck = await mk('stock_check', { lines: [line(98, { book_qty: 95 })] });
const ad = await mk('stock_adjust', { lines: [line(3)] });
console.log('灌数据', [oi, ot, tr, ck, ad].map((d) => (d.ok ? d.doc.doc_no : 'ERR ' + d.error)).join(' / '));
check([oi, ot, tr, ck, ad].every((d) => d.ok), '灌数据：入库 / 出库 / 移仓 / 盘点 / 调整单已建并审核');
await call('/api/erp/docs', { type: 'inbound', partner: SUP, warehouse: '默认仓', lines: [line(10)] }).then((d) => d.ok && call('/api/erp/docs/confirm', { id: d.doc.id }));

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
async function open(viewport, { touch = false } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter')).forEach((k) => localStorage.removeItem(k));
  }, [login.token, login.user]);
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
  await page.waitForTimeout(500);
};
const docs = async (type, partner = '') => ((await call(`/api/erp/docs?type=${type}&limit=200`)).rows || []).filter((r) => !partner || r.partner_name === partner);

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 付款单
  await goto(page, '/payments');
  check((await page.locator('.lfb-add').innerText()).includes('新增付款单'), '付款单列表有「新增付款单」');
  check((await page.locator('.zz-applist .el-table__header').innerText()).includes('供应商名称'), '表头是「供应商名称 / 付款金额」');
  await page.screenshot({ path: `${out}/b2b-payments-wide.png` });
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible .el-select input').first().click();
  await page.locator('.el-dialog:visible .el-select input').first().fill(SUP);
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SUP }).first().click();
  await page.waitForTimeout(800);
  check((await page.locator('.el-dialog:visible').innerText()).includes('当前应付'), '选供应商后提示「当前应付」');
  await page.locator('.el-dialog:visible .el-input-number input').fill('3');
  await page.locator('.el-dialog:visible textarea').fill('e2e 付款');
  await page.screenshot({ path: `${out}/b2b-payment-dialog-wide.png` });
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1500);
  let pays = await docs('payment', SUP);
  check(pays.length === 1 && pays[0].doc_type === 'payment' && Number(pays[0].total_amt) === 3 && pays[0].status === 'confirmed', `付款单落库 3 元并过账：${pays[0] && pays[0].doc_no}`);
  check((await page.locator('.so-table').innerText()).includes('已过账'), '付款单列表状态「已过账」');
  const row = page.locator('.so-table .el-table__row', { hasText: '已过账' }).first();
  check((await row.locator('.col-ops .el-button', { hasText: '弃审' }).count()) === 0, '已过账付款单没有「弃审」');
  await row.locator('.col-ops .el-button', { hasText: '红冲' }).click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1300);
  pays = await docs('payment', SUP);
  check(pays.length === 2 && pays.some((r) => Number(r.total_amt) === -3), '付款单红冲后生成 −3 的对冲单');
  await page.screenshot({ path: `${out}/b2b-payments-storno-wide.png` });
  // 草稿
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible .el-select input').first().click();
  await page.locator('.el-dialog:visible .el-select input').first().fill(SUP);
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SUP }).first().click();
  await page.locator('.el-dialog:visible .el-input-number input').fill('1');
  await page.locator('.el-dialog:visible .el-button', { hasText: /^保存$/ }).click();
  await page.waitForTimeout(1200);
  check((await page.locator('.so-table').innerText()).includes('草稿'), '付款单保存为草稿');

  // —— 库存业务单据只读列表
  for (const [path, title, hasTo] of [
    ['/stock/transfer', '移仓单', true],
    ['/stock/check', '盘点单', false],
    ['/stock/adjust', '库存调整单', false],
    ['/stock/other-in', '其他入库单', false],
    ['/stock/other-out', '其他出库单', false],
  ]) {
    await goto(page, path);
    const n = await rowsOf(page).count();
    check(n >= 1, `${title} 列表有数据：${n} 行`);
    // 移仓单（第四批）、其他入库 / 其他出库 / 库存调整单（第九批）、盘点单（第十批）已有 Vue 开单页：有「新增」，点行进开单页（详见 e2e-batch4 / 9 / 10）
    const hasVueEdit = ['/stock/transfer', '/stock/check', '/stock/adjust', '/stock/other-in', '/stock/other-out'].includes(path);
    check((await page.locator('.lfb-add').count()) === (hasVueEdit ? 1 : 0), `${title} ${hasVueEdit ? '有「新增」（Vue 开单页）' : '只读：列表页没有「新增」钮'}`);
    if (hasTo) check((await page.locator('.zz-applist .el-table__header').innerText()).includes('调入仓库'), `${title} 有「调入仓库」列`);
    if (hasVueEdit) {
      await rowsOf(page).first().click();
      await page.waitForURL(new RegExp(`${path.replace(/\//g, '\\/')}\\/\\d+$`));
      check(true, `${title} 点行进开单页（不再是只读弹窗）`);
      continue;
    }
    await rowsOf(page).first().click();
    await page.locator('.el-dialog:visible').waitFor();
    await page.waitForTimeout(500);
    const dtxt = await page.locator('.el-dialog:visible').innerText();
    check(dtxt.includes(SKU) || dtxt.includes('E2B'), `${title} 点行打开明细弹窗，含商品行`);
    if (path === '/stock/check') check(dtxt.includes('账面数量') && dtxt.includes('盈亏'), '盘点单明细有「账面数量 / 盈亏」');
    await page.screenshot({ path: `${out}/b2b-${path.split('/').pop()}-wide.png` });
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
  }

  // 成本调整单第十二批已迁 Vue（草稿 + 确认）：侧栏「+」进列表并弹出新增弹窗，不再有内嵌旧版新建
  const sideItem = page.locator('.zz-side .el-menu-item:visible').filter({ hasText: /^\s*成本调整单\s*$/ });
  if (!(await sideItem.count())) await page.locator('.zz-side .el-sub-menu__title', { hasText: '库存' }).first().click();
  const item = page.locator('.zz-side .el-menu-item:visible').filter({ hasText: /^\s*成本调整单\s*$/ }).first();
  await item.hover();
  await item.locator('.zz-menu-plus').click();
  await page.waitForURL('**/stock/cost-adjust**');
  await page.locator('.el-dialog:visible').first().waitFor();
  check((await page.locator('iframe[data-legacy="cost_adjust"]').count()) === 0, '侧栏「成本调整单 +」→ Vue 新增弹窗（没有内嵌旧版；盘点单 / 移仓单 / 其他入出库 / 库存调整的 + 也都已进 Vue 开单页）');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${out}/b2b-cost-adjust-new-dialog-wide.png` });
  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, name, add] of [['/payments', 'payments', true], ['/stock/transfer', 'transfer', true], ['/stock/check', 'check', true], ['/stock/other-in', 'other-in', true]]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `${name} 窄屏默认表格`);
    check(barH < 70, `${name} 窄屏筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `${name} 窄屏有数据行：${await rowsOf(page).count()}`);
    await openAdv(page);
    check(await page.locator(ADV_DRAWER).isVisible(), `${name} 高级查询抽屉能开`);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${out}/b2b-${name}-narrow.png` });
    check((await page.locator('.lfb-add').count()) === (add ? 1 : 0), `${name} 窄屏新增钮 ${add ? '有' : '无'}`);
  }
  await goto(page, '/stock/check');
  await rowsOf(page).first().tap();
  await page.waitForURL(/\/stock\/check\/\d+$/);
  await page.locator('.soe').waitFor();
  const w = await page.locator('.soe').evaluate((el) => el.getBoundingClientRect().width);
  check(w <= 390, `窄屏盘点单详情页不超屏（宽 ${Math.round(w)}）`);
  await page.screenshot({ path: `${out}/b2b-check-dialog-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
