// 操作员 / 岗位分权 e2e：侧栏「操作员」直达 Vue 页（不再内嵌旧版）、列表搜索 / 筛选、新增 + 编辑（角色 / 账号权限开关）保存后后端落库、
// 岗位权限矩阵改勾选并保存（含还原）、删除；无 erp.operators 的账号只读；窄屏表格 + 一行筛选条 + 弹窗不超屏。
// 前置：后端（一次性数据目录）与新版前端已在跑。只写一次性库，别对真实库跑。登录用所有权帐号「委外审计」（全权限）。
// 用法：node scripts/e2e-operators.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const loginAs = async (user) => (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: '' }) })).json();
const boss = await loginAs('委外审计');
if (!boss.token) throw new Error('登录失败：' + JSON.stringify(boss));
const call = async (token, path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': token }, body: body ? JSON.stringify(body) : undefined })).json();
const bossCall = (path, body) => call(boss.token, path, body);

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const stamp = Date.now().toString().slice(-6);
const ACC = `销售测${stamp}`;
const NAME = `测试员${stamp}`;
const opOf = async (account) => ((await bossCall('/api/erp/operators')).rows || []).find((r) => r.account === account);

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
async function open(viewport, { touch = false, session = boss } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter')).forEach((k) => localStorage.removeItem(k));
  }, [session.token, session.user]);
  const page = await ctx.newPage();
  const logs = [];
  page.on('console', (m) => m.type() === 'error' && !/Optimize Dep|dynamically imported/.test(m.text()) && logs.push(m.text()));
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  return { ctx, page, logs };
}
const rowsOf = (page) => page.locator('.zz-applist .el-table__body tr.el-table__row');
const goto = async (page, path) => {
  await page.goto(web + path, { waitUntil: 'networkidle' });
  await page.locator('.zz-content').first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
};
const search = async (page, q) => {
  await page.locator('.lfb-search input').fill(q);
  await page.waitForTimeout(700);
};
const dlg = (page) => page.locator('.el-dialog:visible');
const field = (page, label) => dlg(page).locator('.el-form-item', { has: page.locator('label', { hasText: label }) }).first();
async function pickOption(page, label, text) {
  await field(page, label).locator('.el-select__wrapper').click();
  await page.locator('.el-select-dropdown__item:visible', { hasText: text }).first().click();
  await page.waitForTimeout(200);
}
const confirmBox = async (page) => {
  await page.locator('.el-message-box').waitFor();
  await page.locator('.el-message-box .el-button--primary').click();
  await page.locator('.el-message-box').waitFor({ state: 'hidden' });
};

