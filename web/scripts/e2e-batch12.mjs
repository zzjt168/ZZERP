// 第十二批（基础设置 + 单据设置 + 调价单 + 成本调整单 + 拆装单 + 分量盘点单 + 侧栏入口 + 窄屏）e2e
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
const PA = `P12A-${stamp}`;
const PB = `P12B-${stamp}`;
const PC = `P12C-${stamp}`;
const PNAME_A = `P12 ${PA}`;
const PNAME_B = `P12 ${PB}`;
const PNAME_C = `P12 ${PC}`;

// 数据准备
await call('/api/erp/products', { sku: PA, name: PNAME_A, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: PB, name: PNAME_B, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: PC, name: PNAME_C, unit: 'PCS', cost: 0.5, price: 1 });

const apiDoc = async (type, partner, sku, qty, price, warehouse = '默认仓') => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse,
    lines: [{ sku, product_name: `P12 ${sku}`, qty, price, unit: 'PCS', amount: qty * price }]
  });
  await call('/api/erp/docs/confirm', {
    id: res.doc.id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
  return res.doc.id;
};
// PA 默认仓库存 10，成本 2；PC 默认仓库存 6，成本 1
await apiDoc('other_in', '', PA, 10, 2);
await apiDoc('other_in', '', PC, 6, 1);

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
const addonRows = async (key) => ((await call(`/api/erp/addon?kind=${key}`)).rows || []);

const pickOpt = async (page, scope, selector, text, optText = text) => {
  await scope.locator(`${selector} .el-select__wrapper`).click();
  await page.waitForTimeout(300);
  await page.keyboard.type(text);
  await page.waitForTimeout(900);
  await page.locator('.el-select-dropdown__item:visible', { hasText: optText }).first().click();
  await page.waitForTimeout(500);
};
const adjDoc = async (id) => (await call(`/api/erp/adjust-docs/${id}`)).doc;
const adjList = async (kind) => (await call(`/api/erp/adjust-docs?kind=${kind}`)).rows || [];
const osSettings = async () => (await call('/api/erp/settings/os')).settings;
const prodOf = async (sku) => ((await call(`/api/erp/products?q=${sku}`)).rows || []).find((r) => r.sku === sku);
const avgCost = async (sku, wh = '默认仓') => {
  const r = ((await call('/api/erp/inventory')).rows || []).find((x) => x.sku === sku && x.warehouse === wh);
  return r ? Number(r.avg_cost) : null;
};
const toastError = (page, re) => page.locator('.el-message--error', { hasText: re }).first().waitFor({ timeout: 4000 }).then(() => true, () => false);
const toastOk = (page) => page.locator('.el-message--success').first().waitFor({ timeout: 4000 }).then(() => true, () => false);
const until = async (fn, ms = 8000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    if (await fn()) return true;
    await new Promise((r) => setTimeout(r, 300));
  }
  return !!(await fn());
};
const saveOs = async (page) => {
  await page.locator('[data-os-save]').click();
  await page.waitForTimeout(900);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // 1. 基础设置 / 单据设置
  {
    await goto(page, '/settings/basic');
    check((await page.locator('.zz-page .el-alert--error').count()) === 0, '基础设置页可打开无错误');
    check(await page.locator('[data-os-page="s_basic"]').isVisible(), '基础设置页根节点存在');
    const tabs = (await page.locator('.el-tabs__item').allTextContents()).map((t) => t.trim());
    check(['档案设置', '通用设置', '行业特性', '公司信息'].every((t) => tabs.includes(t)), '基础设置页签：档案 / 通用 / 行业 / 公司');
    check(!tabs.includes('进销存设置'), '基础设置没有「进销存设置」页签（在单据设置里）');
    check(await page.locator('[data-os-save]').isDisabled(), '没改动时保存按钮禁用');

    const orig = (await osSettings()).basic.archive.dup_name;
    const label = (v) => (v === 'allow' ? '允许' : v === 'allow_prompt' ? '允许并提示' : '不允许');
    const target = orig === 'allow' ? 'deny' : 'allow';
    await page.locator('[data-os-field="basic.archive.dup_name"] .el-radio', { hasText: new RegExp(`^\\s*${label(target)}\\s*$`) }).first().click();
    await page.waitForTimeout(300);
    check((await page.locator('[data-os-save]').innerText()).includes('1 项改动'), '改一项后保存按钮显示「1 项改动」');
    await saveOs(page);
    check((await osSettings()).basic.archive.dup_name === target, `API 回读 dup_name=${target}`);
    await page.locator('[data-os-field="basic.archive.dup_name"] .el-radio', { hasText: new RegExp(`^\\s*${label(orig)}\\s*$`) }).first().click();
    await saveOs(page);
    check((await osSettings()).basic.archive.dup_name === orig, '改回原值后 API 回读恢复');
    check(await page.locator('[data-os-save]').isDisabled(), '保存后没有改动，按钮重新禁用');

    await page.locator('.el-tabs__item', { hasText: '公司信息' }).click();
    await page.waitForTimeout(500);
    const origRemark = (await osSettings()).company.remark;
    await page.locator('[data-os-field="company.remark"] textarea').fill(`P12备注${stamp}`);
    await saveOs(page);
    check((await osSettings()).company.remark === `P12备注${stamp}`, 'API 回读公司备注');
    await page.locator('[data-os-field="company.remark"] textarea').fill(origRemark);
    await saveOs(page);
    check((await osSettings()).company.remark === origRemark, '公司备注恢复');

    await page.locator('.el-tabs__item', { hasText: '通用设置' }).click();
    await page.waitForTimeout(500);
    await pickOpt(page, page, '[data-os-field="basic.general.qty_decimals"]', '3', '3位');
    await saveOs(page);
    check((await osSettings()).basic.general.qty_decimals === 3, 'API 回读 qty_decimals=3（数字类型）');
    await pickOpt(page, page, '[data-os-field="basic.general.qty_decimals"]', '2', '2位');
    await saveOs(page);
    check((await osSettings()).basic.general.qty_decimals === 2, 'qty_decimals 改回 2');

    await goto(page, '/settings/doc');
    check(await page.locator('[data-os-page="s_doc"]').isVisible(), '单据设置页根节点存在');
    const tabs2 = (await page.locator('.el-tabs__item').allTextContents()).map((t) => t.trim());
    check(['进销存设置', '选择商品参数', '横排打印'].every((t) => tabs2.includes(t)), '单据设置页签：进销存 / 选择商品参数 / 横排打印');
    check(!tabs2.includes('档案设置'), '单据设置没有「档案设置」页签');
    check((await page.locator('[data-os-field="basic.psi.allow_below_cost"] .el-radio').count()) === 3, '低于成本价出库有 3 个选项');
    const beforeSwitch = (await osSettings()).basic.psi.bring_last_price;
    await page.locator('[data-os-field="basic.psi.bring_last_price"] .el-switch').click();
    await saveOs(page);
    check((await osSettings()).basic.psi.bring_last_price === !beforeSwitch, '开关取反后 API 回读');
    await page.locator('[data-os-field="basic.psi.bring_last_price"] .el-switch').click();
    await saveOs(page);
    check((await osSettings()).basic.psi.bring_last_price === beforeSwitch, '开关恢复');
  }

  // 2. 调价单
  {
    await goto(page, '/goods/price-adjust');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '调价单列表可打开无错误');
    check(await page.locator('.lfb-add', { hasText: '新增调价单' }).isVisible(), '调价单列表有「新增调价单」');
    const before = (await adjList('price')).length;

    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    let d = dlg(page);
    await d.waitFor();
    await pickOpt(page, d, '[data-adjust-product]', PA);
    check((await d.locator('.adj-cur').innerText()).includes('当前：零售价'), '选商品后显示当前价格');
    await d.locator('[data-adjust-new-price] input').fill('5');
    await d.locator('[data-adjust-new-trade] input').fill('4');
    await d.locator('[data-adjust-save]').click();
    check(await toastOk(page), '保存草稿成功提示');
    const cost0 = Number((await prodOf(PA)).cost);
    const rows = await adjList('price');
    check(rows.length === before + 1, '新增一张调价单');
    const draft = rows.find((r) => r.status === 'draft' && r.doc_no.startsWith('TJD'));
    check(!!draft, '单据是草稿，编号以 TJD 开头');
    const dd = await adjDoc(draft.id);
    const dl = dd.lines.find((l) => l.sku === PA);
    check(dl && dl.new_price === 5 && dl.new_trade === 4 && dl.new_cost === null, '明细：新零售 5、新批发 4、进货价没填 = null');
    check((await prodOf(PA)).price === 1, '草稿不动商品档案价格（仍 1）');
    await d.locator('.el-dialog__footer .el-button', { hasText: '关闭' }).click();
    await page.waitForTimeout(500);

    await page.locator('.lfb-search input').fill(PA);
    await page.waitForTimeout(900);
    check((await rowsOf(page).count()) === 1, '搜索 PA 只有 1 行');
    check((await rowsOf(page).first().innerText()).includes('草稿'), '行状态是草稿');
    await rowsOf(page).first().click();
    await page.waitForTimeout(700);
    d = dlg(page);
    await d.locator('[data-adjust-confirm]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check((await d.innerText()).includes('已确认'), '弹窗状态变「已确认」');
    check((await d.locator('[data-adjust-confirm]').count()) === 0, '已确认后没有「保存并确认」按钮');
    const p2 = await prodOf(PA);
    check(p2.price === 5 && Number(p2.trade_price) === 4 && Number(p2.cost) === cost0, `确认后：零售价 5、批发价 4、没填的进货价不变（${cost0}）`);
    check((await stockOf(PA)) === 10, '调价不动库存（PA 仍 10）');
    const cd = await adjDoc(draft.id);
    check(cd.status === 'confirmed' && cd.lines[0].old_price === 1, '单据已确认，旧零售价记为 1');

    await d.locator('[data-adjust-revert]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    const p3 = await prodOf(PA);
    check(p3.price === 1 && Number(p3.trade_price) === 0, '撤销后价格还原（零售 1、批发 0）');
    check((await adjDoc(draft.id)).status === 'void', '单据变「已作废」');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);

    const n1 = (await adjList('price')).length;
    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    d = dlg(page);
    await d.locator('[data-adjust-save]').click();
    await page.waitForTimeout(500);
    check((await d.locator('[data-adjust-error]').innerText().catch(() => '')).includes('请至少添加一行'), '没选商品保存：提示请至少添加一行');
    await pickOpt(page, d, '[data-adjust-product]', PB);
    await d.locator('[data-adjust-save]').click();
    await page.waitForTimeout(500);
    check((await d.locator('[data-adjust-line-error]').first().innerText().catch(() => '')).includes('至少填一个新价格'), '没填新价格：提示至少填一个');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);
    check((await adjList('price')).length === n1, '校验失败没有新增单据');

    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    d = dlg(page);
    await pickOpt(page, d, '[data-adjust-product]', PB);
    await d.locator('[data-adjust-new-price] input').fill('3');
    await d.locator('[data-adjust-save]').click();
    await page.waitForTimeout(900);
    check((await adjList('price')).length === n1 + 1, '另存一张草稿');
    await d.locator('[data-adjust-delete]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check((await adjList('price')).length === n1, '删除草稿后 API 里消失');
  }

  // 3. 成本调整单
  {
    await goto(page, '/stock/cost-adjust');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '成本调整单列表可打开无错误');
    check(await page.locator('.lfb-add', { hasText: '新增成本调整单' }).isVisible(), '有「新增成本调整单」');
    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    let d = dlg(page);
    await d.waitFor();
    const costArch0 = Number((await prodOf(PA)).cost);
    await pickOpt(page, d, '[data-adjust-stock]', PA, `${PA}`);
    const cur = await d.locator('.adj-cur').innerText();
    check(cur.includes('库存 10') && cur.includes('当前成本 2'), '显示库存 10 / 当前成本 2');
    await d.locator('[data-adjust-new-cost] input').fill('3');
    await page.waitForTimeout(300);
    check((await d.locator('.adj-delta').first().innerText()).includes('+10.00'), '调整金额预估 +10.00');
    await d.locator('[data-adjust-save]').click();
    check(await toastOk(page), '保存草稿成功');
    const draft = (await adjList('cost')).find((r) => r.status === 'draft' && r.doc_no.startsWith('CBTZ'));
    check(!!draft, '草稿单据编号以 CBTZ 开头');
    check((await avgCost(PA)) === 2, '草稿不动库存成本（仍 2）');
    await d.locator('.el-dialog__footer .el-button', { hasText: '关闭' }).click();
    await page.waitForTimeout(500);

    await page.locator('.lfb-search input').fill(PA);
    await page.waitForTimeout(900);
    await rowsOf(page).first().click();
    await page.waitForTimeout(700);
    d = dlg(page);
    await d.locator('[data-adjust-confirm]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check((await avgCost(PA)) === 3, '确认后库存成本 3');
    check((await stockOf(PA)) === 10, '数量不变（10）');
    check(Number((await prodOf(PA)).cost) === costArch0, `商品档案进货价不变（${costArch0}）`);
    const cd = await adjDoc(draft.id);
    check(cd.status === 'confirmed' && cd.lines[0].old_cost === 2 && cd.lines[0].delta_amt === 10, '单据：旧成本 2、调整金额 10');

    await apiDoc('other_in', '', PA, 10, 7);
    check(Math.abs((await avgCost(PA)) - 5) < 0.01, '之后入库 10 个成本 7，加权成本变 5');
    await d.locator('[data-adjust-revert]').click();
    await confirmBox(page);
    check(await toastError(page, /之后又变动过/), '成本之后又变动：撤销被拒，提示「之后又变动过」');
    check(Math.abs((await avgCost(PA)) - 5) < 0.01, '撤销被拒后库存成本没被覆盖（仍 5）');
    check((await adjDoc(draft.id)).status === 'confirmed', '单据仍是已确认');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);

    await page.locator('.lfb-add').click();
    await page.waitForTimeout(600);
    d = dlg(page);
    await pickOpt(page, d, '[data-adjust-stock]', PC, `${PC}`);
    await d.locator('[data-adjust-new-cost] input').fill('1.5');
    await d.locator('[data-adjust-confirm]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check((await avgCost(PC)) === 1.5, 'PC 保存并确认：成本 1.5');
    await d.locator('[data-adjust-revert]').click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check((await avgCost(PC)) === 1, 'PC 没有后续变动，撤销成功：成本回到 1');
    check((await adjList('cost')).some((r) => r.status === 'void'), '撤销后单据为已作废');
    await page.keyboard.press('Escape');
  }

  // 4. 拆装单
  {
    await goto(page, '/assembly/doc');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '拆装单列表可打开无错误');
    check(await page.locator('.lfb-add', { hasText: '新增拆装单' }).isVisible(), '有「新增拆装单」');
    await page.locator('.lfb-add').click();
    await page.waitForURL('**/assembly/doc/new');
    await page.locator('.soe').waitFor();
    const pa0 = await stockOf(PA);
    const pb0 = await stockOf(PB);
    const pickLine = async (i, sku) => {
      await page.locator(`[data-cell="${i}|product"] input`).click();
      await page.waitForTimeout(300);
      await page.locator(`[data-cell="${i}|product"] input`).fill(sku);
      await page.waitForTimeout(900);
      await page.locator('.el-select-dropdown__item:visible', { hasText: sku }).first().click();
      await page.waitForTimeout(500);
    };
    await pickLine(0, PA);
    await page.locator('[data-cell="0|qty"] input').fill('-2');
    await page.locator('[data-cell="0|price"] input').fill('2');
    await page.locator('.soe-linebar .el-button', { hasText: '添加行' }).click();
    await page.waitForTimeout(400);
    await pickLine(1, PB);
    await page.locator('[data-cell="1|qty"] input').fill('4');
    await page.locator('[data-act="allocate-asm"]').click();
    await page.waitForTimeout(600);
    check((await page.locator('[data-cell="1|price"] input').inputValue()).replace(/\.0+$/, '') === '1', '按原料成本分摊：成品单价 1（2×2÷4）');
    await page.locator('input[placeholder="单据备注"]').fill(`P12拆装${stamp}`);
    await clickButton(page, /^\s*保存\s*$/);
    await page.waitForTimeout(900);
    const docs = (await call('/api/erp/docs?type=stock_adjust&limit=500')).rows || [];
    const asm = docs.find((r) => String(r.remark || '').includes(`P12拆装${stamp}`));
    check(!!asm && asm.status === 'draft', '保存后有草稿，备注带用户输入');
    const ad = (await call(`/api/erp/docs/${asm.id}`)).doc;
    check(ad.remark.startsWith('[拆装]'), '后端备注以 [拆装] 标签开头');
    const lPA = ad.lines.find((l) => l.sku === PA);
    const lPB = ad.lines.find((l) => l.sku === PB);
    check(lPA && Number(lPA.qty) === -2 && lPB && Number(lPB.qty) === 4, '明细：PA -2、PB +4');
    check((await stockOf(PA)) === pa0 && (await stockOf(PB)) === pb0, '草稿不动库存');
    check(!(await page.locator('input[placeholder="单据备注"]').inputValue()).includes('[拆装]'), '备注输入框里看不到 [拆装] 标签');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    const asmOk = await until(async () => (await stockOf(PA)) === pa0 - 2 && (await stockOf(PB)) === pb0 + 4);
    if (!asmOk) console.log(`     调试：PA ${pa0} → ${await stockOf(PA)}，PB ${pb0} → ${await stockOf(PB)}`);
    check(asmOk, '审核后原料 -2、成品 +4');
    check(((await call(`/api/erp/docs/${asm.id}`)).doc || {}).status === 'confirmed', '单据已过账');

    await goto(page, '/assembly/doc');
    await page.locator('.lfb-search input').fill(`P12拆装${stamp}`);
    await page.waitForTimeout(900);
    check((await rowsOf(page).count()) === 1, '拆装单列表搜到该单');
    const rt = await rowsOf(page).first().innerText();
    check(rt.includes('已过账') && !rt.includes('[拆装]'), '列表行：已过账，且不显示标签');
    await goto(page, '/stock/adjust');
    await page.locator('.lfb-search input').fill(`P12拆装${stamp}`);
    await page.waitForTimeout(900);
    check((await rowsOf(page).count()) === 1, '库存调整单列表里同样能搜到（本质是库存调整单）');

    await goto(page, '/assembly/doc');
    await page.locator('.lfb-search input').fill(`P12拆装${stamp}`);
    await page.waitForTimeout(900);
    await rowsOf(page).first().click();
    await page.waitForTimeout(900);
    check(page.url().includes(`/assembly/doc/${asm.id}`), '点行进 /assembly/doc/:id');
    await page.locator('.soe-foot .el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check((await stockOf(PA)) === pa0 && (await stockOf(PB)) === pb0, '红冲后库存回到审核前');

    const plain = await call('/api/erp/docs', { type: 'stock_adjust', warehouse: '默认仓', note: `P12普通${stamp}`, lines: [{ sku: PA, product_name: PNAME_A, qty: 1, price: 2, unit: 'PCS', amount: 2 }] });
    await goto(page, `/assembly/doc/${plain.doc.id}`).catch(() => {});
    await page.waitForTimeout(1200);
    check((await page.locator('.el-message--error', { hasText: /不是拆装单/ }).count()) > 0 || (await page.locator('.el-alert--error', { hasText: /不是拆装单/ }).count()) > 0, '普通库存调整单走拆装单路由：提示「不是拆装单」');
    await call('/api/erp/docs/void', { id: plain.doc.id }).catch(() => {});
  }

  // 5. 分量盘点单
  {
    await goto(page, '/stock/batch-check');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '分量盘点单列表可打开无错误');
    check(await page.locator('.lfb-add', { hasText: '新增分量盘点单' }).isVisible(), '有「新增分量盘点单」');
    await page.locator('.lfb-add').click();
    await page.waitForURL('**/stock/batch-check/new');
    await page.locator('.soe').waitFor();
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(300);
    await page.locator('[data-cell="0|product"] input').fill(PC);
    await page.waitForTimeout(900);
    await page.locator('.el-select-dropdown__item:visible', { hasText: PC }).first().click();
    await page.waitForTimeout(700);
    check((await lineRows(page).nth(0).locator('.book').first().innerText()) === '6', '账面数 6');
    await page.locator('[data-cell="0|qty"] input').fill('4');
    await page.waitForTimeout(400);
    check((await lineRows(page).nth(0).locator('.diff').first().innerText()) === '-2', '差异 -2');
    await page.locator('input[placeholder="单据备注"]').fill(`P12分量${stamp}`);
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check((await stockOf(PC)) === 4, '审核后库存 PC=4');
    const bc = ((await call('/api/erp/docs?type=stock_check&limit=500')).rows || []).find((r) => String(r.remark || '').includes(`P12分量${stamp}`));
    check(!!bc && bc.status === 'confirmed' && String(bc.remark).startsWith('[分量盘点]'), '后端单据已过账，备注以 [分量盘点] 开头');

    await goto(page, '/stock/batch-check');
    await page.locator('.lfb-search input').fill(`P12分量${stamp}`);
    await page.waitForTimeout(900);
    check((await rowsOf(page).count()) === 1, '分量盘点单列表搜到');
    const rt = await rowsOf(page).first().innerText();
    check(rt.includes('已过账') && !rt.includes('[分量盘点]'), '行：已过账且不显示标签');
    await goto(page, '/stock/check');
    await page.locator('.lfb-search input').fill(`P12分量${stamp}`);
    await page.waitForTimeout(900);
    check((await rowsOf(page).count()) === 1, '普通盘点单列表里同样能搜到');

    await goto(page, `/stock/batch-check/${bc.id}`);
    await page.locator('.soe').waitFor();
    await page.waitForTimeout(700);
    await page.locator('.soe-foot .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(1000);
    check((await stockOf(PC)) === 6, '删除分量盘点单（反冲）后库存恢复 6');
  }

  // 6. 侧栏入口
  {
    const viaSide = async (group, item, path) => {
      await goto(page, '/stock/check');
      let it = page.locator('.zz-side .el-menu-item:visible', { hasText: new RegExp(`^\\s*${item}\\s*$`) }).first();
      if (!(await it.count())) {
        await page.locator('.zz-side .el-sub-menu__title', { hasText: new RegExp(`^\\s*${group}\\s*$`) }).first().click();
        await page.waitForTimeout(600);
        it = page.locator('.zz-side .el-menu-item:visible', { hasText: new RegExp(`^\\s*${item}\\s*$`) }).first();
      }
      await it.scrollIntoViewIfNeeded();
      await it.click();
      await page.waitForTimeout(1200);
      check(page.url().endsWith(path), `侧栏「${item}」进 ${path}`);
      check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, `「${item}」没有旧版 iframe`);
    };
    await viaSide('商品', '调价单', '/goods/price-adjust');
    await viaSide('库存', '成本调整单', '/stock/cost-adjust');
    await viaSide('库存', '分量盘点单', '/stock/batch-check');
    await viaSide('组装', '拆装单', '/assembly/doc');
    await viaSide('设置', '基础设置', '/settings/basic');
    await viaSide('设置', '单据设置', '/settings/doc');
  }

  check(logs.length === 0, `桌面端 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844, touch: true });
  const narrowPaths = ['/goods/price-adjust', '/stock/cost-adjust', '/assembly/doc', '/stock/batch-check'];
  for (const path of narrowPaths) {
    await goto(page, path);
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `${path} 窄屏默认表格`);
    const h = await page.locator('.lfb').first().evaluate((el) => el.getBoundingClientRect().height);
    check(h < 70, `${path} 筛选条一行（高 ${Math.round(h)}）`);
    await page.locator('.lfb-adv').click();
    await page.waitForTimeout(600);
    check(await page.locator('.lfb-adv-drawer .lfb-adv-body').isVisible(), `${path} 高级查询抽屉打开`);
    if (path.includes('adjust')) check((await page.locator('.lfb-adv-drawer .lfb-adv-body').innerText()).includes('状态'), `${path} 抽屉里有「状态」`);
    await page.keyboard.press('Escape');
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    await page.screenshot({ path: `${out}/b12a-${path.split('/').pop()}-narrow.png` });
  }
  for (const path of ['/settings/basic', '/settings/doc']) {
    await goto(page, path);
    const [sw, iw] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    check(sw <= iw, `${path} 窄屏无横向溢出`);
    check(await page.locator('[data-os-save]').isVisible(), `${path} 保存按钮可见`);
    await page.screenshot({ path: `${out}/b12a-${path.split('/').pop()}-narrow.png` });
  }
  await goto(page, '/goods/price-adjust');
  await page.locator('.lfb-add').click();
  await page.waitForTimeout(700);
  check((await page.locator('.el-dialog.is-fullscreen:visible').count()) === 1, '调价单窄屏弹窗全屏');
  await page.screenshot({ path: `${out}/b12a-price-adjust-dialog-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed}`);
process.exit(failed === 0 ? 0 : 1);
