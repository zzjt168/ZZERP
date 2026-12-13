// 第十三批（高危四页：成本重算 / 结存 / 数据备份还原 / 系统初始化 + 概况）e2e。
// 这份脚本会真的执行「还原」和「系统初始化」——只能对一次性数据目录跑（单据超过 5000 张的后端会被拒绝）。
// 为不影响其他批次的回归数据，给它单独起一对「后端 + vite」（数据目录 /tmp/zz-b13-data2），不要和全套回归共用库。
// 用法：node scripts/e2e-batch13.mjs <前端> <后端>   例：http://127.0.0.1:5231 http://127.0.0.1:18914
// 登录：老板（登录名「委外审计」= 张正博，erp.operators，能备份还原 / 初始化）、陈犇（CEO，无 erp.operators，用来验证「仅老板」）。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5231';
const api = process.argv[3] || 'http://127.0.0.1:18914';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const loginAs = async (user) => {
  const j = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: '' }) })).json();
  if (!j.token) throw new Error(`登录 ${user} 失败：` + JSON.stringify(j));
  return j;
};
const owner = await loginAs('委外审计');
const ceo = await loginAs('陈犇');
const callAs = (tok) => async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': tok }, body: body ? JSON.stringify(body) : undefined })).json();
const call = callAs(owner.token);
const callCeo = callAs(ceo.token);

{
  const st = await call('/api/erp/system/init-status');
  if (!st.ok) throw new Error('init-status 失败：' + JSON.stringify(st));
  if (Number(st.counts.documents) > 5000) throw new Error(`后端账套有 ${st.counts.documents} 张单据，看起来不是一次性库，拒绝运行`);
}

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const stamp = Date.now().toString().slice(-6);
const PA = `P13A-${stamp}`;
const PB = `P13B-${stamp}`;