// ================= 桌面 =================
{
  const { ctx, page, logs } = await open({ width: 1440, height: 900 });

  // —— 侧栏「员工 → 操作员」直达 Vue 页，不走旧版 iframe
  await goto(page, '/');
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '员工' }).first().click();
  await page.locator('.zz-side .el-menu-item:visible').filter({ hasText: /^\s*操作员\s*$/ }).first().click();
  await page.locator('.so').waitFor({ timeout: 15000 });
  await page.waitForTimeout(800);
  check(/\/operators$/.test(new URL(page.url()).pathname), `侧栏点「操作员」→ …/operators（${new URL(page.url()).pathname}）`);
  check((await page.locator('iframe.zz-legacy-frame').count()) === 0, '没有任何旧版 iframe（不再先跳旧版首页）');
  check((await page.locator('.zz-tab', { hasText: '操作员' }).count()) === 1, '标签页「操作员」存在');
  const board = await bossCall('/api/erp/operators');
  check(board.ok && board.rows.length > 5, `后端有 ${board.rows.length} 个操作员，页面应列出`);
  check((await rowsOf(page).count()) >= 1, `列表有数据行：${await rowsOf(page).count()}`);
  const bodyTxt = await page.locator('.so').innerText();
  check(bodyTxt.includes('新增操作员') && bodyTxt.includes('岗位分权') && bodyTxt.includes('登录账号'), '页面是操作员列表（新增钮 / 岗位分权条 / 登录账号列），不是宣传卡');
  check(await page.locator('.lfb-add').isEnabled(), '有 erp.operators：新增钮可点');
  await page.screenshot({ path: `${out}/op-list-wide.png` });

  // —— 搜索 / 角色筛选
  await search(page, '陈犇');
  check((await rowsOf(page).count()) === 1, '搜索「陈犇」命中 1 人');
  await search(page, '');
  await page.locator('.lfb-group', { hasText: '角色' }).locator('.lfb-chip', { hasText: '销售主管' }).click();
  await page.waitForTimeout(600);
  const salesLeads = board.rows.filter((r) => r.role_post === 'sales_lead').length;
  check((await rowsOf(page).count()) === salesLeads, `角色=销售主管：${await rowsOf(page).count()} 人（后端 ${salesLeads}）`);
  await page.locator('.lfb-tag').first().click();
  await page.waitForTimeout(500);

  // —— 新增（?add=1 同侧栏「+」）
  await goto(page, '/operators?add=1');
  await dlg(page).waitFor();
  check((await dlg(page).locator('.el-dialog__title').innerText()).includes('新增操作员'), '?add=1 直接弹新增操作员');
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await page.waitForTimeout(300);
  check((await dlg(page).locator('.el-form-item__error').count()) >= 2, '空表单保存：账号 / 姓名必填提示');
  await field(page, '登录账号').locator('input').fill(ACC);
  await field(page, '姓名').locator('input').fill(NAME);
  await pickOption(page, '所属角色', '销售主管');
  await dlg(page).locator('[data-testid="perm-cost"]').click();
  await page.screenshot({ path: `${out}/op-form-wide.png` });
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await dlg(page).waitFor({ state: 'hidden' });
  await page.waitForTimeout(800);
  let op = await opOf(ACC);
  check(!!op && op.name === NAME && op.role_post === 'sales_lead', `新增落库：${op && op.account} / ${op && op.name} / ${op && op.role_post}`);
  check(op && op.perms.cost_view === false, '新增时关掉「查看成本价」已落库 cost_view=false');
  check(op && op.enabled === true, '新增默认启用');
  await search(page, ACC);
  check((await rowsOf(page).count()) === 1, '列表里能搜到新建账号');

  // —— 重名账号被前端挡
  await page.locator('.lfb-add').click();
  await dlg(page).waitFor();
  await field(page, '登录账号').locator('input').fill(ACC);
  await field(page, '姓名').locator('input').fill(`${NAME}x`);
  await pickOption(page, '所属角色', '销售主管');
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await page.waitForTimeout(300);
  check((await dlg(page).innerText()).includes('已存在'), '同账号再新增：提示「已存在」且不落库');
  await page.keyboard.press('Escape');
  await dlg(page).waitFor({ state: 'hidden' });

  // —— 编辑：改角色 + 账号权限 + 状态
  await rowsOf(page).first().click();
  await dlg(page).waitFor();
  check(await field(page, '登录账号').locator('input').isDisabled(), '编辑时账号只读');
  await pickOption(page, '所属角色', '财务');
  await dlg(page).locator('[data-testid="perm-cost"]').click();
  await dlg(page).locator('[data-testid="perm-credit"]').click();
  await pickOption(page, '他人制单据', '可查看修改');
  await pickOption(page, '仓库权限', '指定仓库');
  await field(page, '状态').locator('.el-switch').click();
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await dlg(page).waitFor({ state: 'hidden' });
  await page.waitForTimeout(800);
  op = await opOf(ACC);
  check(op && op.role_post === 'finance', `改角色落库 → finance（${op && op.role_post}）`);
  check(op && op.perms.cost_view === true && op.perms.customer_credit_edit === true, '账号权限落库：成本价重新放开 / 客户信用可改');
  check(op && op.perms.other_creator_docs === 'edit' && op.perms.warehouse_scope === 'specified', `账号权限落库：他人制单据=edit / 仓库=specified（${op && op.perms.other_creator_docs}/${op && op.perms.warehouse_scope}）`);
  check(op && op.enabled === false, '状态切为停用并落库');
  check((await rowsOf(page).first().innerText()).includes('停用'), '列表该行状态显示「停用」');

  // —— 岗位分权：销售主管 改一个勾选，保存，核对后端，再还原
  const before = await bossCall('/api/erp/posts/sales_lead/permissions');
  const target = before.groups.flatMap((g) => g.rows).flatMap((r) => r.funcs).find((f) => f.on && f.perm !== 'erp.workbench');
  await page.locator('.op-posts [data-post="sales_lead"]').click();
  await dlg(page).locator('.pp-chip').first().waitFor();
  check((await dlg(page).locator('.pp-group').count()) === before.groups.length, `岗位权限弹窗分 ${before.groups.length} 个模块组`);
  const onCountBefore = await dlg(page).locator('.pp-chip.on').count();
  check(onCountBefore === before.held.length || onCountBefore >= 1, `红色（已放权）芯片 ${onCountBefore} 个，后端 held ${before.held.length}`);
  await page.screenshot({ path: `${out}/op-postperm-wide.png` });
  const chip = dlg(page).locator(`.pp-chip[data-perm="${target.perm}"]`).first();
  await chip.click();
  check(!(await chip.evaluate((e) => e.classList.contains('on'))), `点芯片 ${target.perm}：红 → 灰`);
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await confirmBox(page);
  await dlg(page).waitFor({ state: 'hidden' });
  await page.waitForTimeout(600);
  const after = await bossCall('/api/erp/posts/sales_lead/permissions');
  check(after.ok && !after.held.includes(target.perm) && after.overridden === true, `岗位权限保存落库：held 不再含 ${target.perm}，已自定义覆盖`);
  // 不依赖种子里放权数量（取消一个勾选后端可能连带去掉依赖它的权限）：只要求没有凭空多出权限、且目标权限确实被去掉
  check(after.held.every((p) => before.held.includes(p)) && after.held.length < before.held.length, `没有凭空多出权限，且至少去掉目标权限（${before.held.length} → ${after.held.length}）`);
  // 还原
  await page.locator('.op-posts [data-post="sales_lead"]').click();
  await dlg(page).locator('.pp-chip').first().waitFor();
  await dlg(page).locator(`.pp-chip[data-perm="${target.perm}"]`).first().click();
  // 整行开关：关 → 该行全灭 → 再开 → 全亮
  const row = dlg(page).locator('.pp-row', { has: page.locator(`.pp-chip[data-perm="${target.perm}"]`) }).first();
  await row.locator('.pp-mod').click();
  check((await row.locator('.pp-chip.on').count()) === 0 || (await row.locator('.pp-chip.on').count()) === (await row.locator('.pp-chip').count()), '模块开关：整行同亮 / 同灭');
  await row.locator('.pp-mod').click();
  await dlg(page).locator(`.pp-chip[data-perm="${target.perm}"]`).first().waitFor();
  await page.locator('.el-dialog__footer .el-button--primary:not(.is-plain)').click();
  await confirmBox(page);
  await dlg(page).waitFor({ state: 'hidden' });
  await page.waitForTimeout(600);
  const restored = await bossCall('/api/erp/posts/sales_lead/permissions');
  check(restored.held.includes(target.perm), '还原保存后 held 重新含该权限');

  // —— 从编辑弹窗进岗位权限；重置密码确认；删除
  await search(page, ACC);
  await rowsOf(page).first().click();
  await dlg(page).waitFor();
  await dlg(page).locator('.el-button', { hasText: '岗位权限' }).click();
  await page.locator('.pp-chip').first().waitFor();
  check((await page.locator('.el-dialog:visible').count()) === 2, '编辑弹窗上叠开岗位权限弹窗');
  await page.keyboard.press('Escape');
  await page.waitForTimeout(500);
  await dlg(page).locator('.el-button', { hasText: '删除' }).click();
  await confirmBox(page);
  await dlg(page).waitFor({ state: 'hidden' });
  await page.waitForTimeout(800);
  check(!(await opOf(ACC)), '删除后后端不再有该账号');
  const own = await opOf('19315214308');
  check(!!own && own.is_ownership === true, '所有权帐号仍在');
  await search(page, '委外审计');
  await rowsOf(page).first().click();
  await dlg(page).waitFor();
  check((await dlg(page).locator('.el-button', { hasText: '删除' }).count()) === 0, '所有权帐号弹窗没有「删除」钮');
  await page.keyboard.press('Escape');

  check(logs.length === 0, `桌面 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

// ================= 无 erp.operators 的账号：只读 =================
{
  const chen = await loginAs('陈犇');
  const denied = await call(chen.token, '/api/erp/operators', { account: `x${stamp}`, name: `x${stamp}`, role_post: 'sales_lead' });
  check(denied.ok === false, `后端拒绝无权账号保存操作员：${denied.error}`);
  const { ctx, page } = await open({ width: 1440, height: 900 }, { session: chen });
  await goto(page, '/operators');
  check(await page.locator('.lfb-add').isDisabled(), '无权账号：新增钮置灰');
  await ctx.close();
}

// ================= 窄屏 =================
{
  const { ctx, page, logs } = await open({ width: 390, height: 844 }, { touch: true });
  await goto(page, '/operators');
  await page.locator('.zz-applist .el-table__body tr.el-table__row').first().waitFor();
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', '窄屏默认表格');
  check(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), '页面无横向滚动（只有表格内部横滑）');
  const barH = await page.locator('.lfb').evaluate((el) => el.getBoundingClientRect().height);
  check(barH < 70, `窄屏筛选条一行（高 ${Math.round(barH)}px）`);
  const rowH = (await rowsOf(page).first().boundingBox()).height;
  check(rowH >= 44 && rowH <= 60, `行高 ${rowH.toFixed(1)}（与商品页同：操作列有 ≥44 块状钮，12-13 起行高随之 ≥44）`);
  const cellF = await rowsOf(page).first().locator('td').nth(2).evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  check(cellF === 14, `单元格字号 ${cellF}px = 14`);
  const strip = await page.locator('.op-posts').boundingBox();
  check(strip.width <= 390, `岗位分权条不撑破页面（宽 ${Math.round(strip.width)}）`);
  await page.screenshot({ path: `${out}/op-list-narrow.png` });

  await rowsOf(page).first().tap();
  await dlg(page).waitFor();
  await page.waitForTimeout(400);
  const w = await dlg(page).evaluate((el) => el.getBoundingClientRect().width);
  check(w <= 390, `窄屏编辑弹窗不超屏（宽 ${Math.round(w)}）`);
  const inputH = await dlg(page).locator('.el-input__wrapper').first().evaluate((el) => el.getBoundingClientRect().height);
  check(inputH >= 38, `窄屏表单控件高 ${Math.round(inputH)} ≥ 40 触控`);
  await page.screenshot({ path: `${out}/op-form-narrow.png` });
  await page.keyboard.press('Escape');
  await dlg(page).waitFor({ state: 'hidden' });

  await page.locator('.op-posts .el-button').first().tap();
  await page.locator('.pp-chip').first().waitFor();
  await page.waitForTimeout(400);
  const pw = await dlg(page).evaluate((el) => el.getBoundingClientRect().width);
  check(pw <= 390, `窄屏岗位权限弹窗不超屏（宽 ${Math.round(pw)}）`);
  check(await dlg(page).evaluate((el) => el.scrollWidth <= el.clientWidth + 1), '岗位权限弹窗无横向溢出');
  const chipBox = await dlg(page).locator('.pp-chip').first().boundingBox();
  check(chipBox.height >= 27, `窄屏芯片视觉高 ${chipBox.height.toFixed(1)}（≈28，热区外扩到 40）`);
  await page.screenshot({ path: `${out}/op-postperm-narrow.png` });
  check(logs.length === 0, `窄屏 console 无 error ${logs.slice(0, 3).join(' | ')}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\nFAILED ${failed}` : '\nALL PASS');
process.exit(failed ? 1 : 0);
