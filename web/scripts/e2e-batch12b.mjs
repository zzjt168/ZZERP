// 第十二批第二部分：AI 智管 / 信息类页面 e2e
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
const PA = `P12-${stamp}`;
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

const PNG_B64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
const pickOpt = async (page, scope, selector, text, optText = text) => {
  await scope.locator(`${selector} .el-select__wrapper`).click();
  await page.waitForTimeout(300);
  await page.keyboard.type(text);
  await page.waitForTimeout(700);
  await page.locator('.el-select-dropdown__item:visible', { hasText: optText }).first().click();
  await page.waitForTimeout(400);
};
const until = async (fn, ms = 8000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) {
    if (await fn()) return true;
    await new Promise((r) => setTimeout(r, 300));
  }
  return !!(await fn());
};
const toastOk = (page) => page.locator('.el-message--success').first().waitFor({ timeout: 4000 }).then(() => true, () => false);
const noIframe = async (page) => (await page.locator('iframe.zz-legacy-frame:visible').count()) === 0;
const txt = (loc) => loc.innerText();
const inp = (page, sel) => page.locator(`${sel}:is(input, textarea), ${sel} input, ${sel} textarea`).first();
const feed = async () => call('/api/todo/feed');
const board = (page, id) => page.locator(`[data-smart-board="${id}"]`);
const boardOk = async (page, path, id, name) => {
  await goto(page, path);
  await page.waitForTimeout(800);
  check(await board(page, id).isVisible(), `${name}：看板根节点可见`);
  check((await page.locator('.zz-page .el-alert--error').count()) === 0, `${name}：页内没有错误提示`);
  check(await noIframe(page), `${name}：不是旧版 iframe`);
  check((await page.locator('[data-smart-section]').count()) >= 1, `${name}：至少 1 个内容块`);
};
const viaSide = async (page, group, item, suffix) => {
  await goto(page, '/smart/cash');
  let it = page.locator('.zz-side .el-menu-item:visible', { hasText: new RegExp(`^\\s*${item}\\s*$`) }).first();
  if (!(await it.count())) {
    await page.locator('.zz-side .el-sub-menu__title', { hasText: new RegExp(`^\\s*${group}\\s*$`) }).first().click();
    await page.waitForTimeout(600);
    it = page.locator('.zz-side .el-menu-item:visible', { hasText: new RegExp(`^\\s*${item}\\s*$`) }).first();
  }
  await it.scrollIntoViewIfNeeded();
  await it.click();
  await page.waitForTimeout(1200);
  check(page.url().endsWith(suffix), `侧栏「${group}/${item}」进 ${suffix}`);
  check(await noIframe(page), `「${item}」没有旧版 iframe`);
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // 1. 看板页
  {
    await boardOk(page, '/smart/cash', 'smart_cash', '资金风控');
    check(await page.locator('[data-smart-section="light"]').first().isVisible(), '资金风控：有灯色块');
    check((await page.locator('[data-smart-section="kpis"] .sb-kpi').count()) >= 4, '资金风控：KPI ≥ 4');
    check((await txt(page.locator('[data-smart-section="list"]').first())).includes('六公司'), '资金风控：有「六公司」台账');

    await boardOk(page, '/smart/payroll', 'smart_payroll', '人效薪酬');
    check((await page.locator('[data-smart-section="kpis"] .sb-kpi').count()) >= 3, '人效薪酬：KPI ≥ 3');

    await boardOk(page, '/smart/sales', 'smart_sales', '销售作战');
    check((await page.locator('[data-smart-section="light"]').count()) >= 1, '销售作战：至少 1 条产品线灯');

    await boardOk(page, '/smart/advisor', 'smart_advisor', '经营参谋');
    const kt = await txt(page.locator('[data-smart-section="kpis"]').first());
    check(kt.includes('红灯') && kt.includes('黄灯') && kt.includes('发薪日'), '经营参谋：KPI 含红灯 / 黄灯 / 发薪日');
    check((await page.locator('[data-smart-section="bullets"]').count()) >= 3, '经营参谋：建议块 ≥ 3');
    check(!(await txt(page.locator('.zz-page'))).includes('参谋 Agent'), '经营参谋：没有「参谋 Agent」（后端无该接口，不迁）');
    check(await page.locator('[data-advisor-feed]').isVisible(), '经营参谋：有投喂卡片');
    await page.locator('[data-advisor-feed-submit]').click();
    await page.waitForTimeout(400);
    check((await txt(page.locator('[data-advisor-err]'))).includes('请先粘贴内容'), '经营参谋：空内容提交提示「请先粘贴内容」');
    await page.locator('[data-advisor-feed] input').fill(`P12标题${stamp}`);
    await page.locator('[data-advisor-feed] textarea').fill(`P12投喂${stamp}`);
    await page.locator('[data-advisor-feed-submit]').click();
    await page.waitForTimeout(1200);
    check(await page.locator('[data-advisor-msg]').isVisible(), '经营参谋：投喂成功提示');
    const inbox = ((await call('/api/advisor')).inbox || []);
    check(inbox.some((f) => JSON.stringify(f).includes('P12')), 'API：投喂箱里有刚提交的内容');
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForTimeout(1000);
    check((await txt(page.locator('.zz-page'))).includes('P12'), '经营参谋：「最近投喂」里能看到 P12 条目');

    await boardOk(page, '/smart/command', 'smart_command', '司令台');
    check((await page.locator('[data-smart-section="kpis"] .sb-kpi').count()) === 4, '司令台：KPI 4 个');
    const ct = await txt(page.locator('[data-smart-section="kpis"]').first());
    check(ct.includes('待我审批') && ct.includes('库存预警') && ct.includes('本月利润'), '司令台：KPI 含待我审批 / 库存预警 / 本月利润');
    await page.locator('[data-smart-go="smart_todo"]').click();
    await page.waitForTimeout(1000);
    check(page.url().endsWith('/smart/todo') && (await page.locator('[data-smart-todo]').isVisible()), '司令台「去待办」进 /smart/todo');
    await goto(page, '/smart/command');
    await page.locator('[data-smart-go="stock_warning"]').click();
    await page.waitForTimeout(1000);
    check(!page.url().endsWith('/smart/command') && (await noIframe(page)), '司令台「库存预警」进新版预警页');

    await boardOk(page, '/smart/org', 'smart_org', '组织人才');
    check((await page.locator('[data-smart-tab="ops"]').getAttribute('class')).includes('is-on'), '组织人才：默认花名册页签');
    const orgRows = await page.locator('.sb-table .el-table__body tr').count();
    check(orgRows >= 5, `组织人才：花名册 ≥ 5 行（${orgRows}）`);
    await inp(page, '[data-smart-search]').fill('刘');
    await page.waitForTimeout(500);
    const liuRows = await page.locator('.sb-table .el-table__body tr').allInnerTexts();
    check(liuRows.length >= 1 && liuRows.length < orgRows && liuRows.every((t) => t.includes('刘')), `组织人才：搜「刘」只剩含刘的行（${liuRows.length}）`);
    await inp(page, '[data-smart-search]').fill('');
    await page.waitForTimeout(400);
    check((await page.locator('.sb-table .el-table__body tr').count()) === orgRows, '组织人才：清空搜索后恢复');
    await page.locator('[data-smart-tab="book"]').click();
    await page.waitForTimeout(500);
    check((await page.locator('[data-smart-section="list"]').count()) >= 1, '组织人才：通讯录按部门分组');
    await inp(page, '[data-smart-search]').fill('李');
    await page.waitForTimeout(500);
    const li = await page.locator('.sb-item').allInnerTexts();
    check(li.length >= 1 && li.every((t) => t.includes('李')), `组织人才：通讯录搜「李」只剩含李的项（${li.length}）`);

    await boardOk(page, '/smart/msg', 'smart_msg', '消息');
    check((await page.locator('[data-smart-section="cards"] .sb-msg').count()) >= 5, '消息：待关注卡片 ≥ 5');
    await page.locator('[data-smart-go="drafts"]').click();
    await page.waitForTimeout(1000);
    check(!page.url().endsWith('/smart/msg') && (await noIframe(page)), '消息：点「待过账草稿」进业务草稿页');

    await boardOk(page, '/smart/ai-center', 'smart_ai_center', 'AI组织中枢');
    check((await page.locator('[data-smart-tab]').count()) >= 6, 'AI组织中枢：页签 ≥ 6');
    check((await page.locator('[data-smart-tab="board"]').getAttribute('class')).includes('is-on'), 'AI组织中枢：默认「看板」');
    check((await txt(page.locator('[data-smart-section="pre"]'))).trim().length > 0, 'AI组织中枢：看板内容非空');
    await page.locator('[data-smart-tab="factory"]').click();
    await page.waitForTimeout(1000);
    check((await page.locator('[data-smart-tab="factory"]').getAttribute('class')).includes('is-on'), 'AI组织中枢：切到「工厂健康」');
    check((await txt(page.locator('[data-smart-section="pre"] .sb-h'))).includes('工厂健康'), 'AI组织中枢：块标题「工厂健康」');

    await boardOk(page, '/info/sync', 'gjp_sync_passthru', '单据同步穿透');
    check((await page.locator('[data-smart-section="kpis"] .sb-kpi').count()) === 4, '同步穿透：KPI 4 个');
    const st = await txt(page.locator('[data-smart-section="kpis"]').first());
    check(st.includes('单据总数') && st.includes('明细覆盖率'), '同步穿透：KPI 含单据总数 / 明细覆盖率');
    check((await page.locator('.sb-table .el-table__body tr').count()) >= 10, '同步穿透：覆盖表 ≥ 10 行');
    const syncUrl = page.url();
    await page.locator('[data-smart-link]').first().click();
    await page.waitForTimeout(1000);
    check(page.url() !== syncUrl && (await noIframe(page)), '同步穿透：点单据类型进对应新版列表');
    await goto(page, '/info/sync');
    check(await page.locator('[data-absorb-panel]').isVisible(), '同步穿透：有「同步管家婆数据」面板');
    check(await page.locator('[data-absorb-run]').isDisabled(), '同步穿透：非老板的「同步」按钮禁用');
    check((await txt(page.locator('[data-absorb-deny]'))).includes('仅老板'), '同步穿透：提示仅老板可用');

    await goto(page, '/smart/absorb');
    check(await page.locator('[data-absorb-page]').isVisible(), '吸收管家婆页可见');
    check(await page.locator('[data-absorb-run]').isDisabled(), '吸收管家婆：非老板按钮禁用');
  }

  // 2. 我的待办（审批流）
  {
    const other = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '李力', password: '' }) })).json();
    const callOther = callAs(other.token);
    await goto(page, '/smart/todo');
    check(await page.locator('[data-smart-todo]').isVisible(), '待办页可见');
    check((await page.locator('[data-todo-seg]').count()) === 3, '待办：三个分段');

    await page.locator('[data-todo-new]').click();
    await page.waitForTimeout(600);
    let d = dlg(page);
    await d.waitFor();
    await d.locator('[data-todo-submit]').click();
    await page.waitForTimeout(500);
    check((await txt(d)).includes('请填写事由'), '请假：空事由提交被拦（请填写事由）');
    await inp(page, '[data-todo-reason]').fill(`P12请假${stamp}`);
    await d.locator('[data-todo-submit]').click();
    await page.waitForTimeout(1200);
    check((await page.locator('.el-dialog:visible').count()) === 0, '请假：提交后弹窗关闭');
    check((await page.locator('[data-todo-seg="mine"]').getAttribute('class')).includes('is-on'), '请假：自动切到「我发起的」');
    check((await page.locator('[data-todo-approval]').allInnerTexts()).some((t) => t.includes('请假')), '请假：我发起的列表里有请假单');
    const leave = ((await feed()).my_approvals || []).find((a) => a.payload && a.payload.reason === `P12请假${stamp}`);
    check(!!leave && leave.status === 'pending', 'API：请假单落库，状态待批');
    await page.locator(`[data-todo-approval="${leave.id}"]`).click();
    await page.waitForTimeout(700);
    check(await page.locator('[data-todo-own]').isVisible(), '自己发起的单据：提示不能自己审批');
    check((await page.locator('[data-todo-approve]').count()) === 0 && (await page.locator('[data-todo-reject]').count()) === 0, '自己发起的单据：没有通过 / 驳回按钮');
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);

    // 别人（李力）发起的单据，才由我审批
    const mk = async (kind, payload) => (await callOther('/api/approve/create', { kind, payload })).approval;
    const a1 = await mk('leave', { start: '2026-12-20', end: '2026-12-21', reason: `P12他人请假${stamp}` });
    const a2 = await mk('expense', { category: '差旅', amount: '12.5', reason: `P12他人报销${stamp}` });
    await page.locator('[data-todo-refresh]').click().catch(() => {});
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForTimeout(800);
    await page.locator('[data-todo-seg="pending"]').click();
    await page.waitForTimeout(500);
    check(await page.locator(`[data-todo-approval="${a1.id}"]`).isVisible(), '待我批里有李力的请假单');
    await page.locator(`[data-todo-approval="${a1.id}"]`).click();
    await page.waitForTimeout(800);
    const detail = page.locator('[data-todo-detail]');
    await detail.waitFor();
    const dt = await txt(detail);
    check(dt.includes(`P12他人请假${stamp}`) && dt.includes('申请人') && dt.includes('李力'), '审批详情含事由和申请人');
    await inp(page, '[data-todo-note]').fill(`同意${stamp}`);
    await page.locator('[data-todo-approve]').click();
    await page.waitForTimeout(1200);
    const ap = (await call(`/api/approve/${a1.id}`)).approval;
    check(ap.status === 'approved' && String(ap.decide_note).includes(`同意${stamp}`), 'API：已通过，审批意见落库');
    check((await page.locator(`[data-todo-approval="${a1.id}"]`).count()) === 0, '通过后待我批列表里没有该单');

    await page.locator(`[data-todo-approval="${a2.id}"]`).click();
    await page.waitForTimeout(800);
    check((await txt(page.locator('[data-todo-detail]'))).includes('金额：¥12.5'), '报销详情显示金额');
    await page.locator('[data-todo-reject]').click();
    await page.waitForTimeout(1200);
    check((await call(`/api/approve/${a2.id}`)).approval.status === 'rejected', 'API：驳回后状态 rejected');

    await page.locator('[data-todo-new]').click();
    await page.waitForTimeout(600);
    d = dlg(page);
    await pickOpt(page, d, '[data-todo-kind]', '报销');
    await d.locator('[data-todo-submit]').click();
    await page.waitForTimeout(500);
    check((await txt(d)).includes('请填写大于 0 的金额'), '报销：金额为空被拦');
    await d.locator('[data-todo-amount] input').fill('8.8');
    await inp(page, '[data-todo-reason]').fill(`P12报销${stamp}`);
    await d.locator('[data-todo-submit]').click();
    await page.waitForTimeout(1200);
    const exp = ((await feed()).my_approvals || []).find((a) => a.payload && a.payload.reason === `P12报销${stamp}`);
    check(!!exp && Number(exp.payload.amount) === 8.8 && exp.payload.category === '差旅', 'API：报销单落库（金额 8.8、类别差旅）');

    await page.locator('[data-todo-new]').click();
    await page.waitForTimeout(600);
    d = dlg(page);
    await pickOpt(page, d, '[data-todo-kind]', '用章申请');
    await d.locator('.el-form-item', { hasText: '用章公司' }).first().locator('input').fill(`P12公司${stamp}`);
    await d.locator('.el-form-item', { hasText: '文件说明' }).first().locator('input').fill(`P12文件${stamp}`);
    await inp(page, '[data-todo-reason]').fill(`P12用章${stamp}`);
    await d.locator('[data-todo-submit]').click();
    await page.waitForTimeout(1200);
    const seal = ((await feed()).my_approvals || []).find((a) => a.kind === 'seal_use' && a.payload && String(a.payload.file).includes(`P12文件${stamp}`));
    check(!!seal, 'API：用章申请落库');

    await page.locator('[data-todo-seg="msg"]').click();
    await page.waitForTimeout(600);
    check(await page.locator('[data-todo-list]').isVisible(), '消息分段可见');
  }

  // 3. 工作汇报
  {
    await goto(page, '/smart/report');
    check(await page.locator('[data-smart-report]').isVisible(), '工作汇报页可见');
    await page.locator('[data-report-submit]').click();
    await page.waitForTimeout(400);
    check((await txt(page.locator('[data-report-err]'))).includes('请至少写一条'), '空提交提示「请至少写一条」');
    await inp(page, '[data-report-item="0"]').fill(`P12跟进客户${stamp}`);
    await inp(page, '[data-report-item="1"]').fill(`P12发货${stamp}`);
    await page.locator('[data-report-add]').click();
    await page.waitForTimeout(300);
    check((await page.locator('[data-report-item]').count()) === 3, '加一条后共 3 行');
    await inp(page, '[data-report-extra]').fill(`P12补充${stamp}`);
    await page.locator('[data-report-submit]').click();
    await page.waitForTimeout(1500);
    check((await txt(page.locator('[data-report-msg]'))).includes('已提交'), '提交成功提示');
    check(((await call('/api/report/mine')).files || []).length >= 1, 'API：我的汇报文件 ≥ 1');
    check((await page.locator('[data-report-mine] .sr-file').count()) >= 1, '页面「我的提交记录」有记录');
    check((await inp(page, '[data-report-item="0"]').inputValue()) === '', '提交后表单已重置');
  }

  // 4. 新手入门
  {
    await viaSide(page, 'AI智管', '新手入门', '/service/guide');
    await viaSide(page, 'AI智管', '帮助', '/service/guide');
    await viaSide(page, '服务', '新手入门', '/service/guide');
    check(await page.locator('[data-onboarding]').isVisible(), '新手入门页可见');
    check((await txt(page.locator('[data-onboarding-pct]'))).includes('%'), '总进度百分比可见');
    check((await page.locator('[data-ob-step]').count()) === 4, '四步引导');
    check((await page.locator('.ob-iron span').count()) === 3, '三条铁律');
    const guide = await call('/api/erp/onboarding');
    let pick = null;
    for (const s of guide.steps) for (const t of s.tasks) if (!t.done && !pick) pick = { step: s.id, task: t.id, key: t.task_key };
    check(!!pick, '有一个未完成的任务可勾选');
    const taskState = async () => {
      const g = await call('/api/erp/onboarding');
      for (const s of g.steps) for (const t of s.tasks) if (t.task_key === pick.key) return t;
      return null;
    };
    await page.locator(`[data-ob-step="${pick.step}"]`).click();
    await page.waitForTimeout(300);
    await page.locator(`[data-ob-task="${pick.task}"]`).click();
    await page.waitForTimeout(300);
    check((await txt(page.locator('[data-ob-mark]'))).includes('我已完成'), '未完成任务按钮是「我已完成」');
    await page.locator('[data-ob-mark]').click();
    await page.waitForTimeout(1200);
    const t1 = await taskState();
    check(t1 && t1.manual_done === true && t1.done === true, 'API：手动标记完成落库');
    check((await txt(page.locator('[data-ob-mark]'))).includes('取消完成标记'), '按钮变「取消完成标记」');
    await page.locator('[data-ob-mark]').click();
    await page.waitForTimeout(1200);
    check((await taskState()).manual_done === false, 'API：取消标记后 manual_done=false');

    await page.locator('[data-ob-step="archives"]').click();
    await page.waitForTimeout(300);
    await page.locator('[data-ob-task="goods"]').click();
    await page.waitForTimeout(300);
    const here = page.url();
    await page.locator('[data-ob-go]').click();
    await page.waitForTimeout(1000);
    check(page.url() !== here && !page.url().endsWith('/service/guide') && (await noIframe(page)), '「去办理」直达新版商品页');
    await goto(page, '/service/guide');
    await page.locator('[data-ob-step="reports"]').click();
    await page.waitForTimeout(300);
    await page.locator('[data-ob-task="flow_doc"]').click();
    await page.waitForTimeout(300);
    await page.locator('[data-ob-go]').click();
    await page.locator('.el-message-box').waitFor();
    check((await txt(page.locator('.el-message-box'))).includes('业务闭环精髓'), '「业务闭环说明」弹出精髓说明');
    await page.locator('.el-message-box__btns .el-button--primary').click();
    await page.waitForTimeout(400);
  }

  // 5. AI 助手录单
  {
    await goto(page, '/smart/ai-order');
    check(await page.locator('[data-ai-order]').isVisible(), 'AI录单页可见');
    await page.locator('[data-ai-parse]').click();
    await page.waitForTimeout(400);
    check((await txt(page.locator('[data-ai-err]'))).includes('请先说一句话'), '空文字提示「请先说一句话」');
    await page.locator('.el-checkbox', { hasText: '本地大脑增强' }).click();
    await inp(page, '[data-ai-text]').fill(`给P12客户${stamp}卖100个端子，单价2.5`);
    await page.locator('[data-ai-parse]').click();
    await page.locator('[data-ai-preview]').waitFor({ timeout: 15000 });
    check(((await inp(page, '[data-ai-partner]').inputValue()) || '').length > 0, '解析出往来单位');
    check((await page.locator('.ai-table .el-table__body tr').count()) === 1, '解析出 1 行商品');
    check((await page.locator('.ai-table .el-input-number input').first().inputValue()) !== '', '行上有数量');
    await inp(page, '[data-ai-partner]').fill(`P12录单客户${stamp}`);
    await page.locator('[data-ai-create]').click();
    await page.locator('[data-ai-created]').waitFor({ timeout: 15000 });
    const ct2 = await txt(page.locator('[data-ai-created]'));
    check(ct2.includes('草稿已生成') && ct2.includes('未过账'), '生成草稿提示（未过账）');
    const soList = (await call('/api/erp/docs?type=so&limit=500')).rows || [];
    const mine = soList.filter((r) => String(r.partner_name || '').includes(`P12录单客户${stamp}`));
    check(mine.length === 1 && mine[0].status === 'draft', 'API：销售订单草稿已落库，没有过账');
    for (const r of mine) await call('/api/erp/docs/force-delete', { id: r.id });
    const after = ((await call('/api/erp/docs?type=so&limit=500')).rows || []).filter((r) => String(r.partner_name || '').includes(`P12录单客户${stamp}`));
    check(after.length === 0, 'API：清理后草稿消失');
  }

  // 6. 合同盖章
  {
    await viaSide(page, '销售', '合同盖章new', '/sales/seal');
    check(await page.locator('[data-seal-page]').isVisible(), '盖章页可见');
    await page.locator('input[data-seal-mark-seal]').setInputFiles({ name: 'seal.png', mimeType: 'image/png', buffer: Buffer.from(PNG_B64, 'base64') });
    await page.locator('.el-dialog:visible').first().waitFor();
    check((await txt(dlg(page))).includes('导入我的印章'), '弹出「导入我的印章」');
    check(await until(async () => (await page.locator('.ss-mark-prev img').count()) === 2, 10000), '原图和去底后 PNG 两张预览都出来了');
    await dlg(page).locator('input').first().fill(`P12章${stamp}`);
    await dlg(page).locator('.el-button', { hasText: '保存到我的章库' }).click();
    check(await toastOk(page), '保存到我的章库成功提示');
    const mineSeal = ((await call('/api/seals')).mine || []).find((s) => String(s.short || s.name).includes(`P12章${stamp}`));
    check(!!mineSeal, 'API：我的章库里有新章');
    const sealId = mineSeal.id;
    await page.waitForTimeout(800);
    check(await page.locator(`[data-seal-id="${sealId}"]`).isVisible(), '页面「我的印章」里出现');

    await page.locator(`[data-seal-id="${sealId}"]`).click();
    await page.waitForTimeout(300);
    check((await txt(page.locator('[data-seal-err]'))).includes('请先导入合同'), '没导入合同点章：提示请先导入合同');
    check(await page.locator('[data-seal-stamp]').isDisabled(), '没导入合同：盖章按钮禁用');
    await page.locator('input[data-seal-file]').setInputFiles({ name: 'contract.png', mimeType: 'image/png', buffer: Buffer.from(PNG_B64, 'base64') });
    check(await until(async () => (await txt(page.locator('[data-seal-chip]'))).includes('contract.png')), '导入合同：文件名显示');
    check(await until(async () => (await page.locator('[data-seal-fit] img.ss-page').count()) === 1, 10000), '导入合同：预览出现');
    await page.locator(`[data-seal-id="${sealId}"]`).click();
    await page.waitForTimeout(400);
    check((await page.locator(`[data-seal-placement="${sealId}"]`).count()) === 1, '点章：预放 1 枚');
    check(await page.locator('[data-seal-size]').isVisible(), '出现章大小滑块');
    check(!(await page.locator('[data-seal-stamp]').isDisabled()), '盖章按钮可用');
    await page.locator('[data-seal-stamp]').click();
    await page.locator('[data-seal-result]').waitFor({ timeout: 20000 });
    check((await txt(page.locator('[data-seal-result]'))).includes('盖章完成'), '盖章完成提示');
    check((await page.locator('[data-seal-download]').count()) === 1, '有下载链接');
    const recent = ((await call('/api/recent')).files || []);
    check(recent.length >= 1, 'API：最近盖章有文件');
    const fname = recent[0].name;
    const row = page.locator('[data-seal-recent] .ss-file-row', { hasText: fname }).first();
    await row.locator('.el-button.is-text').last().click();
    await confirmBox(page);
    await page.waitForTimeout(900);
    check(!(((await call('/api/recent')).files || []).some((f) => f.name === fname)), 'API：删除后文件消失');
    await page.locator('[data-seal-clear]').click();
    check((await page.locator('[data-seal-placement]').count()) === 0, '清空预放后没有章');
  }

  // 7. 侧栏入口
  {
    for (const [g, it, suf] of [
      ['AI智管', '我的待办', '/smart/todo'], ['AI智管', '工作汇报', '/smart/report'], ['AI智管', '经营参谋', '/smart/advisor'],
      ['AI智管', 'AI助手录单', '/smart/ai-order'], ['AI智管', '销售作战', '/smart/sales'], ['AI智管', '人效薪酬', '/smart/payroll'],
      ['AI智管', 'AI组织中枢', '/smart/ai-center'], ['AI智管', '资金风控', '/smart/cash'], ['AI智管', '司令台', '/smart/command'],
      ['AI智管', '组织人才', '/smart/org'], ['AI智管', '消息', '/smart/msg'], ['AI智管', '资金周转', '/reports/finance-cf'],
      ['AI智管', '吸收管家婆', '/smart/absorb'], ['信息', '单据同步穿透', '/info/sync'],
    ]) await viaSide(page, g, it, suf);
  }

  check(logs.length === 0, `桌面端 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844, touch: true });
  for (const path of ['/smart/cash', '/smart/advisor', '/smart/org', '/smart/msg', '/smart/todo', '/smart/report', '/service/guide', '/smart/ai-order', '/sales/seal', '/info/sync']) {
    await goto(page, path);
    await page.waitForTimeout(900);
    const [sw, iw] = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    check(sw <= iw, `${path} 窄屏无横向溢出（${sw}/${iw}）`);
    check((await page.locator('.zz-page .el-alert--error').count()) === 0, `${path} 窄屏无错误提示`);
    await page.screenshot({ path: `${out}/b12b-${path.split('/').pop()}-narrow.png` });
  }
  await goto(page, '/smart/todo');
  await page.locator('[data-todo-new]').click();
  await page.waitForTimeout(700);
  check((await page.locator('.el-dialog.is-fullscreen:visible').count()) === 1, '待办「发起审批」窄屏全屏弹窗');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
  check((await page.locator('.el-dialog:visible').count()) === 0, 'Esc 关闭弹窗');
  check(logs.length === 0, `窄屏 console 无 error${logs.length ? '：' + logs.slice(0, 3).join(' | ') : ''}`);
  await ctx.close();
}

await browser.close();
console.log(failed === 0 ? 'ALL PASS' : `FAIL: ${failed}`);
process.exit(failed === 0 ? 0 : 1);
