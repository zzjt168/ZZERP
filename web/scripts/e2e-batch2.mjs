// 第二批（供应商 / 进货单 / 销售单 / 进货退货单 / 销售退货单）主路径 e2e：能打开、能开单、能审核、已过账能红冲；窄屏一行筛选条 + 高级查询抽屉。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端（dev :5173 或 /web/ 挂载）已在跑。只写一次性库。
// 用法：node scripts/e2e-batch2.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const SUP = `E2E供应商${stamp}`;
const SKU = `E2E-${stamp}`;

await call('/api/erp/partners', { name: '东莞胶壳厂B2', kind: 'supplier', contact: '周', phone: '13900000009' });
await call('/api/erp/products', { sku: SKU, name: `E2E 第二批端子${stamp}`, unit: 'PCS', cost: 0.4, price: 0.9 });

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
  page.on('console', (m) => m.type() === 'error' && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  return { ctx, page, logs };
}
const rowsOf = (page) => page.locator('.zz-applist .el-table__body tr.el-table__row');
const goto = async (page, path) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  await page.locator('.so, .soe, .home').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
};
// 只看本次灌的商品涉及的单据，重复跑也不受上一轮数据影响
const docs = async (type) => ((await call(`/api/erp/docs?type=${type}&limit=500`)).rows || []).filter((r) => String(r.product_hint || '').includes(SKU));

/** 开一张单：选往来方 → 选商品（单价取默认）→ 填数量 → 保存并审核（必要时连点二次确认） */
async function makeDoc(page, listPath, partnerKeyword, partnerName, sku, qty, { confirm = true } = {}) {
  await goto(page, listPath);
  await page.locator('.lfb-add').click();
  await page.locator('.soe').waitFor();
  await page.locator('[data-field="partner"] input').click();
  await page.locator('[data-field="partner"] input').fill(partnerKeyword);
  await page.waitForTimeout(600);
  await page.locator('.el-select-dropdown__item:visible', { hasText: partnerName }).first().click();
  await page.waitForTimeout(300);
  const prod = page.locator('[data-cell="0|product"] input').first();
  await prod.click();
  await prod.fill(sku);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: sku }).first().click();
  await page.waitForTimeout(500);
  const price = Number(await page.locator('[data-cell="0|price"] input').inputValue());
  await page.locator('[data-cell="0|qty"] input').fill(String(qty));
  if (!confirm) {
    await page.locator('.soe-foot .el-button', { hasText: /^保存 \(F2\)$/ }).click();
    await page.waitForTimeout(1200);
    return price;
  }
  await page.locator('.soe-foot .el-button--primary', { hasText: '保存并审核' }).click();
  for (let i = 0; i < 3; i++) {
    const btn = page.locator('.el-message-box__btns .el-button--primary');
    try {
      await btn.waitFor({ timeout: 2500 });
      await btn.click();
      await page.waitForTimeout(500);
    } catch (_) {
      break;
    }
  }
  await page.waitForTimeout(1200);
  return price;
}

