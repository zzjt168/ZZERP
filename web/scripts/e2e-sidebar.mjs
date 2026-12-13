// 新版侧栏 = 管家婆全量菜单 e2e（第十三批后：内嵌旧版 = 0，所有菜单项都是 Vue 页）。
// 桌面 1440×900：19 个一级项齐全且顺序同管家婆；展开「销售」有「销售业务 / 销售报表」列标题；库存「数据处理」的成本重算 / 结存、
// 设置「其他管理」的数据备份/还原 / 系统初始化、概况都是 Vue 页（无 iframe）；「+」直达 Vue 弹窗。
// 窄屏 390×844：抽屉 → 右侧弹层分列，点子项进 Vue 页，无横向溢出。
// 全量巡检（SWEEP=1，默认开）：把新版菜单里每个去重后的菜单项都打开一遍，断言：页面渲染出内容、没有 iframe、没有「已挂菜单」占位、无页面报错。
// 前置：后端起在一次性数据目录，VITE_BASE=/web/ npm run build 后由后端 /web/ 托管，三者同源。
// 用法：node scripts/e2e-sidebar.mjs [站点根，默认 http://127.0.0.1:8765]   CHROME_PATH 指向 Chrome；E2E_OUT 输出目录
import { chromium } from 'playwright-core';
import { mkdirSync, writeFileSync } from 'node:fs';

const origin = process.argv[2] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || '/tmp/zz-sidebar-out';
mkdirSync(out, { recursive: true });
const SWEEP = process.env.SWEEP !== '0';

