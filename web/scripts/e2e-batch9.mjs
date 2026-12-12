// 第九批（库存操作页 + 档案扩展 + 设置 + 价格跟踪隐藏）e2e：其他入库/出库、库存调整、退换货率设置、价格跟踪隐藏、通用扩展档案10页、窄屏兼容；只写一次性库。
// 前置：后端（一次性数据目录 + seed-demo.mjs）与新版前端已在跑。
// 用法：node scripts/e2e-batch9.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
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
const SKU_A = `P9A-${stamp}`;
const SKU_B = `P9B-${stamp}`;
const SKU_C = `P9C-${stamp}`;
const SKU_D = `P9D-${stamp}`;
const SKU_E = `P9E-${stamp}`;
const PNAME_A = `P9 ${SKU_A}`;
const PNAME_B = `P9 ${SKU_B}`;
const PNAME_C = `P9 ${SKU_C}`;
const PNAME_D = `P9 ${SKU_D}`;
const PNAME_E = `P9 ${SKU_E}`;
const SUPPLIER = `P9供应商${stamp}`;

// 数据准备
await call('/api/erp/products', { sku: SKU_A, name: PNAME_A, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_B, name: PNAME_B, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_C, name: PNAME_C, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_D, name: PNAME_D, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/products', { sku: SKU_E, name: PNAME_E, unit: 'PCS', cost: 0.5, price: 1 });
await call('/api/erp/partners', { name: SUPPLIER, kind: 'supplier' });

const stockOf = async (sku) => {
  const res = await call('/api/erp/inventory');
  const rows = res.rows || [];
  const row = rows.find(r => r.warehouse === '默认仓' && r.sku === sku);
  return row ? Number(row.stock_qty) : 0;
};

const apiDoc = async (type, partner, sku, qty, price) => {
  const res = await call('/api/erp/docs', {
    type,
    partner,
    warehouse: '默认仓',
    lines: [{ sku, product_name: 'P9 ' + sku, qty, price, unit: 'PCS', amount: qty * price }]
  });
  await call('/api/erp/docs/confirm', {
    id: res.doc.id,
    force_negative_stock: true,
    force_zero_amount: true,
    force_below_cost: true
  });
  return res.doc.id;
};

// 预置库存
await apiDoc('other_in', '', SKU_B, 50, 0.5);
await apiDoc('other_in', '', SKU_C, 30, 0.5);
await apiDoc('inbound', SUPPLIER, SKU_D, 10, 0.5);
await apiDoc('inbound', SUPPLIER, SKU_E, 10, 0.5);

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
  await page.locator('.el-message-box__btns .el-button--primary').click();
  await page.waitForTimeout(900);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // 1. 其他入库单新建
  {
    await goto(page, '/stock/other-in');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他入库单列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增其他入库单' }).click();
    await page.waitForTimeout(600);
    check(page.url().includes('/stock/other-in/new'), '点击新增进入 /stock/other-in/new');
    const soe = page.locator('.soe');
    await soe.waitFor();
    check((await soe.innerText()).includes('仓库'), '其他入库单开单页含「仓库」');
    check((await soe.innerText()).includes('单价'), '其他入库单开单页含「单价」');
    check(!(await soe.innerText()).includes('客户'), '其他入库单开单页不含「客户」');
    check(!(await soe.innerText()).includes('供应商'), '其他入库单开单页不含「供应商」');

    // 选商品 A
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_A);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_A }).first().click();
    await page.waitForTimeout(600);
    // 数量
    await page.locator('[data-cell="0|qty"] input').fill('40');
    // 单价
    await page.locator('[data-cell="0|price"] input').fill('0.8');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(800);

    // 断言单
    const docs = (await call('/api/erp/docs?type=other_in&limit=200')).rows || [];
    const newDoc = docs.find(r => r.product_hint.includes(SKU_A) && r.status === 'confirmed');
    check(!!newDoc && Number(newDoc.total_qty) === 40, '其他入库单保存并审核成功，total_qty=40');
    check(await stockOf(SKU_A) === 40, `库存 A: ${await stockOf(SKU_A)} → 40`);

    // 回列表页，点该行进详情
    await goto(page, '/stock/other-in');
    const row = () => page.locator('.so-table .el-table__row', { hasText: '已过账' }).first();
    check((await row().count()) >= 1, '入库单出现且已过账');
    await row().click();
    await page.waitForTimeout(600);
    check(page.url().includes('/stock/other-in/'), '进入详情页');
    const footBtns = await page.locator('.soe-foot .el-button').allTextContents();
    check(footBtns.includes('红冲'), '已过账入库单详情页有「红冲」按钮');
    check(!footBtns.includes('删除'), '已过账入库单详情页无「删除」按钮');
    check(!footBtns.includes('弃审'), '已过账入库单详情页无「弃审」');
    await page.locator('.soe-foot .el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(800);
    check(await stockOf(SKU_A) === 0, '红冲后库存 A 恢复 0');
    await page.screenshot({ path: `${out}/b9-other-in-redo-wide.png` });
  }

  // 2. 其他出库单新建
  {
    await goto(page, '/stock/other-out');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '其他出库单列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增其他出库单' }).click();
    await page.waitForTimeout(600);
    check(page.url().includes('/stock/other-out/new'), '点击新增进入 /stock/other-out/new');
    const soe = page.locator('.soe');
    await soe.waitFor();
    check((await soe.innerText()).includes('仓库'), '其他出库单开单页含「仓库」');
    check(!(await soe.innerText()).includes('单价'), '其他出库单开单页不含「单价」');

    // 第一张：选 B 数量 20，保存并审核
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_B);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_B }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('20');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(800);

    const docs1 = (await call('/api/erp/docs?type=other_out&limit=200')).rows || [];
    const doc1 = docs1.find(r => r.product_hint.includes(SKU_B) && r.status === 'confirmed');
    check(!!doc1, '其他出库单1保存并审核成功');
    check(await stockOf(SKU_B) === 30, `库存 B: ${await stockOf(SKU_B)} → 30`);

    // 第二张：选 B 数量 5，只保存（草稿）
    await goto(page, '/stock/other-out');
    await page.locator('.lfb-add', { hasText: '新增其他出库单' }).click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_B);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_B }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('5');
    await clickButton(page, '保存');
    await page.waitForTimeout(800);

    const docs2 = (await call('/api/erp/docs?type=other_out&limit=200')).rows || [];
    const draftDoc = docs2.find(r => r.product_hint.includes(SKU_B) && r.status === 'draft');
    check(!!draftDoc, '其他出库单2保存为草稿');
    check(await stockOf(SKU_B) === 30, '草稿单不扣库存，B 库存仍为 30');

    // 审核草稿单
    await goto(page, '/stock/other-out');
    const draftRow = () => page.locator('.so-table .el-table__row', { hasText: '草稿' }).first();
    check((await draftRow().count()) >= 1, '出现草稿单');
    const draftId = draftDoc.id;
    await goto(page, `/stock/other-out/${draftId}`);
    await page.locator('.el-button:visible', { hasText: /审核/ }).first().click();
    await confirmBox(page);
    await page.waitForTimeout(800);
    check(await stockOf(SKU_B) === 25, `库存 B: ${await stockOf(SKU_B)} → 25`);
    await page.screenshot({ path: `${out}/b9-other-out-draft-wide.png` });
  }

  // 3. 库存调整单新建
  {
    await goto(page, '/stock/adjust');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '库存调整单列表可打开无错误');
    await page.locator('.lfb-add', { hasText: '新增库存调整单' }).click();
    await page.waitForTimeout(600);
    check(page.url().includes('/stock/adjust/new'), '点击新增进入 /stock/adjust/new');
    const soe = page.locator('.soe');
    await soe.waitFor();
    check((await soe.innerText()).includes('仓库'), '库存调整单开单页含「仓库」');
    check(!(await soe.innerText()).includes('客户'), '库存调整单开单页不含「客户」');

    // 第一张：选 C 数量 -5，保存并审核
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_C);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('-5');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(800);

    const docs1 = (await call('/api/erp/docs?type=stock_adjust&limit=200')).rows || [];
    const adj1 = docs1.find(r => r.product_hint.includes(SKU_C) && r.status === 'confirmed');
    check(!!adj1 && Number(adj1.total_qty) === -5, '库存调整单1保存并审核成功，total_qty=-5');
    check(await stockOf(SKU_C) === 25, `库存 C: ${await stockOf(SKU_C)} → 25`);

    // 第二张：选 C 数量 8，保存并审核
    await goto(page, '/stock/adjust');
    await page.locator('.lfb-add', { hasText: '新增库存调整单' }).click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_C);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('8');
    await clickButton(page, '保存并审核');
    await confirmBox(page);
    await page.waitForTimeout(800);
    check(await stockOf(SKU_C) === 33, `库存 C: ${await stockOf(SKU_C)} → 33`);

    // 第三张：只选商品、数量不填，保存 → 报错
    await goto(page, '/stock/adjust');
    await page.locator('.lfb-add', { hasText: '新增库存调整单' }).click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|product"] input').click();
    await page.waitForTimeout(400);
    await page.locator('[data-cell="0|product"] input').fill(SKU_C);
    await page.waitForTimeout(700);
    await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
    await page.waitForTimeout(600);
    await page.locator('[data-cell="0|qty"] input').fill('');
    await clickButton(page, '保存');
    await page.waitForTimeout(400);
    check(await page.locator('.el-message--error').isVisible() || await page.locator('.el-form-item__error').first().isVisible(), '数量为空保存报错');

    // 回第一张详情页，红冲
    const adj1Id = adj1.id;
    await goto(page, `/stock/adjust/${adj1Id}`);
    await page.locator('.soe-foot .el-button', { hasText: '红冲' }).click();
    await confirmBox(page);
    await page.waitForTimeout(800);
    check(await stockOf(SKU_C) === 38, `库存 C: ${await stockOf(SKU_C)} → 38（25+8+5）`);
    await page.screenshot({ path: `${out}/b9-adjust-redo-wide.png` });
  }

  // 4. 退换货率设置
  {
    const origRes = (await call('/api/erp/settings/return_rate')).settings || {};
    const orig = {
      default_rate: origRes.default_rate ?? 0,
      warn_rate: origRes.warn_rate ?? 0,
      note: origRes.note ?? ''
    };

    await goto(page, '/sales/return-rate');
    check((await page.locator('.zz-page-title').innerText()).includes('退换货率设置'), '页面标题含「退换货率设置」');

    // 检查初始值
    const defaultRateInput = page.locator('.el-form-item', { hasText: /默认退换货率/ }).first().locator('input').first();
    const warnRateInput = page.locator('.el-form-item', { hasText: /预警阈值/ }).first().locator('input').first();
    const noteInput = page.locator('.el-form-item', { hasText: /备注/ }).first().locator('textarea').first();
    check(Number(await defaultRateInput.inputValue()) === Number(orig.default_rate), '默认退换货率初始值匹配');
    check(Number(await warnRateInput.inputValue()) === Number(orig.warn_rate), '预警阈值初始值匹配');
    check(await noteInput.inputValue() === orig.note, '备注初始值匹配');

    // 检查保存按钮初始禁用
    const saveBtn = page.locator('.el-button:visible', { hasText: '保存' }).first();
    check(await saveBtn.getAttribute('disabled') !== null, '保存按钮初始禁用');

    // 填值
    await defaultRateInput.fill('3.5');
    await warnRateInput.fill('12.25');
    await noteInput.fill(`P9-${stamp}`);
    await page.waitForTimeout(400);

    // 检查保存按钮启用
    check(await saveBtn.getAttribute('disabled') === null, '保存按钮已启用');

    // 保存
    await clickButton(page, '保存');
    await page.waitForTimeout(800);
    check(await page.locator('.el-message--success').isVisible(), '保存成功提示');

    // API 回读
    const afterSet = (await call('/api/erp/settings/return_rate')).settings || {};
    check(afterSet.default_rate === 3.5, 'API default_rate=3.5');
    check(afterSet.warn_rate === 12.25, 'API warn_rate=12.25');
    check(afterSet.note === `P9-${stamp}`, `API note=P9-${stamp}`);

    // 刷新页面验证持久化
    await goto(page, '/sales/return-rate');
    check(Number(await defaultRateInput.inputValue()) === 3.5, '刷新后默认退换货率仍为 3.5');
    check(Number(await warnRateInput.inputValue()) === 12.25, '刷新后预警阈值仍为 12.25');
    check(await noteInput.inputValue() === `P9-${stamp}`, `刷新后备注仍为 P9-${stamp}`);

    // 恢复设置
    await call('/api/erp/settings/return_rate', {
      default_rate: orig.default_rate,
      warn_rate: orig.warn_rate,
      note: orig.note
    });
    await page.screenshot({ path: `${out}/b9-return-rate-wide.png` });
  }

  // 5. 价格跟踪隐藏
  {
    await goto(page, '/reports/price-track');
    const searchInput = page.locator('.lfb-search input').first();
    await searchInput.fill(SUPPLIER);
    await page.waitForTimeout(1000);
    const rows = page.locator('.so-table .el-table__row');
    check(await rows.count() === 2, '供应商搜索后恰有 2 行（D、E）');

    // 勾选 D
    await searchInput.fill(SKU_D);
    await page.waitForTimeout(800);
    const dRow = page.locator('.so-table .el-table__row').first();
    await dRow.locator('.el-checkbox__input').click();
    await page.waitForTimeout(400);
    const hideBtn = page.locator('.el-button:visible', { hasText: '隐藏所选' }).first();
    check(await hideBtn.isVisible(), '出现「隐藏所选」按钮');
    await hideBtn.click();
    await confirmBox(page);
    await page.waitForTimeout(800);
    check(await page.locator('.el-message--success').isVisible(), '隐藏成功提示');

    // 清空搜索，只搜 E
    await searchInput.fill('');
    await page.waitForTimeout(400);
    await searchInput.fill(SUPPLIER);
    await page.waitForTimeout(800);
    const rows2 = page.locator('.so-table .el-table__row');
    check(await rows2.count() === 1, '供应商搜索后只剩 1 行（E）');

    // API 回读
    const ptRes = await call('/api/erp/price-track?side=buy&page_size=200');
    const ptRows = ptRes.rows || [];
    check(!ptRows.some(r => r.sku === SKU_D), 'API 中无 SKU D 的价格跟踪记录');
    check(ptRows.some(r => r.sku === SKU_E), 'API 中仍有 SKU E 的价格跟踪记录');

    // 单据未动
    const docD = (await call('/api/erp/docs?type=inbound&limit=200')).rows.find(r => r.product_hint.includes(SKU_D));
    check(docD && docD.status === 'confirmed', 'D 的进货单仍为 confirmed');
    check(await stockOf(SKU_D) === 10, 'D 库存仍为 10');
    await page.screenshot({ path: `${out}/b9-price-track-hide-wide.png` });
  }

  // 6. 通用扩展档案 10 页：新增 / 编辑 / 删除都用 GET /api/erp/addon?kind= 回读落库
  const addonRows = async (key) => ((await call(`/api/erp/addon?kind=${key}`)).rows || []);
  const SKU_A_ADDON = SKU_A;
  const archives = [
    { path: '/goods/combo', key: 'goods_combo', addText: '新增套餐', fields: [['套餐名称', 'MARK'], ['零售价(元)', '12.5']], pick: (r, m) => r.name === m && Number(r.price) === 12.5, dup: true },
    { path: '/goods/barcode-map', key: 'barcode_map', addText: '新增对照', fields: [['条码', 'MARK'], ['品名', `对照品${stamp}`]], pick: (r, m) => r.barcode === m && r.name === `对照品${stamp}` },
    { path: '/goods/barcode-plan', key: 'barcode_plan', addText: '新增方案', fields: [['方案名', 'MARK'], ['规则', 'sku']], pick: (r, m) => r.name === m && r.rule === 'sku', dup: true },
    { path: '/goods/agree', key: 'goods_agree', addText: '新增协议价', fields: [['客户名称', 'MARK'], ['商品名称', `协议品${stamp}`], ['统一协议价(元)', '9.9']], pick: (r, m) => r.partner === m && r.name === `协议品${stamp}` && Number(r.price) === 9.9 },
    { path: '/members/levels', key: 'member_levels', addText: '新增会员等级', fields: [['会员等级', 'MARK'], ['统一折扣%', '88']], pick: (r, m) => r.name === m && String(r.discount) === '88', dup: true },
    { path: '/settings/devices', key: 's_device', addText: '新增设备', fields: [['设备名', 'MARK'], ['序列号', `SN${stamp}`]], pick: (r, m) => r.name === m && r.sn === `SN${stamp}`, dup: true },
    { path: '/settings/fields', key: 's_fields', addText: '新增字段', fields: [['对象(商品/客户/单据)', '商品'], ['字段名', 'MARK']], pick: (r, m) => r.field === m && r.entity === '商品' },
    { path: '/sms/templates', key: 'sms_tpl', addText: '新增模板', fields: [['模板名', 'MARK'], ['正文', `您好${stamp}`]], pick: (r, m) => r.name === m && r.content === `您好${stamp}`, dup: true },
    { path: '/sms/signs', key: 'sms_sign', addText: '新增签名', fields: [['签名', 'MARK']], pick: (r, m) => r.sign === m },
  ];
  const fillForm = async (page, fields, mark) => {
    for (const [label, val] of fields) {
      await dlg(page).locator('.el-form-item', { hasText: label }).first().locator('input, textarea').first().fill(val === 'MARK' ? mark : val);
    }
  };

  // 条码管理：商品档案条码（只读行）+ 手工条码合并（第十一批起可手工新增，详见 e2e-batch11）
  {
    const BC = `69${stamp}0001`;
    const SKU_F = `P9F-${stamp}`;
    await call('/api/erp/products', { sku: SKU_F, name: `P9 ${SKU_F}`, unit: 'PCS', cost: 0.5, price: 1, barcode: BC });
    await goto(page, '/goods/barcode');
    check((await page.locator('.so-table .el-alert--error').count()) === 0, '/goods/barcode 列表无错误');
    check((await page.locator('.lfb-add').count()) === 1, '条码管理有新增按钮（手工条码）');
    await page.locator('.lfb-search input').fill(SKU_F);
    await page.waitForTimeout(800);
    check((await page.locator('.so-table').innerText()).includes(BC), '条码管理列出商品档案里的条码');
    const bcRow = (await addonRows('barcode_mgr')).find((r) => r.sku === SKU_F);
    check(!!bcRow && bcRow.barcode === BC, '条码管理 API 里条码与商品一致');
    check((await page.locator('.so-table .el-table__row .col-ops .el-button', { hasText: /删除|编辑/ }).count()) === 0, '商品档案来的条码行是只读的：没有编辑 / 删除');
  }

  for (const { path, key, addText, fields, pick, dup } of archives) {
    const mark = `P9${key}${stamp}`;
    await goto(page, path);
    check((await page.locator('.so-table .el-alert--error').count()) === 0, `${path} 列表无错误`);

    // 新增
    await page.locator('.lfb-add', { hasText: addText }).click();
    await dlg(page).waitFor();
    await fillForm(page, fields, mark);
    await dlg(page).locator('.el-button--primary').click();
    await page.waitForTimeout(900);
    await page.locator('.lfb-search input').fill(mark);
    await page.waitForTimeout(700);
    check((await page.locator('.so-table').innerText()).includes(mark), `${path} 新增后列表出现 ${mark}`);
    const row = (await addonRows(key)).find((r) => pick(r, mark));
    check(!!row, `${path} 新增已落库（字段值与填的一致）`);

    // 同名拦截（只对按名称唯一的页）
    if (dup) {
      await page.locator('.lfb-add', { hasText: addText }).click();
      await dlg(page).waitFor();
      await fillForm(page, fields, mark);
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
    await page.waitForTimeout(900);
    const edited = (await addonRows(key)).find((r) => pick(r, mark));
    check(edited && edited.note === `edited-${stamp}` && (!row || edited.id === row.id), `${path} 编辑备注已落库（同一行 id 不变）`);

    // 删除
    await page.locator('.so-table .el-table__row', { hasText: mark }).first().locator('.col-ops .el-button', { hasText: '删除' }).click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check(!(await addonRows(key)).some((r) => pick(r, mark)), `${path} 删除已落库`);
    if (key === 'goods_combo') await page.screenshot({ path: `${out}/b9-combo-wide.png` });
  }

  // 7. 侧栏「+」直达新建页（不再进旧版内嵌）
  {
    await goto(page, '/stock/other-in');
    const plusBtn = page.locator('.zz-menu-plus[aria-label="新增其他入库单"]').first();
    await plusBtn.scrollIntoViewIfNeeded();
    check(await plusBtn.isVisible(), '侧栏「其他入库单」右侧有「+」');
    await plusBtn.click();
    await page.waitForTimeout(900);
    check(page.url().includes('/stock/other-in/new'), '点「+」进入 /stock/other-in/new');
    check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '「+」后没有旧版 iframe');
    await page.screenshot({ path: `${out}/b9-side-plus-wide.png` });
  }

  // 检查 logs
  check(logs.length === 0, '桌面端无 console error');
  ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844, touch: true });

  // 1. 入库/出库/调整单窄屏打开
  for (const path of ['/stock/other-in/new', '/stock/other-out/new', '/stock/adjust/new']) {
    await goto(page, path);
    check(await page.locator('.soe').isVisible(), `${path} 窄屏可打开`);
  }

  // 2. 调整单数量步进按钮测试
  await goto(page, '/stock/adjust/new');
  await page.locator('[data-cell="0|product"] input').click();
  await page.waitForTimeout(400);
  await page.locator('[data-cell="0|product"] input').fill(SKU_C);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: SKU_C }).first().click();
  await page.waitForTimeout(600);
  const minusBtn = page.locator('.stp-btn').first();
  const qtyInput = page.locator('[data-cell="0|qty"] input').first();
  for (let i = 0; i < 3; i++) {
    await minusBtn.click();
    await page.waitForTimeout(300);
  }
  check(Number(await qtyInput.inputValue()) < 0, `数量「−」步进可减到负数：${await qtyInput.inputValue()}`);
  check(await minusBtn.getAttribute('disabled') === null, '负数时「−」按钮不禁用');

  // 3. 高级查询抽屉测试
  for (const path of ['/goods/combo', '/goods/agree', '/settings/fields', '/sms/templates']) {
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
  const narrowPaths = ['/stock/other-in/new', '/stock/other-out/new', '/stock/adjust/new', '/sales/return-rate'];
  for (const path of narrowPaths) {
    await goto(page, path);
    const name = path.split('/').pop();
    await page.screenshot({ path: `${out}/b9-${name}-narrow.png` });
  }

  // 检查 logs
  check(logs.length === 0, '窄屏无 console error');
  ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed} tests`);
