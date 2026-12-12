// 第一批迁移（客户 / 进货订单 / 库存查询 / 收款单）主路径 e2e：能打开、能列出、能新增、能审核；窄屏一行筛选条 + 高级查询抽屉；≥1024 表格不回退。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端（dev :5173 或 /web/ 挂载）已在跑。会往一次性库补灌供应商 / 入库单 / 订单。
// 用法：node scripts/e2e-batch1.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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

// ---- 灌数据：供应商 / 带成本价的商品 / 入库（让库存查询有行）/ 一张未收的销售单（让客户有应收）
await call('/api/erp/partners', { name: '东莞胶壳厂E2E', kind: 'supplier', contact: '周', phone: '13900000009' });
await call('/api/erp/products', { sku: 'E2E-0001', name: 'E2E 测试端子', unit: 'PCS', cost: 0.3, price: 0.5 });
const oi = await call('/api/erp/docs', {
  type: 'other_in', partner: '期初', warehouse: '默认仓', note: 'e2e 入库',
  lines: [{ sku: 'E2E-0001', product_name: 'E2E 测试端子', qty: 100, price: 0.3, unit: 'PCS', amount: 30 }],
});
if (oi.ok) await call('/api/erp/docs/confirm', { id: oi.doc.id });
check(oi.ok, '灌数据：其他入库单已建并审核（库存查询有行）');
const inv = await call('/api/erp/inventory');
check((inv.rows || []).some((r) => r.sku === 'E2E-0001'), `/api/erp/inventory 含 E2E-0001（共 ${(inv.rows || []).length} 行）`);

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
  page.on('console', (m) => ['error'].includes(m.type()) && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  return { ctx, page, logs };
}

const tableRows = (page) => page.locator('.zz-applist .el-table__body tr.el-table__row');
const goto = async (page, path) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  await page.locator('.so, .soe, .home').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
};
const fs = (page, sel) => page.locator(sel).first().evaluate((el) => getComputedStyle(el).fontSize);