// ================= 桌面 1440×900 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 供应商
  await goto(page, '/suppliers');
  check((await rowsOf(page).count()) >= 1, `供应商列表有数据：${await rowsOf(page).count()} 行`);
  check((await page.locator('.so-table').innerText()).includes('东莞胶壳厂B2'), '供应商列表含刚灌的供应商');
  check((await page.locator('.lfb-add').innerText()).includes('新增供应商'), '有「新增供应商」');
  check((await page.locator('.zz-applist .el-table__header').innerText()).includes('应付余额'), '表头是「应付余额」');
  await page.screenshot({ path: `${out}/b2-suppliers-wide.png` });
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible input').first().fill(SUP);
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.waitForTimeout(900);
  check((await page.locator('.so-table').innerText()).includes(SUP), '新增供应商后列表出现');
  const sups = (await call('/api/erp/partners?kind=supplier')).rows || [];
  check(sups.some((r) => r.name === SUP && r.kind === 'supplier'), '落库 kind=supplier');
  // 同名客户被拦
  await page.locator('.lfb-add').click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.locator('.el-dialog:visible input').first().fill('深圳市宏达电子有限公司');
  await page.locator('.el-dialog:visible .el-button--primary').click();
  await page.waitForTimeout(300);
  check(await page.locator('.el-dialog:visible .el-form-item__error').first().isVisible(), '与客户同名的供应商被拦');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);

  // —— 进货单：开单审核 → 入库 → 红冲
  const p1 = await makeDoc(page, '/purchase/inbound', '胶壳厂B2', '东莞胶壳厂B2', SKU, 50);
  check(Math.abs(p1 - 0.4) < 1e-9, `进货单默认取采购价 0.4（${p1}）`);
  let ib = await docs('inbound');
  check(ib.length === 1 && ib[0].status === 'confirmed' && ib[0].doc_type === 'inbound', `进货单落库并过账：${ib[0] && ib[0].doc_no}`);
  let inv = (await call('/api/erp/inventory')).rows.find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 50, `进货过账后库存 +50（${inv && inv.stock_qty}）`);
  await goto(page, '/purchase/inbound');
  check((await page.locator('.so-table').innerText()).includes('已过账'), '进货单列表状态「已过账」');
  const ibRow = page.locator('.so-table .el-table__row', { hasText: '已过账' }).first();
  check((await ibRow.locator('.col-ops .el-button', { hasText: '弃审' }).count()) === 0, '进货单没有「弃审」');
  await page.screenshot({ path: `${out}/b2-inbound-wide.png` });

  // —— 销售单：开单审核 → 出库 → 红冲
  const p2 = await makeDoc(page, '/sales/outbound', '宏达', '深圳市宏达电子有限公司', SKU, 20);
  check(Math.abs(p2 - 0.9) < 1e-9, `销售单默认取销售价 0.9（${p2}）`);
  const ob = await docs('outbound');
  check(ob.length === 1 && ob[0].status === 'confirmed', `销售单落库并过账：${ob[0] && ob[0].doc_no}`);
  inv = (await call('/api/erp/inventory')).rows.find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 30, `销售过账后库存 −20 → 30（${inv && inv.stock_qty}）`);

  // —— 销售退货单 / 进货退货单
  const p3 = await makeDoc(page, '/sales/returns', '宏达', '深圳市宏达电子有限公司', SKU, 5);
  const sr = await docs('sales_return');
  check(sr.length === 1 && sr[0].status === 'confirmed', `销售退货单落库并过账：${sr[0] && sr[0].doc_no}（单价 ${p3}）`);
  inv = (await call('/api/erp/inventory')).rows.find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 35, `销售退货入库 +5 → 35（${inv && inv.stock_qty}）`);
  const p4 = await makeDoc(page, '/purchase/returns', '胶壳厂B2', '东莞胶壳厂B2', SKU, 10);
  const pr = await docs('purchase_return');
  check(pr.length === 1 && pr[0].status === 'confirmed', `进货退货单落库并过账：${pr[0] && pr[0].doc_no}（单价 ${p4}）`);
  inv = (await call('/api/erp/inventory')).rows.find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 25, `进货退货出库 −10 → 25（${inv && inv.stock_qty}）`);

  // —— 草稿：保存不审核 → 列表有「草稿」→ 编辑/删除按钮
  await makeDoc(page, '/sales/outbound', '宏达', '深圳市宏达电子有限公司', SKU, 1, { confirm: false });
  await goto(page, '/sales/outbound');
  const draftRow = page.locator('.so-table .el-table__row', { hasText: '草稿' }).first();
  check((await draftRow.count()) === 1, '销售单列表出现「草稿」');
  check((await draftRow.locator('.col-ops .el-button', { hasText: '审核' }).count()) === 1 && (await draftRow.locator('.col-ops .el-button', { hasText: '删除' }).count()) === 1, '草稿行有 审核 / 删除');
  await page.screenshot({ path: `${out}/b2-outbound-wide.png` });
  await draftRow.locator('.col-ops .el-button', { hasText: '删除' }).click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1000);
  check((await docs('outbound')).length === 1, '草稿删除后只剩 1 张销售单');

  // —— 红冲：销售单
  await goto(page, '/sales/outbound');
  await page.locator('.so-table .el-table__row', { hasText: '已过账' }).first().locator('.col-ops .el-button', { hasText: '红冲' }).click();
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(1300);
  const ob2 = await docs('outbound');
  check(ob2.length === 2 && ob2.some((r) => Number(r.total_amt) < 0), `销售单红冲后生成红字单（${ob2.length} 张）`);
  inv = (await call('/api/erp/inventory')).rows.find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 45, `红冲销售单库存回补 +20 → 45（${inv && inv.stock_qty}）`);
  await goto(page, '/sales/outbound');
  const txt = await page.locator('.so-table').innerText();
  check(txt.includes('已红冲') && txt.includes('红冲单'), '列表显示「已红冲 / 红冲单」');
  check((await page.locator('.so-table .el-table__row', { hasText: '已红冲' }).first().locator('.col-ops .el-button', { hasText: '红冲' }).count()) === 0, '已红冲的单不再给「红冲」');
  await page.screenshot({ path: `${out}/b2-outbound-storno-wide.png` });

  // —— 详情页（已过账）：红冲按钮在底栏，没有弃审 / 删除
  await goto(page, '/purchase/inbound');
  await page.locator('.so-table .el-table__row', { hasText: '已过账' }).first().locator('.col-ops .el-button', { hasText: '详情' }).click();
  await page.locator('.soe').waitFor();
  await page.waitForTimeout(600);
  const foot = await page.locator('.soe-foot').innerText();
  check(foot.includes('红冲') && !foot.includes('弃审') && !foot.includes('删除'), `已过账进货单详情底栏：${foot.replace(/\s+/g, ' ').slice(-30)}`);
  await page.screenshot({ path: `${out}/b2-inbound-detail-wide.png` });

  // —— 客户 / 供应商页的「开单」
  await goto(page, '/suppliers');
  await page.locator('.so-table .el-table__row', { hasText: '东莞胶壳厂B2' }).first().locator('.col-ops .el-button', { hasText: '开单' }).click();
  await page.locator('.soe').waitFor();
  await page.waitForTimeout(800);
  check((await page.locator('[data-field="partner"] .el-select__wrapper').innerText()).includes('东莞胶壳厂B2'), '供应商页「开单」带入供应商进新增进货订单');
  check(page.url().includes('/purchase/orders/new'), '落在 /purchase/orders/new');

  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 窄屏 390×844（触屏）=================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, name, add] of [
    ['/suppliers', 'suppliers', true],
    ['/purchase/inbound', 'inbound', true],
    ['/sales/outbound', 'outbound', true],
    ['/purchase/returns', 'purchase-returns', true],
    ['/sales/returns', 'sales-returns', true],
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    const mode = await page.locator('.zz-applist').getAttribute('data-mode');
    check(mode === 'table', `${name} 窄屏默认表格（${mode}）`);
    check(barH < 70, `${name} 窄屏筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `${name} 窄屏有数据行：${await rowsOf(page).count()}`);
    await openAdv(page);
    check(await page.locator(ADV_DRAWER).isVisible(), `${name} 高级查询抽屉能开`);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${out}/b2-${name}-narrow.png` });
    if (add) check((await page.locator('.lfb-add').count()) === 1, `${name} 窄屏有新增`);
  }
  await goto(page, '/sales/outbound/new');
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${out}/b2-outbound-edit-narrow.png` });
  check((await page.locator('.soe-form .el-form-item__label', { hasText: '客户' }).count()) === 1, '窄屏销售单新增页往来方是「客户」');
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