await call('/api/erp/products', { sku: PA, name: `P13 ${PA}`, unit: 'PCS', cost: 1, price: 9 });
await call('/api/erp/partners', { kind: 'supplier', name: `P13供应商${stamp}` });
const mkDoc = async (type, partner, sku, qty, price) => {
  const res = await call('/api/erp/docs', { type, partner, warehouse: '默认仓', lines: [{ sku, product_name: `P13 ${sku}`, qty, price, unit: 'PCS', amount: qty * price }] });
  if (!res.ok) throw new Error('建单失败 ' + JSON.stringify(res));
  const c = await call('/api/erp/docs/confirm', { id: res.doc.id, force_negative_stock: true, force_zero_amount: true, force_below_cost: true });
  if (!c.ok) throw new Error('过账失败 ' + JSON.stringify(c));
  return res.doc.id;
};
await mkDoc('inbound', `P13供应商${stamp}`, PA, 10, 4);
// 进货过账会按移动平均把成本改成 4；再补一张「其他入库 10 @ 1」（不计入成本重算口径）把移动平均拉到 2.5，制造「重算前后不同」：2.5 → 4
await mkDoc('other_in', '', PA, 10, 1);
const prodOf = async (sku) => ((await call(`/api/erp/products?q=${encodeURIComponent(sku)}`)).rows || []).find((r) => r.sku === sku);
const costOf = async (sku) => Number((await prodOf(sku))?.cost);
const backups = async () => (await call('/api/erp/system/backups')).rows || [];
const initStatus = async () => await call('/api/erp/system/init-status');

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
async function open(viewport, { touch = false, as = owner } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter') || k.startsWith('zz:table:')).forEach((k) => localStorage.removeItem(k));
  }, [as.token, as.user]);
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => m.type() === 'error' && !/Optimize Dep|dynamically imported/.test(m.text()) && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  return { ctx, page, logs };
}
const goto = async (page, path, sel) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  try {
    await page.locator(sel).first().waitFor({ timeout: 15000 });
  } catch (e) {
    console.log(`DEBUG goto ${path} 失败：url=${page.url()} body=${(await page.locator('body').innerText().catch(() => '')).replace(/\s+/g, ' ').slice(0, 200)}`);
    await page.screenshot({ path: `${out}/b13-goto-fail.png` }).catch(() => {});
    throw e;
  }
  await page.waitForTimeout(700);
};
const until = async (fn, ms = 8000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    if (await fn()) return true;
    await new Promise((r) => setTimeout(r, 250));
  }
  return !!(await fn());
};
const toastOk = (page) => page.locator('.el-message--success').first().waitFor({ timeout: 6000 }).then(() => true, () => false);
const dlgRoot = (page) => page.locator('.zz-danger-dlg:visible').first();
const submitBtn = (page) => dlgRoot(page).locator('[data-danger-submit]');
const wordInput = (page) => dlgRoot(page).locator('input[data-danger-word], [data-danger-word] input').first();
const extraInput = (page) => dlgRoot(page).locator('input[data-danger-extra], [data-danger-extra] input').first();
const ackBox = (page, i) => dlgRoot(page).locator('.dc-ack').nth(i);
const rowsOf = (page) => page.locator('.zz-applist .el-table__body tr.el-table__row');
const overflow = (page) => page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
const h = async (loc) => (await loc.boundingBox()).height;

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 概况
  await goto(page, '/overview', '[data-overview]');
  check((await page.locator('[data-ov-kpis] .ov-kpi').count()) === 4, '概况：收入 / 成本 / 费用 / 利润 4 张 KPI 卡');
  check((await page.locator('[data-ov-period] .ov-chip').count()) === 7, '概况：7 个统计周期');
  const ovReq = page.waitForRequest((r) => r.url().includes('/api/erp/overview') && r.url().includes('period=year'));
  await page.locator('[data-ov-period] [data-p="year"]').click();
  await ovReq.then(() => check(true, '概况：切「本年」重新取数 period=year'), () => check(false, '概况：切「本年」重新取数'));
  check((await page.locator('[data-kpi="profit"] .lab').innerText()).includes('本年'), '概况：KPI 标签随周期变成「本年…」');
  await page.locator('[data-ov-metric] [data-m="revenue"]').click();
  check(await page.locator('[data-ov-metric] [data-m="revenue"].on').isVisible(), '概况：趋势指标可切换');
  await page.locator('[data-ov-arap] [data-side="ap"]').click();
  check((await page.locator('[data-ov-arap] .ov-sec-h b').innerText()).includes('应付合计'), '概况：应收 / 应付排行可切换');
  check((await page.locator('iframe').count()) === 0, '概况：没有 iframe');

  // —— 成本重算
  await goto(page, '/stock/cost-recalc', '[data-cost-recalc]');
  check((await page.locator('iframe').count()) === 0, '成本重算：没有 iframe（Vue 页）');
  check(Number(await page.locator('[data-cr-changed]').innerText()) >= 1, '成本重算：预览显示有商品成本会变化');
  check((await rowsOf(page).filter({ hasText: PA }).count()) === 1, '成本重算：预览表里有测试商品');
  const rowTxt = await rowsOf(page).filter({ hasText: PA }).first().innerText();
  check(/2\.5/.test(rowTxt) && /\b4\b/.test(rowTxt), `成本重算：预览行 原成本 2.5 → 新成本 4（${rowTxt.replace(/\s+/g, ' ').slice(0, 60)}）`);
  const before = (await backups()).length;
  check((await costOf(PA)) === 2.5, '成本重算：预览阶段商品成本仍是 2.5（没有写数据）');
  await page.locator('[data-cr-run]').click();
  await dlgRoot(page).waitFor();
  check(await submitBtn(page).isDisabled(), '成本重算：弹窗一打开「执行重算」不可点');
  await ackBox(page, 0).click();
  check(await submitBtn(page).isDisabled(), '成本重算：只勾选、没输确认词仍不可点');
  await wordInput(page).fill('确认');
  check(await submitBtn(page).isDisabled(), '成本重算：确认词不完整仍不可点');
  await wordInput(page).fill('确认重算');
  check(!(await submitBtn(page).isDisabled()), '成本重算：勾选 + 输入「确认重算」后可点');
  await wordInput(page).press('Enter');
  await page.waitForTimeout(600);
  check((await costOf(PA)) === 2.5 && (await dlgRoot(page).count()) === 1, '成本重算：在确认词框按 Enter 不会提交');
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.waitForTimeout(600);
  check((await costOf(PA)) === 2.5 && (await backups()).length === before, '成本重算：取消后成本不变、没有多出备份点');
  await page.locator('[data-cr-run]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await wordInput(page).fill('确认重算');
  await submitBtn(page).click();
  check(await toastOk(page), '成本重算：执行后提示成功');
  check(await until(async () => (await costOf(PA)) === 4), '成本重算：落库 成本 2.5 → 4（进货加权平均）');
  const bk1 = (await backups()).find((b) => b.kind === 'pre_cost_recalc');
  check(!!bk1 && bk1.counts.products >= 1, `成本重算：自动留了「成本重算前」备份点 ${bk1 ? bk1.id : ''}`);
  check(!!bk1 && (await page.locator('[data-cr-result]').innerText()).includes(bk1.id), '成本重算：结果提示里写了备份点编号和撤回方法');
  check(await until(async () => Number(await page.locator('[data-cr-changed]').innerText()) === 0), '成本重算：重算后再预览「会变化」为 0');
  check(await page.locator('[data-cr-run]').isDisabled(), '成本重算：没有变化时「执行重算」置灰');

  // —— 结存
  await goto(page, '/stock/closing', '[data-closing]');
  check((await page.locator('iframe').count()) === 0, '结存：没有 iframe（Vue 页）');
  const pv = await page.locator('[data-cl-preview]').innerText();
  check(/[1-9]\d* 行/.test(pv), `结存：当前账面预览有库存行（${pv.replace(/\s+/g, ' ')}）`);
  check((await page.locator('[data-cl-latest]').innerText()).includes('还没有结存'), '结存：还没生成过时提示「还没有结存」');
  check((await call('/api/erp/stock/closing')).history.length === 0, '结存：打开 / 预览不会产生快照（接口 GET 只读）');
  await page.locator('[data-cl-run]').click();
  await dlgRoot(page).waitFor();
  check(await submitBtn(page).isDisabled(), '结存：弹窗里不勾选风险提示不可提交');
  await ackBox(page, 0).click();
  check(!(await submitBtn(page).isDisabled()), '结存：勾选后可提交');
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.waitForTimeout(500);
  check((await call('/api/erp/stock/closing')).history.length === 0, '结存：取消后没有生成快照');
  await page.locator('[data-cl-run]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await submitBtn(page).click();
  check(await toastOk(page), '结存：生成后提示成功');
  check(await until(async () => (await call('/api/erp/stock/closing')).history.length === 1), '结存：后端历史有 1 条');
  check(await until(async () => (await rowsOf(page).filter({ hasText: PA }).count()) === 1), '结存：最近一次明细表里有测试商品');
  check((await page.locator('[data-cl-result]').count()) === 1, '结存：页面显示「已保存」结果');
  await page.locator('.lfb-search input').fill('不存在的货号zzz');
  await page.waitForTimeout(700);
  check((await rowsOf(page).count()) === 0, '结存：搜索无结果时表格为空');
  await page.locator('.lfb-search input').fill('');
  await page.waitForTimeout(700);
  await page.locator('[data-cl-run]').click();
  await dlgRoot(page).waitFor();
  check((await dlgRoot(page).innerText()).includes('覆盖'), '结存：第二次生成的弹窗提示会覆盖最近一次明细');
  await ackBox(page, 0).click();
  await submitBtn(page).click();
  check(await until(async () => (await call('/api/erp/stock/closing')).history.length === 2), '结存：再生成一次，历史 2 条');

  // —— 非老板：备份 / 还原 / 初始化被拦
  {
    const c2 = await open({ width: 1440, height: 900 }, { as: ceo });
    await goto(c2.page, '/settings/backup', '[data-backup]');
    check((await c2.page.locator('[data-sb-deny]').count()) === 1, '非老板：数据备份/还原页提示「仅老板」');
    check((await c2.page.locator('[data-sb-make]').count()) === 0, '非老板：没有「立即备份」按钮');
    await goto(c2.page, '/settings/init', '[data-init]');
    check((await c2.page.locator('[data-si-deny]').count()) === 1, '非老板：系统初始化页提示「仅老板」');
    check((await c2.page.locator('[data-si-run]').count()) === 0, '非老板：没有「执行系统初始化」按钮');
    const g = await callCeo('/api/erp/system/backups');
    const p = await callCeo('/api/erp/system/init', { mode: 'business', confirm: '确认初始化', db_name: 'zezong_erp.db', ack_business: true });
    check(g.ok === false && p.ok === false, '非老板：直接打接口也被后端拒绝');
    await c2.ctx.close();
  }

  // —— 数据备份 / 还原
  await goto(page, '/settings/backup', '[data-backup]');
  check((await page.locator('iframe').count()) === 0, '备份还原：没有 iframe（Vue 页）');
  check((await page.locator('[data-sb-current]').innerText()).includes('zezong_erp.db'), '备份还原：显示当前账套库名');
  check((await rowsOf(page).filter({ hasText: '成本重算前自动备份' }).count()) === 1, '备份还原：列表里有成本重算留下的备份点');
  const nBefore = (await backups()).length;
  await page.locator('input[data-sb-label], [data-sb-label] input').first().fill(`e2e基线${stamp}`);
  await page.locator('[data-sb-make]').click();
  check(await toastOk(page), '备份：立即备份提示成功');
  check(await until(async () => (await backups()).length === nBefore + 1), '备份：后端多出 1 个备份');
  const base = (await backups()).find((b) => b.label === `e2e基线${stamp}`);
  check(!!base && base.kind === 'manual' && base.counts.products >= 1 && base.size > 0, `备份：manual 类型、带备注、内容摘要 ${base ? base.counts.products : '-'} 商品`);
  check(await until(async () => (await rowsOf(page).filter({ hasText: `e2e基线${stamp}` }).count()) === 1), '备份：列表里出现新备份（含备注）');
  await page.screenshot({ path: `${out}/b13-backup-desktop.png` });

  await call('/api/erp/products', { sku: PB, name: `P13 ${PB}`, unit: 'PCS', cost: 2, price: 5 });
  check(!!(await prodOf(PB)), '还原前置：备份后新增了商品 PB');
  const row = rowsOf(page).filter({ hasText: `e2e基线${stamp}` }).first();
  await row.locator('[data-sb-restore]').click();
  await dlgRoot(page).waitFor();
  const pvTxt = await dlgRoot(page).locator('[data-sb-preview]').innerText();
  check(/商品/.test(pvTxt) && /现在/.test(pvTxt) && /还原后/.test(pvTxt), '还原：弹窗里有「现在 vs 还原后」对照表');
  check(await submitBtn(page).isDisabled(), '还原：一打开「还原账套」不可点');
  await wordInput(page).fill('确认还原');
  check(await submitBtn(page).isDisabled(), '还原：输了确认词没勾风险提示仍不可点');
  await ackBox(page, 0).click();
  await wordInput(page).fill('确认还');
  check(await submitBtn(page).isDisabled(), '还原：勾选了但确认词少一个字不可点');
  await wordInput(page).fill('确认还原');
  await wordInput(page).press('Enter');
  await page.waitForTimeout(600);
  check(!!(await prodOf(PB)) && (await dlgRoot(page).count()) === 1, '还原：在确认词框按 Enter 不会提交');
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.waitForTimeout(500);
  check(!!(await prodOf(PB)) && (await backups()).filter((b) => b.kind === 'pre_restore').length === 0, '还原：取消后数据没变、没有产生「还原前自动备份」');

  await row.locator('[data-sb-restore]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await wordInput(page).fill('确认还原');
  check(!(await submitBtn(page).isDisabled()), '还原：勾选 + 输入「确认还原」后可点');
  await submitBtn(page).click();
  check(await toastOk(page), '还原：执行后提示成功');
  check(await until(async () => !(await prodOf(PB))), '还原：落库——备份之后新增的商品 PB 消失');
  check(!!(await prodOf(PA)), '还原：备份时就有的商品 PA 还在');
  const pre = (await backups()).find((b) => b.kind === 'pre_restore');
  check(!!pre && pre.counts.products > base.counts.products, `还原：先自动备份了「还原前」当前账套（含 PB）${pre ? pre.id : ''}`);
  check(!!pre && (await page.locator('[data-sb-result]').innerText()).includes(pre.id), '还原：结果提示写了还原前备份点（还原错了可再还原回去）');
  const ev = (await call('/api/erp/system/backups')).events;
  check(!!pre && ev.some((e) => e.action === 'restore' && e.ok && e.pre_backup === pre.id), '还原：操作记录里有这次还原（谁 / 何时 / 备份点）');

  await rowsOf(page).filter({ hasText: '还原前自动备份' }).first().locator('[data-sb-restore]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await wordInput(page).fill('确认还原');
  await submitBtn(page).click();
  check(await toastOk(page), '还原：再还原到「还原前自动备份」提示成功');
  check(await until(async () => !!(await prodOf(PB))), '还原：误还原后可找回（PB 回来了）');

  // —— 系统初始化
  await goto(page, '/settings/init', '[data-init]');
  check((await page.locator('iframe').count()) === 0, '系统初始化：没有 iframe（Vue 页）');
  const st0 = await initStatus();
  check((await page.locator('[data-si-status]').innerText()).includes('已有业务数据') && st0.has_business, '系统初始化：状态显示「已有业务数据」');
  check((await page.locator('[data-si-modes] .el-radio').count()) === 2, '系统初始化：2 种范围可选');
  const ipv = await call('/api/erp/system/init-preview?mode=business');
  check(Number(await page.locator('[data-si-total]').innerText()) === ipv.total_rows && ipv.total_rows > 0, `系统初始化：预览总行数与接口一致（${ipv.total_rows}）`);
  check((await page.locator('[data-si-preview]').innerText()).includes('保留'), '系统初始化：预览里写明保留什么');
  const docsBefore = st0.counts.documents;
  const nBk = (await backups()).length;

  await page.locator('[data-si-run]').click();
  await dlgRoot(page).waitFor();
  const needAcks = await dlgRoot(page).locator('.dc-ack').count();
  check(needAcks === 2, `系统初始化：已有业务数据时要勾 2 项风险提示（${needAcks}）`);
  check(await submitBtn(page).isDisabled(), '系统初始化：一打开不可提交');
  await ackBox(page, 0).click();
  await ackBox(page, 1).click();
  await wordInput(page).fill('确认初始化');
  check(await submitBtn(page).isDisabled(), '系统初始化：没输库名不可提交');
  await extraInput(page).fill('zezong_erp');
  check(await submitBtn(page).isDisabled(), '系统初始化：库名输错不可提交');
  await extraInput(page).fill('zezong_erp.db');
  check(!(await submitBtn(page).isDisabled()), '系统初始化：勾选 + 确认词 + 库名都对才可提交');
  await ackBox(page, 1).click();
  check(await submitBtn(page).isDisabled(), '系统初始化：取消勾选一项又不可提交');
  await extraInput(page).press('Enter');
  await page.waitForTimeout(600);
  check((await initStatus()).counts.documents === docsBefore, '系统初始化：Enter 不会提交，数据未变');
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.waitForTimeout(500);
  check((await initStatus()).counts.documents === docsBefore && (await backups()).length === nBk, '系统初始化：取消后数据不变、没有多备份');

  await page.locator('[data-si-run]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await ackBox(page, 1).click();
  await wordInput(page).fill('确认初始化');
  await extraInput(page).fill('zezong_erp.db');
  await submitBtn(page).click();
  check(await toastOk(page), '系统初始化：执行后提示成功');
  check(await until(async () => (await initStatus()).counts.documents === 0), `系统初始化：落库——单据 ${docsBefore} → 0`);
  const st1 = await initStatus();
  check(st1.counts.products >= 1, '系统初始化（只清业务数据）：商品档案保留');
  check(st1.counts.inventory === 0, '系统初始化：库存清空');
  const preInit = (await backups()).find((b) => b.kind === 'pre_init');
  check(!!preInit && preInit.counts.documents === docsBefore, `系统初始化：先自动备份了初始化前账套（${docsBefore} 张单据）`);
  check(!!preInit && (await page.locator('[data-si-result]').innerText()).includes(preInit.id), '系统初始化：结果里写了备份点编号');
  check(await until(async () => await page.locator('[data-si-run]').isDisabled()), '系统初始化：没有可清理的数据时「执行」置灰');
  check((await call('/api/erp/products', { sku: `P13C-${stamp}`, name: 'x', unit: 'PCS', cost: 1, price: 1 })).ok, '系统初始化后：账套仍可正常写入');

  await goto(page, '/settings/backup', '[data-backup]');
  await rowsOf(page).filter({ hasText: '初始化前自动备份' }).first().locator('[data-sb-restore]').click();
  await dlgRoot(page).waitFor();
  await ackBox(page, 0).click();
  await wordInput(page).fill('确认还原');
  await submitBtn(page).click();
  check(await toastOk(page), '初始化后：还原到「初始化前自动备份」成功');
  check(await until(async () => (await initStatus()).counts.documents === docsBefore), `初始化后：还原回 ${docsBefore} 张单据（后悔药有效）`);

  await goto(page, '/settings/init', '[data-init]');
  await page.locator('[data-si-mode="all"]').click();
  await page.waitForTimeout(900);
  check((await page.locator('[data-si-preview]').innerText()).includes('商品'), '系统初始化：选「连档案一起清」后预览里出现商品 / 往来');
  await page.locator('[data-si-run]').click();
  await dlgRoot(page).waitFor();
  check((await dlgRoot(page).locator('.dc-ack').count()) === 3, '系统初始化：连档案一起清要勾 3 项风险提示');
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.waitForTimeout(400);

  // 侧栏入口
  const viaSide = async (group, item, path, sel) => {
    await goto(page, '/stock/check', '.so');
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
    check((await page.locator(sel).count()) === 1 && (await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, `「${item}」是 Vue 页，没有旧版 iframe`);
  };
  await viaSide('库存', '成本重算', '/stock/cost-recalc', '[data-cost-recalc]');
  await viaSide('库存', '结存', '/stock/closing', '[data-closing]');
  await viaSide('设置', '数据备份/还原', '/settings/backup', '[data-backup]');
  await viaSide('设置', '系统初始化', '/settings/init', '[data-init]');
  await viaSide('概况', '概况', '/overview', '[data-overview]');

  check(logs.length === 0, `桌面端 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  for (const [path, sel, name] of [
    ['/stock/cost-recalc', '[data-cost-recalc]', '成本重算'],
    ['/stock/closing', '[data-closing]', '结存'],
    ['/settings/backup', '[data-backup]', '备份还原'],
  ]) {
    await goto(page, path, sel);
    const [sw, iw] = await overflow(page);
    check(sw <= iw, `${name} 窄屏无横向溢出（${sw}/${iw}）`);
    const lh = await h(page.locator('.lfb').first());
    check(lh < 70, `${name} 窄屏筛选条一行（高 ${Math.round(lh)}）`);
    await page.locator('.lfb-adv').click();
    await page.waitForTimeout(600);
    check(await page.locator('.lfb-adv-drawer .lfb-adv-body').isVisible(), `${name} 高级查询抽屉打开`);
    await page.keyboard.press('Escape');
    await page.locator('.lfb-adv-drawer').waitFor({ state: 'hidden' });
    const btns = page.locator('[data-cr-run], [data-cr-refresh], [data-cl-run], [data-cl-refresh], [data-sb-make], [data-sb-refresh]');
    const n = await btns.count();
    let minH = 999;
    for (let i = 0; i < n; i++) minH = Math.min(minH, await h(btns.nth(i)));
    check(n > 0 && minH >= 44, `${name} 窄屏主按钮高度 ≥44（最小 ${Math.round(minH)}，${n} 个）`);
    await page.screenshot({ path: `${out}/b13-${path.split('/').pop()}-narrow.png` });
  }

  await goto(page, '/stock/closing', '[data-closing]');
  await page.locator('[data-cl-run]').click();
  await dlgRoot(page).waitFor();
  await page.waitForTimeout(600);
  const box = await dlgRoot(page).boundingBox();
  check(Math.abs(box.width - 390) < 2, `确认弹窗窄屏全屏宽（${Math.round(box.width)}）`);
  check((await h(submitBtn(page))) >= 44 && (await h(dlgRoot(page).locator('[data-danger-cancel]'))) >= 44, '确认弹窗窄屏按钮 ≥44');
  await page.screenshot({ path: `${out}/b13-confirm-narrow.png` });
  await dlgRoot(page).locator('[data-danger-cancel]').click();

  await goto(page, '/settings/init', '[data-init]');
  const [sw, iw] = await overflow(page);
  check(sw <= iw, `系统初始化 窄屏无横向溢出（${sw}/${iw}）`);
  check((await h(page.locator('[data-si-run]'))) >= 44, '系统初始化 窄屏「执行」按钮 ≥44');
  const modeH = await h(page.locator('[data-si-mode]').first());
  check(modeH >= 44, `系统初始化 窄屏范围选项高度 ≥44（${Math.round(modeH)}）`);
  await page.locator('[data-si-run]').click();
  await dlgRoot(page).waitFor();
  await page.waitForTimeout(600);
  check((await h(dlgRoot(page).locator('.dc-ack').first())) >= 44, '系统初始化 窄屏确认弹窗勾选项高度 ≥44');
  await page.screenshot({ path: `${out}/b13-init-confirm-narrow.png` });
  await dlgRoot(page).locator('[data-danger-cancel]').click();
  await page.screenshot({ path: `${out}/b13-init-narrow.png` });

  await goto(page, '/overview', '[data-overview]');
  const [ow, oi] = await overflow(page);
  check(ow <= oi, `概况 窄屏无横向溢出（${ow}/${oi}）`);
  check((await h(page.locator('[data-ov-period] .ov-chip').first())) >= 44, '概况 窄屏周期按钮 ≥44');
  await page.screenshot({ path: `${out}/b13-overview-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed}`);
process.exit(failed === 0 ? 0 : 1);