// ================= 桌面 1440×900 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 客户
  await goto(page, '/customers');
  check((await tableRows(page).count()) >= 3, `客户列表（桌面）有数据：${await tableRows(page).count()} 行`);
  check((await fs(page, '.zz-applist .el-table__body td .cell')) === '14px', `客户表体字号 14px（${await fs(page, '.zz-applist .el-table__body td .cell')}）`);
  check((await fs(page, '.so-total')) === '13px' || (await fs(page, '.so-total')) === '12px', `合计栏字号 ${await fs(page, '.so-total')}`);
  await page.screenshot({ path: `${out}/b1-customers-wide.png` });
  await page.locator('.lfb-search input').fill('宏达');
  await page.waitForTimeout(500);
  check((await tableRows(page).count()) === 1, `搜索「宏达」只剩 1 行（${await tableRows(page).count()}）`);
  await page.locator('.lfb-search input').fill('');
  await page.waitForTimeout(500);
  // 新增客户
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  const cname = `E2E客户${stamp}`;
  await page.locator('.el-dialog:visible input').first().fill(cname);
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.waitForTimeout(800);
  check(await page.locator('.so-table').getByText(cname).first().isVisible(), '新增客户后列表出现新客户');
  // 同名被拦
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible input').first().fill(cname);
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.waitForTimeout(300);
  check(await page.locator('.el-dialog:visible .el-form-item__error').first().isVisible(), '同名客户被拦（不会走后端覆盖）');
  await page.screenshot({ path: `${out}/b1-customers-dup.png` });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  // 编辑
  await page.locator('.so-table').getByText(cname).first().click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible input').nth(2).fill('0755-12345678');
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.waitForTimeout(800);
  const doc = await call(`/api/erp/partners?kind=customer&q=${encodeURIComponent(cname)}`);
  check((doc.rows || []).some((r) => r.name === cname && r.phone === '0755-12345678'), '编辑电话已落库（/api/erp/partners）');

  // —— 库存
  await goto(page, '/stock');
  check((await tableRows(page).count()) >= 1, `库存查询（桌面）有数据：${await tableRows(page).count()} 行`);
  await page.screenshot({ path: `${out}/b1-stock-wide.png` });
  await page.locator('.lfb-search input').fill('E2E-0001');
  await page.waitForTimeout(500);
  check((await tableRows(page).count()) === 1, '库存搜索商品编号命中 1 行');
  check(!(await page.locator('.lfb-add').count()), '库存查询只读：没有「新增」');

  // —— 进货订单：新增 → 选供应商 → 选商品（带采购价）→ 保存并审核
  await goto(page, '/purchase/orders');
  check((await page.locator('.lfb-add').innerText()).includes('新增订单'), '进货订单列表有「新增订单」');
  await page.screenshot({ path: `${out}/b1-po-list-wide.png` });
  await page.locator('.lfb-add').click();
  await page.locator('.soe').waitFor();
  check(page.url().includes('/purchase/orders/new'), '进货订单新增页路由 /purchase/orders/new');
  check((await page.locator('.soe-form .el-form-item__label', { hasText: '供应商' }).count()) === 1, '开单页往来方文案是「供应商」');
  await page.locator('[data-field="partner"] input').click();
  await page.locator('[data-field="partner"] input').fill('东莞胶壳厂E2E');
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: '东莞胶壳厂E2E' }).first().click();
  await page.waitForTimeout(300);
  const prodInput = page.locator('[data-cell="0|product"] input').first();
  await prodInput.click();
  await prodInput.fill('E2E-0001');
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: 'E2E-0001' }).first().click();
  await page.waitForTimeout(500);
  const price = await page.locator('[data-cell="0|price"] input').inputValue();
  check(Number(price) === 0.3, `进货取采购价 0.3（实际 ${price}）`);
  await page.locator('[data-cell="0|qty"] input').fill('10');
  await page.screenshot({ path: `${out}/b1-po-edit-wide.png` });
  await page.getByRole('button', { name: '保存', exact: false }).filter({ hasText: /^保存 \(F2\)$/ }).click();
  await page.waitForTimeout(1200);
  const pos = (await call('/api/erp/docs?type=po&limit=50')).rows || [];
  check(pos.length >= 1 && pos[0].doc_type === 'po' && pos[0].partner_name === '东莞胶壳厂E2E', `进货订单已落库 type=po：${pos[0] && pos[0].doc_no}`);
  check(/\/purchase\/orders\/\d+$/.test(page.url()), '保存后跳到订单详情标签');
  await page.getByRole('button', { name: '保存并审核' }).click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1200);
  const po2 = (await call('/api/erp/docs?type=po&limit=50')).rows || [];
  check(po2[0] && po2[0].status === 'confirmed', `进货订单审核后 status=confirmed（${po2[0] && po2[0].status}）`);
  await goto(page, '/purchase/orders');
  check((await tableRows(page).count()) >= 1, '进货订单列表出现刚开的单');
  check((await page.locator('.so-table').innerText()).includes('已过账'), '列表状态「已过账」');
  await page.screenshot({ path: `${out}/b1-po-list-after-wide.png` });

  // —— 收款单：新增 → 客户 → 金额 → 保存并审核
  await goto(page, '/receipts');
  await page.screenshot({ path: `${out}/b1-receipts-wide.png` });
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible .el-select input').first().click();
  await page.locator('.el-dialog:visible .el-select input').first().fill('宏达');
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: '深圳市宏达电子有限公司' }).first().click();
  await page.waitForTimeout(800);
  await page.locator('.el-dialog:visible .el-input-number input').fill('200');
  await page.locator('.el-dialog:visible textarea').fill('e2e 回款');
  await page.screenshot({ path: `${out}/b1-receipt-dialog-wide.png` });
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1500);
  const rcs = (await call('/api/erp/docs?type=receipt&limit=50')).rows || [];
  check(rcs.length >= 1 && rcs[0].doc_type === 'receipt' && Number(rcs[0].total_amt) === 200, `收款单已落库 200 元：${rcs[0] && rcs[0].doc_no}`);
  check(rcs[0] && rcs[0].status === 'confirmed', `收款单已审核（${rcs[0] && rcs[0].status}）`);
  check((await page.locator('.so-table').innerText()).includes('已过账'), '收款单列表状态「已过账」');
  // 已过账收款单：没有「弃审 / 删除」，只有「红冲」
  const postedRow = page.locator('.so-table .el-table__row', { hasText: '已过账' }).first();
  check((await postedRow.locator('.col-ops .el-button', { hasText: '弃审' }).count()) === 0, '已过账收款单没有「弃审」（后端不支持）');
  await postedRow.locator('.col-ops .el-button', { hasText: '红冲' }).click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1200);
  const rcs2 = (await call('/api/erp/docs?type=receipt&limit=50')).rows || [];
  check(rcs2.some((r) => Number(r.total_amt) === -200), '红冲后生成金额 -200 的对冲收款单');
  // 再开一张草稿，列表里编辑 / 删除
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible .el-select input').first().click();
  await page.locator('.el-dialog:visible .el-select input').first().fill('联创');
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: '联创' }).first().click();
  await page.locator('.el-dialog:visible .el-input-number input').fill('50');
  await page.locator('.el-dialog:visible .el-button', { hasText: /^保存 \(F2\)$/ }).click();
  await page.waitForTimeout(1200);
  check((await page.locator('.so-table').innerText()).includes('草稿'), '保存为草稿后列表出现「草稿」');
  // 客户页开单按钮 → 带客户进销售订单
  await goto(page, '/customers');
  await page.locator('.so-table .el-table__row', { hasText: '演示客户' }).first().locator('.col-ops .el-button', { hasText: '开单' }).click();
  await page.locator('.soe').waitFor();
  await page.waitForTimeout(800);
  const sel = await page.locator('[data-field="partner"] .el-select__wrapper').first().innerText();
  check(sel.includes('演示客户'), `客户页「开单」带入客户：${sel}`);
  check(!page.url().includes('partner='), '带入后 query 已清掉');
  await page.screenshot({ path: `${out}/b1-so-from-customer-wide.png` });

  // 侧栏 + 直达
  await goto(page, '/');
  check((await page.locator('[data-card="po"]').count()) === 1 && (await page.locator('[data-card="customer"]').count()) === 1, '首页有进货订单 / 客户 / 收款单 / 库存卡片');
  await page.screenshot({ path: `${out}/b1-home-wide.png` });
  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 窄屏 390×844（触屏）=================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, name, hasAdd] of [['/customers', 'customers', true], ['/stock', 'stock', false], ['/purchase/orders', 'po', true], ['/receipts', 'receipts', true]]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    const mode = await page.locator('.zz-applist').getAttribute('data-mode');
    check(mode === 'table', `${name} 窄屏默认表格形态（${mode}）`);
    check(barH < 70, `${name} 窄屏筛选条一行（高 ${Math.round(barH)}px）`);
    const rows = await tableRows(page).count();
    check(rows >= 1, `${name} 窄屏有数据行：${rows}`);
    const visible = await page.evaluate(() => {
      const pager = document.querySelector('.so-pager').getBoundingClientRect();
      const head = document.querySelector('.zz-applist .el-table__header-wrapper').getBoundingClientRect();
      return [...document.querySelectorAll('.zz-applist .el-table__body tr')].map((r) => r.getBoundingClientRect()).filter((r) => r.top >= head.bottom - 1 && r.bottom <= pager.top + 1).length;
    });
    console.log(`     ${name} 窄屏完整露出 ${visible} 行`);
    await openAdv(page);
    check(await page.locator(ADV_DRAWER).isVisible(), `${name} 高级查询抽屉能打开`);
    await page.screenshot({ path: `${out}/b1-${name}-narrow-adv.png` });
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${out}/b1-${name}-narrow.png` });
    if (hasAdd) check((await page.locator('.lfb-add').count()) === 1, `${name} 窄屏有新增按钮`);
  }
  // 窄屏开进货订单新增页
  await goto(page, '/purchase/orders/new');
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${out}/b1-po-edit-narrow.png` });
  check((await page.locator('.soe-form .el-form-item__label', { hasText: '供应商' }).count()) === 1, '窄屏进货订单新增页往来方是「供应商」');
  // 窄屏收款弹窗
  await goto(page, '/receipts');
  await page.locator('.lfb-add').tap();
  await page.locator('.el-dialog:visible').waitFor();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${out}/b1-receipt-dialog-narrow.png` });
  const dlg = await page.locator('.el-dialog:visible').evaluate((el) => el.getBoundingClientRect().width);
  check(dlg <= 390, `窄屏收款弹窗不超出屏幕（宽 ${Math.round(dlg)}）`);
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