const login = await (
  await fetch(`${origin}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: process.env.USER_NAME || '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
  args: ['--no-sandbox'],
});
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

async function open(viewport, path, touch = false) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(origin + path);
  return { ctx, page, errs };
}

const sideItem = (page, title) => page.locator('.zz-side .el-menu-item:visible').filter({ hasText: new RegExp(`^\\s*${title}\\s*$`) });
const frameOf = (page, id) => page.frames().find((f) => f.url().includes('embed=1') && f.url().includes(`open=${id}`));
async function waitFrame(page, id) {
  await page.locator(`iframe[data-legacy="${id}"]`).first().waitFor({ state: 'attached' });
  let f;
  for (let i = 0; i < 60 && !f; i++) {
    f = frameOf(page, id);
    if (!f) await page.waitForTimeout(100);
  }
  if (!f) throw new Error('没找到内嵌 frame ' + id);
  await f.waitForSelector('html.zz-embed-ready', { state: 'attached', timeout: 15000 });
  return f;
}

// ───────── 桌面
{
  const { ctx, page, errs } = await open({ width: 1440, height: 900 }, '/web/');
  await page.locator('.zz-side > .el-menu').waitFor();
  const tops = await page.locator('.zz-side > .el-menu > li > .el-sub-menu__title, .zz-side > .el-menu > .el-menu-item').allInnerTexts();
  const want = ['首页', '常用', '概况', '商品', '客户', '进货', '销售', '库存', '财务', '报表', '档案', '设置', '服务', '会员', '网店', '组装', '短信', '信息', 'AI智管'];
  check(JSON.stringify(tops.map((t) => t.trim())) === JSON.stringify(want), `桌面一级项（陈犇岗位）：${tops.map((t) => t.trim()).join(' / ')}`);
  const resp = await (await fetch(`${origin}/api/erp/menu`, { headers: { 'X-Zezong-Token': login.token } })).json();
  const backendTops = (resp.menu || []).map((n) => n.title);
  check(backendTops.every((t) => tops.map((x) => x.trim()).includes(t)), `与旧版后端菜单同权限：旧版一级 ${backendTops.join('/')} 全在新版`);

  await page.locator('.zz-side .el-sub-menu__title', { hasText: '销售' }).first().click();
  const colTitles = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item-group__title').allInnerTexts();
  check(colTitles.join('|') === '销售业务|销售报表', `销售展开有列标题：${colTitles.join('|')}`);
  const items = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item').allInnerTexts();
  check(['销售订单', '销售单', '销售退货单', '收款单', '退换货率设置', '合同盖章new', '客户对账', '销售分析', '销售订单执行表'].every((t) => items.some((x) => x.includes(t))), `销售项：${items.map((x) => x.trim()).join('/')}`);
  const fs = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  check(fs === 14, `菜单项字号仍 14px（${fs}）`);

  // 销售订单：Vue 页直达
  await sideItem(page, '销售订单').first().click();
  await page.waitForURL('**/sales/orders');
  check((await page.locator('iframe.zz-legacy-frame:visible').count()) === 0, '销售订单是 Vue 页，没有 iframe');

  // 库存「数据处理」：成本重算 / 结存都是 Vue 页（第十三批）
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '库存' }).first().click();
  await sideItem(page, '成本重算').first().scrollIntoViewIfNeeded();
  await sideItem(page, '成本重算').first().click();
  await page.waitForURL('**/stock/cost-recalc');
  await page.locator('[data-cost-recalc]').waitFor();
  check((await page.locator('iframe.zz-legacy-frame').count()) === 0, '成本重算是 Vue 页，没有内嵌旧版 iframe');
  await page.screenshot({ path: `${out}/desktop-cost_recalc.png` });
  await page.locator('.zz-tab', { hasText: '销售订单' }).click();
  await page.waitForURL('**/sales/orders');
  await page.locator('.zz-tab', { hasText: '成本重算' }).click();
  await page.locator('[data-cost-recalc]').waitFor();
  check(true, '切标签后再切回成本重算页');

  // + 新增：成本调整单是 Vue 页（草稿 + 确认），「+」进列表并弹出新增弹窗
  await sideItem(page, '成本调整单').first().hover();
  await sideItem(page, '成本调整单').first().locator('.zz-menu-plus').click();
  await page.waitForURL('**/stock/cost-adjust**');
  await page.locator('.el-dialog:visible').first().waitFor();
  check((await page.locator('iframe.zz-legacy-frame').count()) === 0, '「+」新增成本调整单是 Vue 弹窗');
  await page.keyboard.press('Escape');

  // 关标签
  await page.locator('.zz-tab', { hasText: '成本重算' }).locator('.x').click();
  check((await page.locator('.zz-tab', { hasText: '成本重算' }).count()) === 0, '关闭「成本重算」标签');

  // 报表组：分列
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '报表' }).first().click();
  const rcols = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item-group__title').allInnerTexts();
  check(rcols.join('|') === '进货|销售|库存|财务|业务报表', `报表分列：${rcols.join('|')}`);
  await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*库存\s*$/ }).first().click();
  await sideItem(page, '结存').first().scrollIntoViewIfNeeded();
  await sideItem(page, '结存').first().click();
  await page.waitForURL('**/stock/closing');
  await page.locator('[data-closing]').waitFor();
  await page.screenshot({ path: `${out}/desktop-report.png` });

  // 概况 / 设置「其他管理」 / 界面设置
  await sideItem(page, '概况').first().click();
  await page.waitForURL('**/overview');
  await page.locator('[data-overview]').waitFor();
  check((await page.locator('iframe.zz-legacy-frame').count()) === 0, '概况是 Vue 页，没有 iframe');
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '设置' }).first().click();
  await sideItem(page, '数据备份/还原').first().click();
  await page.waitForURL('**/settings/backup');
  await page.locator('[data-backup]').waitFor();
  await sideItem(page, '系统初始化').first().click();
  await page.waitForURL('**/settings/init');
  await page.locator('[data-init]').waitFor();
  await sideItem(page, '界面设置（字号）').first().click();
  await page.waitForURL('**/settings');
  check(errs.length === 0, `桌面无页面报错 ${errs.join(' | ')}`);
  await ctx.close();
}

// ───────── 窄屏
for (const vp of [{ w: 390, h: 844 }]) {
  const { ctx, page, errs } = await open({ width: vp.w, height: vp.h }, '/web/', true);
  const tag = `[${vp.w}×${vp.h}]`;
  await page.locator('.zz-fold').tap();
  await page.locator('.zz-nav-item').first().waitFor();
  const tops = (await page.locator('.zz-nav-item').allInnerTexts()).map((t) => t.trim());
  check(tops.includes('进货') && tops.includes('财务') && tops.includes('档案') && tops.includes('AI智管'), `${tag} 抽屉一级项：${tops.join('/')}`);
  const navH = (await page.locator('.zz-nav-item').first().boundingBox()).height;
  check(navH <= 44, `${tag} 一级项高度 ${navH}（管家婆量级，不放大）`);
  await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
  const fly = page.locator('.zz-fly');
  await fly.waitFor();
  const cols = await fly.locator('.zz-fly-col').allInnerTexts();
  check(cols.join('|') === '销售业务|销售报表', `${tag} 弹层分列：${cols.join('|')}`);
  const fsz = await fly.locator('.zz-fly-item').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  check(fsz === 14, `${tag} 弹层子项字号 ${fsz}`);
  const plus = await fly.locator('.zz-fly-add').count();
  check(plus >= 4, `${tag} 弹层里有 ${plus} 个「+ 新增」（销售订单/销售单/销售退货单/销售单）`);
  await page.screenshot({ path: `${out}/narrow-fly-sales.png` });
  await page.keyboard.press('Escape').catch(() => {});
  await page.locator('.zz-nav-item', { hasText: '库存' }).tap();
  await page.locator('.zz-fly').waitFor();
  await page.locator('.zz-fly .zz-fly-item', { hasText: '成本重算' }).first().tap();
  await page.waitForURL('**/stock/cost-recalc');
  check((await page.locator('.zz-side.is-open').count()) === 0 && (await page.locator('.zz-fly').count()) === 0, `${tag} 点子项 → 抽屉与弹层收起`);
  await page.locator('[data-cost-recalc]').waitFor();
  await page.waitForTimeout(800);
  const dims = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth, frames: document.querySelectorAll('iframe').length }));
  check(dims.sw <= dims.iw && dims.frames === 0, `${tag} 成本重算窄屏无横向溢出、无 iframe（${dims.sw}/${dims.iw}）`);
  await page.screenshot({ path: `${out}/narrow-cost_recalc.png` });
  await page.locator('.zz-fold').tap();
  await page.locator('.zz-nav-item', { hasText: '报表' }).tap();
  const rcols = await page.locator('.zz-fly .zz-fly-col').allInnerTexts();
  check(rcols.length === 5, `${tag} 报表弹层 5 列标题：${rcols.join('|')}`);
  const flyBox = await page.locator('.zz-fly').boundingBox();
  check(flyBox.y >= 0 && flyBox.y + flyBox.height <= vp.h + 1, `${tag} 报表弹层不超视口（可滚动）：${Math.round(flyBox.y)}+${Math.round(flyBox.height)}`);
  check(errs.length === 0, `${tag} 无页面报错 ${errs.join(' | ')}`);
  await ctx.close();
}

// ───────── 全量巡检：每个菜单项都打开一遍
if (SWEEP) {
  const { menuConfig, routeItems } = await import('../src/config/menu.js');
  const all = menuConfig.flatMap((m) => m.children || [m]);
  check(all.filter((c) => !c.view && c.id !== 'home').length === 0, '菜单里没有内嵌旧版项（0 个）');
  const paths = routeItems().filter((c) => c.view && c.path !== '/').map((c) => ({ path: c.path, title: c.title }));
  const results = [];
  const queue = [...paths];
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [login.token, login.user]);
  const worker = async () => {
    for (let it = queue.shift(); it; it = queue.shift()) {
      const page = await ctx.newPage();
      const errs = [];
      page.on('pageerror', (e) => errs.push(e.message));
      try {
        await page.goto(`${origin}/web${it.path}`, { waitUntil: 'domcontentloaded' });
        await page.locator('.zz-page, .so, .soe, .home').first().waitFor({ timeout: 15000 });
        await page.waitForTimeout(500);
        const info = await page.evaluate(() => {
          const el = document.querySelector('.zz-content') || document.body;
          const txt = el.innerText.replace(/\s+/g, ' ').trim();
          return { len: txt.length, txt: txt.slice(0, 60), stub: /已挂菜单|业务页后续接通|即将上线/.test(txt), frames: document.querySelectorAll('iframe').length, login: !!document.querySelector('.login, .zz-login') };
        });
        const status = info.login ? 'fail-login' : info.frames ? 'iframe' : info.stub ? 'stub' : errs.length ? 'error' : info.len < 4 ? 'empty' : 'ok';
        results.push({ ...it, status, text: info.txt, errs });
      } catch (e) {
        results.push({ ...it, status: 'fail', note: String(e.message).slice(0, 120), errs });
      }
      await page.close();
    }
  };
  await Promise.all([worker(), worker(), worker(), worker()]);
  await ctx.close();
  results.sort((a, b) => a.path.localeCompare(b.path));
  writeFileSync(`${out}/sweep.json`, JSON.stringify(results, null, 1));
  const by = (s) => results.filter((r) => r.status === s);
  console.log(`\n巡检 ${results.length} 个菜单页：ok ${by('ok').length} / iframe ${by('iframe').length} / stub ${by('stub').length} / empty ${by('empty').length} / error ${by('error').length} / fail ${by('fail').length + by('fail-login').length}`);
  for (const s of ['iframe', 'stub', 'empty', 'error', 'fail', 'fail-login']) for (const r of by(s)) console.log(`  [${s}] ${r.title} (${r.path}) ${r.note || r.errs?.[0] || r.text || ''}`);
  check(results.length > 0 && by('ok').length === results.length, `每个菜单页都能直接打开、无 iframe / 占位 / 报错（${by('ok').length}/${results.length}）`);
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
