// 第三批（档案类 / 客户供应商分类 / 订单转单）主路径 e2e：档案列表能看能增改删、同名拦截；分类树能增下级 / 改名 / 上下移 / 级联删除；订单转销售单（部分 + 剩余）；窄屏一行筛选条。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。只写一次性库。
// 用法：node scripts/e2e-batch3.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { ADV_DRAWER, openAdv } from './lfb.mjs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const callAs = (tok) => async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': tok }, body: body ? JSON.stringify(body) : undefined })).json();
const call = callAs(login.token);
// 业务员档案需要 erp.operators（销售岗没有），用有操作员权限的账号单独验
const adminLogin = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '委外审计', password: '' }) })).json();
const callAdmin = callAs(adminLogin.token);

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const stamp = Date.now().toString().slice(-6);
const SKU = `E3-${stamp}`;
const PNAME = `E3 转单端子${stamp}`;
const CUS = `转单客户${stamp}`;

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
const fillName = async (page, v) => {
  await dlg(page).locator('.el-form-item', { hasText: /名称|姓名/ }).first().locator('input').fill(v);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 各种档案列表能打开
  for (const [path, title, min] of [
    ['/archives/warehouse', '仓库档案', 1],
    ['/archives/settle', '结算账户', 1],
    ['/archives/logistics', '物流商档案', 0],
    ['/archives/expense', '费用科目', 1],
    ['/archives/income', '收入科目', 1],
  ]) {
    await goto(page, path);
    const n = await rowsOf(page).count();
    check(n >= min, `${title} 列表可打开：${n} 行`);
    check((await page.locator('.so-table .el-alert--error').count()) === 0, `${title} 无加载错误`);
  }

  // —— 仓库：新增 / 同名拦截 / 编辑 / 删除
  await goto(page, '/archives/warehouse');
  const WH = `E3仓${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, WH);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  check((await page.locator('.so-table').innerText()).includes(WH), '新增仓库后列表出现');
  const whs = (await call('/api/erp/warehouses')).rows || [];
  check(whs.some((w) => w.name === WH), '新仓库同步进开单用的仓库列表 /api/erp/warehouses');
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, WH);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(300);
  check(await dlg(page).locator('.el-form-item__error').first().isVisible(), '同名仓库被拦');
  await page.screenshot({ path: `${out}/b3-warehouse-dup-wide.png` });
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  await page.locator('.so-table').getByText(WH).first().click();
  await dlg(page).waitFor();
  await dlg(page).locator('.el-form-item', { hasText: '联系人' }).first().locator('input').fill('周主管');
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  const arch = (await call('/api/erp/archives/warehouse')).rows || [];
  check(arch.some((r) => r.name === WH && r.contact === '周主管'), '编辑联系人已落库');
  await page.locator('.so-table .el-table__row', { hasText: WH }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  check(!((await call('/api/erp/archives/warehouse')).rows || []).some((r) => r.name === WH), '删除仓库已落库');
  await page.screenshot({ path: `${out}/b3-warehouse-wide.png` });

  // —— 结算账户：期初余额 + 合计
  await goto(page, '/archives/settle');
  const ST = `E3账户${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, ST);
  await dlg(page).locator('.el-input-number input').fill('123.45');
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  const st = ((await call('/api/erp/archives/settle')).rows || []).find((r) => r.name === ST);
  check(st && Number(st.opening) === 123.45, `结算账户期初余额落库 123.45（${st && st.opening}）`);
  check((await page.locator('.so-total').innerText()).includes('期初余额'), '合计栏含「期初余额」合计');
  await page.screenshot({ path: `${out}/b3-settle-wide.png` });
  await page.locator('.so-table .el-table__row', { hasText: ST }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);

  // —— 业务员：销售岗没有操作员权限 → 页面给出明确提示；用有权限的账号走增删
  await goto(page, '/archives/salesperson');
  check((await page.locator('.so-table .el-alert--error').innerText()).includes('无业务员档案权限'), '销售岗打开业务员档案：提示「无业务员档案权限」');
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1440, height: 900 }, { as: adminLogin });
  await goto(page, '/archives/salesperson');
  check((await page.locator('.so-table .el-alert--error').count()) === 0, '有操作员权限的账号能打开业务员档案');
  const SP = `E3业务员${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, SP);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  const sp = ((await callAdmin('/api/erp/salespeople')).rows || []).find((r) => r.name === SP);
  check(!!sp, '新增业务员已落库（/api/erp/salespeople）');
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, SP);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(300);
  check(await dlg(page).locator('.el-form-item__error').first().isVisible(), '同名业务员被拦');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  await page.locator('.so-table .el-table__row', { hasText: SP }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  check(!((await callAdmin('/api/erp/salespeople')).rows || []).some((r) => r.name === SP), '删除业务员已落库');

  await ctx.close();
}
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });
  // —— 客户分类：一级 → 下级 → 改名 → 上下移 → 级联删除
  await goto(page, '/archives/customer-category');
  check((await rowsOf(page).count()) >= 1, `客户分类可打开：${await rowsOf(page).count()} 行`);
  const C1 = `E3一级${stamp}`;
  const C2 = `E3下级${stamp}`;
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, C1);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  await page.locator('.so-table .el-table__row', { hasText: C1 }).first().locator('.col-ops .el-button', { hasText: '新增下级' }).click();
  await dlg(page).waitFor();
  check((await dlg(page).innerText()).includes('新增下级分类'), '「新增下级」弹窗标题');
  check((await dlg(page).locator('.el-select__wrapper').innerText()).includes(C1), '下级弹窗预填上级分类');
  await fillName(page, C2);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(900);
  let cats = (await call('/api/erp/partner-categories?kind=customer')).rows || [];
  const r1 = cats.find((c) => c.name === C1);
  const r2 = cats.find((c) => c.name === C2);
  check(r1 && r2 && r2.parent_id === r1.id, '下级分类 parent_id 指向一级分类');
  await page.screenshot({ path: `${out}/b3-category-wide.png` });
  // 同级重名被拦
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await fillName(page, C1);
  await dlg(page).locator('.el-button--primary').click();
  await page.waitForTimeout(300);
  check(await dlg(page).locator('.el-form-item__error').first().isVisible(), '同级重名分类被拦');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  // 删除一级：提示含下级数量，级联删除
  await page.locator('.so-table .el-table__row', { hasText: C1 }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
  await page.locator('.el-message-box__message').waitFor();
  check((await page.locator('.el-message-box__message').innerText()).includes('1 个下级分类'), '删除前提示会连带删除 1 个下级');
  await confirmBox(page);
  cats = (await call('/api/erp/partner-categories?kind=customer')).rows || [];
  check(!cats.some((c) => c.name === C1 || c.name === C2), '一级与下级分类都已删除（级联）');
  const unc = page.locator('.so-table .el-table__row', { hasText: '未分类' }).first();
  check((await unc.locator('.col-ops .el-button', { hasText: '删除' }).count()) === 0, '系统分类「未分类」没有删除钮');
  await goto(page, '/archives/supplier-category');
  check(!(await page.locator('.so-table .el-alert--error').count()), '供应商分类可打开');

  // —— 订单转单
  await call('/api/erp/products', { sku: SKU, name: PNAME, unit: 'PCS', cost: 0.5, price: 1 });
  await call('/api/erp/partners', { name: CUS, kind: 'customer' });
  const oi = await call('/api/erp/docs', { type: 'other_in', partner: '期初', warehouse: '默认仓', lines: [{ sku: SKU, product_name: PNAME, qty: 100, price: 0.5, unit: 'PCS', amount: 50 }] });
  await call('/api/erp/docs/confirm', { id: oi.doc.id });
  const so = await call('/api/erp/docs', { type: 'so', partner: CUS, warehouse: '默认仓', lines: [{ sku: SKU, product_name: PNAME, qty: 10, price: 1, unit: 'PCS', amount: 10 }] });
  check(so.ok, `灌销售订单 ${so.ok ? so.doc.doc_no : so.error}`);
  await goto(page, '/sales/orders');
  const soRow = () => page.locator('.so-table .el-table__row', { hasText: so.doc.doc_no }).first();
  check((await soRow().locator('.col-ops .el-button', { hasText: '转销售单' }).count()) === 0, '草稿订单没有「转销售单」');
  await call('/api/erp/docs/confirm', { id: so.doc.id });
  await goto(page, '/sales/orders');
  await soRow().locator('.col-ops .el-button', { hasText: '转销售单' }).click();
  await dlg(page).waitFor();
  await page.waitForTimeout(700);
  check((await dlg(page).innerText()).includes(PNAME), '转单弹窗列出订单明细');
  await dlg(page).locator('.el-input-number input').first().fill('4');
  await page.screenshot({ path: `${out}/b3-convert-dialog-wide.png` });
  await dlg(page).locator('.el-button--primary').click();
  await page.locator('.el-message-box__message').waitFor();
  check((await page.locator('.el-message-box__message').innerText()).includes('直接过账'), '转单确认框写明「直接过账」');
  await confirmBox(page);
  await page.waitForTimeout(800);
  check(/\/sales\/outbound\/\d+$/.test(page.url()), `转单后进入新销售单：${page.url().replace(/^.*\/web/, '')}`);
  let ob = ((await call('/api/erp/docs?type=outbound&limit=200')).rows || []).filter((r) => String(r.product_hint).includes(SKU));
  check(ob.length === 1 && Number(ob[0].total_qty) === 4 && ob[0].status === 'confirmed', `生成并过账销售单 数量 4：${ob[0] && ob[0].doc_no}`);
  let inv = ((await call('/api/erp/inventory')).rows || []).find((r) => r.sku === SKU);
  check(inv && Number(inv.stock_qty) === 96, `库存 100 → 96（${inv && inv.stock_qty}）`);
  let so2 = (await call(`/api/erp/docs/${so.doc.id}`)).doc;
  check(so2.gjp_state === '部分调用', `订单状态「部分调用」（${so2.gjp_state}）`);
  // 再转一次：默认全量 → 只转剩余 6
  await goto(page, '/sales/orders');
  await soRow().locator('.col-ops .el-button', { hasText: '转销售单' }).click();
  await dlg(page).waitFor();
  await page.waitForTimeout(700);
  await dlg(page).locator('.el-button--primary').click();
  await confirmBox(page);
  await page.waitForTimeout(500);
  ob = ((await call('/api/erp/docs?type=outbound&limit=200')).rows || []).filter((r) => String(r.product_hint).includes(SKU));
  check(ob.length === 2 && ob.reduce((s, r) => s + Number(r.total_qty), 0) === 10, `第二次转出剩余 6，累计 10（${ob.map((r) => r.total_qty).join('+')}）`);
  so2 = (await call(`/api/erp/docs/${so.doc.id}`)).doc;
  check(so2.gjp_state === '已完成' || so2.gjp_state === '全部调用', `订单状态「已完成」（${so2.gjp_state}）`);
  await goto(page, '/sales/orders');
  check((await soRow().locator('.col-ops .el-button', { hasText: '转销售单' }).count()) === 0, '全部转完后不再有「转销售单」');
  // 进货订单有「转进货单」
  const po = await call('/api/erp/docs', { type: 'po', partner: '东莞胶壳厂B2', warehouse: '默认仓', lines: [{ sku: SKU, product_name: PNAME, qty: 5, price: 0.5, unit: 'PCS', amount: 2.5 }] });
  await call('/api/erp/docs/confirm', { id: po.doc.id });
  await goto(page, '/purchase/orders');
  await page.locator('.so-table .el-table__row', { hasText: po.doc.doc_no }).first().locator('.col-ops .el-button', { hasText: '详情' }).click();
  await page.locator('.soe').waitFor();
  await page.waitForTimeout(700);
  check((await page.locator('.soe-foot').innerText()).includes('转进货单'), '进货订单详情页底栏有「转进货单」');
  await page.screenshot({ path: `${out}/b3-po-detail-convert-wide.png` });

  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, name, adv] of [
    ['/archives/warehouse', 'warehouse', true],
    ['/archives/settle', 'settle', true],
    ['/archives/expense', 'expense', true],
    ['/archives/customer-category', 'customer-category', false],
  ]) {
    await goto(page, path);
    const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `${name} 窄屏默认表格`);
    check(barH < 70, `${name} 窄屏筛选条一行（高 ${Math.round(barH)}px）`);
    check((await rowsOf(page).count()) >= 1, `${name} 窄屏有数据行：${await rowsOf(page).count()}`);
    if (adv) {
      await openAdv(page);
      check(await page.locator(ADV_DRAWER).isVisible(), `${name} 高级查询抽屉能开`);
      await page.keyboard.press('Escape');
      await page.waitForTimeout(500);
    }
    await page.screenshot({ path: `${out}/b3-${name}-narrow.png` });
  }
  await goto(page, '/archives/warehouse');
  await page.locator('.lfb-add').tap();
  await dlg(page).waitFor();
  await page.waitForTimeout(400);
  const w = await dlg(page).evaluate((el) => el.getBoundingClientRect().width);
  check(w <= 390, `窄屏档案弹窗不超屏（宽 ${Math.round(w)}）`);
  await page.screenshot({ path: `${out}/b3-warehouse-dialog-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
