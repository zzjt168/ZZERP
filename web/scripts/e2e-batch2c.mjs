// 第二批 C（客户对账 / 供应商对账 / 超期应收应付）主路径 e2e：余额与对账明细累计一致、超期按往来 / 按单据、对象与账龄筛选；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch2c.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const CUS = `对账客户${stamp}`;
const SUP = `对账供应商${stamp}`;
const SKU = `E2C-${stamp}`;
const PNAME = `E2C 对账端子${stamp}`;

// 灌数据：客户 销售 1000（4 个月前）− 收款 200；供应商 进货 500（4 个月前）− 付款 100
await call('/api/erp/partners', { name: CUS, kind: 'customer', contact: '甲', phone: '13700000001' });
await call('/api/erp/partners', { name: SUP, kind: 'supplier', contact: '乙', phone: '13700000002' });
await call('/api/erp/products', { sku: SKU, name: PNAME, unit: 'PCS', cost: 0.5, price: 1 });
const mk = async (type, partner, body) => {
  const d = await call('/api/erp/docs', { type, partner, warehouse: '默认仓', ...body });
  if (d.ok) await call('/api/erp/docs/confirm', { id: d.doc.id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });
  return d;
};
const ln = (qty, price) => ({ sku: SKU, product_name: PNAME, qty, price, unit: 'PCS', amount: qty * price });
const d1 = await mk('inbound', SUP, { doc_date: '2026-08-01', lines: [ln(1000, 0.5)] });
const d2 = await mk('outbound', CUS, { doc_date: '2026-08-01', lines: [ln(1000, 1)] });
const r1 = await mk('receipt', CUS, { amount: 200 });
const r2 = await mk('payment', SUP, { amount: 100 });
check([d1, d2, r1, r2].every((d) => d.ok), `灌数据：进货 500 / 销售 1000 / 收款 200 / 付款 100 ${[d1, d2, r1, r2].map((d) => (d.ok ? d.doc.doc_no : d.error)).join(' ')}`);
const apiBal = async (kind, name) => ((await call(`/api/erp/partner-balances?kind=${kind}`)).rows || []).find((r) => r.name === name);
check(Math.abs(((await apiBal('customer', CUS)) || {}).balance - 800) < 0.01, '后端客户应收余额 800');
check(Math.abs(((await apiBal('supplier', SUP)) || {}).balance - 400) < 0.01, '后端供应商应付余额 400');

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
  await page.waitForTimeout(600);
};
const search = async (page, q) => {
  await page.locator('.lfb-search input').fill(q);
  await page.waitForTimeout(600);
};
const num = (s) => Number(String(s).replace(/[^\d.-]/g, ''));

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 客户对账
  await goto(page, '/reports/customer-recon');
  await search(page, CUS);
  check((await rowsOf(page).count()) === 1, '客户对账搜索命中 1 户');
  const rowTxt = await rowsOf(page).first().innerText();
  check(rowTxt.includes('1,000.00') && rowTxt.includes('200.00') && rowTxt.includes('800.00'), `行：销售 1,000 / 回款 200 / 应收 800（${rowTxt.replace(/\s+/g, ' ')}）`);
  check((await page.locator('.zz-applist .el-table__header').innerText()).includes('应收余额'), '表头是「应收余额」');
  check((await page.locator('.lfb-add').count()) === 0, '对账表只读：没有新增钮');
  await page.screenshot({ path: `${out}/b2c-customer-recon-wide.png` });
  await rowsOf(page).first().click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.waitForTimeout(800);
  const dlg = page.locator('.el-dialog:visible');
  const stRows = dlg.locator('.el-table__body tr.el-table__row');
  check((await stRows.count()) === 2, `对账明细 2 笔（销售单 + 收款单）：${await stRows.count()}`);
  const lastCells = await stRows.last().locator('td').allInnerTexts();
  check(num(lastCells[lastCells.length - 2]) === 800, `明细最后一行累计余额 = 800（${lastCells.join('|').replace(/\s+/g, ' ')}）`);
  check((await dlg.innerText()).includes('销售单') && (await dlg.innerText()).includes('收款单'), '明细含 销售单 / 收款单 类型');
  await page.screenshot({ path: `${out}/b2c-customer-statement-wide.png` });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  // 余额筛选
  await search(page, '');
  await page.locator('.lfb-chip', { hasText: '有欠款' }).click();
  await page.waitForTimeout(500);
  check((await page.locator('.so-table').innerText()).includes(CUS), '「有欠款」筛选包含该客户');

  // —— 供应商对账
  await goto(page, '/reports/supplier-recon');
  await search(page, SUP);
  check((await rowsOf(page).count()) === 1, '供应商对账搜索命中 1 户');
  const sTxt = await rowsOf(page).first().innerText();
  check(sTxt.includes('500.00') && sTxt.includes('100.00') && sTxt.includes('400.00'), `行：进货 500 / 付款 100 / 应付 400（${sTxt.replace(/\s+/g, ' ')}）`);
  check((await page.locator('.zz-applist .el-table__header').innerText()).includes('应付余额'), '表头是「应付余额」');
  await rowsOf(page).first().click();
  await page.locator('.el-dialog:visible').waitFor();
  await page.waitForTimeout(800);
  const sl = await page.locator('.el-dialog:visible .el-table__body tr.el-table__row').last().locator('td').allInnerTexts();
  check(num(sl[sl.length - 2]) === 400, `供应商明细累计余额 = 400（${sl.join('|').replace(/\s+/g, ' ')}）`);
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);

  // —— 超期应收应付：按往来
  await goto(page, '/reports/overdue');
  await search(page, String(stamp));
  let body = await page.locator('.so-table').innerText();
  check(body.includes(CUS) && body.includes(SUP), '超期（按往来，默认应收 + 应付）两者都在');
  check(body.includes('应收') && body.includes('应付'), '「类型」列有 应收 / 应付');
  await page.screenshot({ path: `${out}/b2c-overdue-partner-wide.png` });
  // 只看应付
  await page.locator('.lfb-group', { hasText: '对象' }).locator('.lfb-chip', { hasText: '应付' }).click();
  await page.waitForTimeout(1000);
  body = await page.locator('.so-table').innerText();
  check(body.includes(SUP) && !body.includes(CUS), '对象=应付：只剩供应商');
  // 账龄 ≥180：4 个月前的单据（≈134 天）不应出现
  await page.locator('.lfb-group', { hasText: '账龄' }).locator('.lfb-chip', { hasText: '≥180天' }).click();
  await page.waitForTimeout(1000);
  body = await page.locator('.so-table').innerText();
  check(!body.includes(SUP), '账龄 ≥180 天：4 个月前的单据不再出现');
  await page.locator('.lfb-tag-all, .lfb-tag').first().waitFor();
  await page.locator('.lfb-tag-all').click();
  await page.waitForTimeout(1000);
  // 按单据
  await page.locator('.lfb-group', { hasText: '视图' }).locator('.lfb-chip', { hasText: '按单据' }).click();
  await page.waitForTimeout(1000);
  const head = await page.locator('.zz-applist .el-table__header').innerText();
  check(head.includes('未结算金额') && head.includes('到期日'), '按单据视图：表头有「未结算金额 / 到期日」');
  await search(page, CUS);
  body = await rowsOf(page).first().innerText();
  check(body.includes(CUS) && body.includes('800.00'), `按单据：销售单未结 800（收款 200 按 FIFO 抵扣）：${body.replace(/\s+/g, ' ')}`);
  await page.screenshot({ path: `${out}/b2c-overdue-bill-wide.png` });

  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, name] of [['/reports/customer-recon', 'customer-recon'], ['/reports/supplier-recon', 'supplier-recon'], ['/reports/overdue', 'overdue']]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `${name} 窄屏默认表格`);
    check(barH < 70, `${name} 窄屏筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `${name} 窄屏有数据行：${await rowsOf(page).count()}`);
    await openAdv(page);
    check(await page.locator(ADV_DRAWER).isVisible(), `${name} 高级查询抽屉能开`);
    await page.screenshot({ path: `${out}/b2c-${name}-narrow-adv.png` });
    await page.keyboard.press('Escape');
    await page.waitForTimeout(500);
    await page.screenshot({ path: `${out}/b2c-${name}-narrow.png` });
  }
  await goto(page, '/reports/customer-recon');
  await rowsOf(page).first().tap();
  await page.locator('.el-dialog:visible').waitFor();
  await page.waitForTimeout(800);
  const w = await page.locator('.el-dialog:visible').evaluate((el) => el.getBoundingClientRect().width);
  check(w <= 390, `窄屏对账明细弹窗不超屏（宽 ${Math.round(w)}）`);
  await page.screenshot({ path: `${out}/b2c-statement-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
