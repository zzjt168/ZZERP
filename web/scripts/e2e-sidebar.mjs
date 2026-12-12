// 新版侧栏 = 管家婆全量菜单 + 旧版面板内嵌 e2e。
// 桌面 1440×900：20 个一级项齐全且顺序同管家婆；展开「销售」有「销售业务 / 销售报表」列标题；点旧版项 → /l/<id>，
// iframe 同源免登录、只露内容区（旧版顶栏/侧栏/标签全隐藏）；切标签再切回 iframe 不重载；刷新标签才重载；「+」开新增标签。
// 窄屏 390×844：抽屉 → 右侧弹层分列，点旧版项进内嵌页。
// 全量巡检（SWEEP=1，默认开）：把新版菜单里每个去重后的旧版项都在内嵌页打开一遍，统计「能开 / 落占位 / 报错」，写 JSON 到 E2E_OUT。
// 前置：后端起在一次性数据目录（见 README 销售订单一节），VITE_BASE=/web/ npm run build 后由后端 /web/ 托管，三者同源。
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

  // 成本调整单（库存组，仍是旧版内嵌）
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '库存' }).first().click();
  await sideItem(page, '成本调整单').first().click();
  await page.waitForURL('**/l/cost_adjust');
  const fr = await waitFrame(page, 'cost_adjust');
  const vis = await fr.evaluate(() => ({
    top: getComputedStyle(document.querySelector('.topbar')).display,
    side: getComputedStyle(document.querySelector('#side')).display,
    tabs: getComputedStyle(document.querySelector('#pageTabs')).display,
    login: getComputedStyle(document.querySelector('#loginPage')).display,
    on: document.querySelector('.panel.on').dataset.key,
    txt: document.querySelector('.panel.on').innerText.slice(0, 60),
  }));
  check(vis.top === 'none' && vis.side === 'none' && vis.tabs === 'none', `旧版壳隐藏：顶栏/侧栏/标签 ${vis.top}/${vis.side}/${vis.tabs}`);
  check(vis.login === 'none' && !!vis.on, `免登录直达面板：panel=${vis.on}「${vis.txt.replace(/\s+/g, ' ')}」`);
  const box = await page.locator('iframe[data-legacy="cost_adjust"]').boundingBox();
  const main = await page.locator('.zz-content').boundingBox();
  check(Math.abs(box.width - main.width) < 2 && Math.abs(box.height - main.height) < 2, `iframe 占满内容区 ${Math.round(box.width)}×${Math.round(box.height)}`);
  await page.screenshot({ path: `${out}/desktop-cost_adjust.png` });

  // 切标签不重载
  await fr.evaluate(() => { window.__keep = 'alive'; });
  await page.locator('.zz-tab', { hasText: '销售订单' }).click();
  await page.waitForURL('**/sales/orders');
  check(!(await page.locator('iframe[data-legacy="cost_adjust"]').isVisible()), '切走后 iframe 隐藏');
  await page.locator('.zz-tab', { hasText: '成本调整单' }).click();
  check((await frameOf(page, 'cost_adjust').evaluate(() => window.__keep)) === 'alive', '切回来 iframe 没重载（旧版里的状态还在）');
  // 刷新标签 → 重载
  await page.locator('.zz-tab', { hasText: '成本调整单' }).click({ button: 'right' });
  await page.locator('.zz-ctx div', { hasText: '刷新' }).click();
  await page.waitForTimeout(600);
  const fr2 = await waitFrame(page, 'cost_adjust');
  check((await fr2.evaluate(() => window.__keep)) !== 'alive', '右键「刷新」重载 iframe');

  // + 新增：成本调整单
  await sideItem(page, '成本调整单').first().hover();
  await sideItem(page, '成本调整单').first().locator('.zz-menu-plus').click();
  await page.waitForURL('**/l/cost_adjust/new');
  const frn = await waitFrame(page, 'cost_adjust');
  await page.waitForTimeout(1500);
  const tabsText = await page.locator('.zz-tab').allInnerTexts();
  check(tabsText.some((t) => t.includes('新增成本调整单')), `「+」开「新增成本调整单」标签：${tabsText.map((t) => t.trim()).join('/')}`);
  const newTxt = await frn.evaluate(() => document.body.innerText.slice(0, 200).replace(/\s+/g, ' '));
  await page.screenshot({ path: `${out}/desktop-cost_adjust-new.png` });
  console.log('     新增成本调整单内嵌页：', newTxt.slice(0, 100));

  // 关标签卸载 iframe
  await page.locator('.zz-tab', { hasText: '新增成本调整单' }).locator('.x').click();
  check((await page.locator('iframe[data-legacy="cost_adjust"]').count()) === 1, '关闭「新增成本调整单」标签后只剩 1 个成本调整单 iframe');

  // 报表组：分列
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '报表' }).first().click();
  const rcols = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item-group__title').allInnerTexts();
  check(rcols.join('|') === '进货|销售|库存|财务|业务报表', `报表分列：${rcols.join('|')}`);
  // 报表里的页面基本都迁成 Vue 页了；这里改用仍内嵌旧版的「分量盘点单」（库存分组）验证内嵌打开
  await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*库存\s*$/ }).first().click();
  await sideItem(page, '分量盘点单').first().scrollIntoViewIfNeeded();
  await sideItem(page, '分量盘点单').first().click();
  await page.waitForURL('**/l/batch_check');
  await waitFrame(page, 'batch_check');
  await page.screenshot({ path: `${out}/desktop-report.png` });

  // 概况 / 界面设置
  await sideItem(page, '概况').first().click();
  await page.waitForURL('**/l/overview');
  await waitFrame(page, 'overview');
  await page.locator('.zz-side .el-sub-menu__title', { hasText: '设置' }).first().click();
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
  await page.locator('.zz-fly .zz-fly-item', { hasText: '成本调整单' }).first().tap();
  await page.waitForURL('**/l/cost_adjust');
  check((await page.locator('.zz-side.is-open').count()) === 0 && (await page.locator('.zz-fly').count()) === 0, `${tag} 点子项 → 抽屉与弹层收起`);
  const fr = await waitFrame(page, 'cost_adjust');
  await page.waitForTimeout(1200);
  const shell = await fr.evaluate(() => ({
    top: getComputedStyle(document.querySelector('.topbar')).display,
    tabbar: getComputedStyle(document.querySelector('#mobileTabbar')).display,
    txt: document.body.innerText.slice(0, 80).replace(/\s+/g, ' '),
    sw: document.documentElement.scrollWidth,
    iw: window.innerWidth,
  }));
  check(shell.top === 'none' && shell.tabbar === 'none', `${tag} 窄屏内嵌页隐藏旧版顶栏/底栏：${shell.top}/${shell.tabbar}`);
  console.log(`     ${tag} 内嵌页宽 ${shell.iw} 内容宽 ${shell.sw}：${shell.txt}`);
  await page.screenshot({ path: `${out}/narrow-cost_adjust.png` });
  await page.locator('.zz-fold').tap();
  await page.locator('.zz-nav-item', { hasText: '报表' }).tap();
  const rcols = await page.locator('.zz-fly .zz-fly-col').allInnerTexts();
  check(rcols.length === 5, `${tag} 报表弹层 5 列标题：${rcols.join('|')}`);
  const flyBox = await page.locator('.zz-fly').boundingBox();
  check(flyBox.y >= 0 && flyBox.y + flyBox.height <= vp.h + 1, `${tag} 报表弹层不超视口（可滚动）：${Math.round(flyBox.y)}+${Math.round(flyBox.height)}`);
  check(errs.length === 0, `${tag} 无页面报错 ${errs.join(' | ')}`);
  await ctx.close();
}

// ───────── 全量巡检：每个旧版项都在内嵌页里打开一遍
if (SWEEP) {
  const { menuConfig } = await import('../src/config/menu.js');
  const seen = new Map();
  for (const m of menuConfig) {
    for (const c of m.children || [m]) {
      if (c.view || !c.legacy || seen.has(c.legacy)) continue;
      seen.set(c.legacy, { id: c.legacy, title: c.title, group: m.title });
    }
  }
  const SKIP = new Set(['absorb_gjp']);
  const results = [];
  const queue = [...seen.values()];
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [login.token, login.user]);
  const worker = async () => {
    for (let it = queue.shift(); it; it = queue.shift()) {
      if (SKIP.has(it.id)) {
        results.push({ ...it, status: 'skip', note: '会触发「吸收管家婆」覆盖本地库，不自动点' });
        continue;
      }
      const page = await ctx.newPage();
      const errs = [];
      page.on('pageerror', (e) => errs.push(e.message));
      let dialog = '';
      page.on('dialog', (d) => { dialog = d.message(); d.dismiss().catch(() => {}); });
      try {
        await page.goto(`${origin}/?embed=1#open=${encodeURIComponent(it.id)}`);
        await page.waitForSelector('html.zz-embed-ready', { state: 'attached', timeout: 15000 });
        await page.waitForTimeout(1200);
        const info = await page.evaluate(() => {
          const p = document.querySelector('.panel.on');
          const txt = (p ? p.innerText : '').replace(/\s+/g, ' ').trim();
          return { key: p && p.dataset.key, len: txt.length, txt: txt.slice(0, 80), stub: /已挂菜单|业务页后续接通|即将上线/.test(txt), login: getComputedStyle(document.querySelector('#loginPage')).display !== 'none' };
        });
        const status = info.login ? 'fail-login' : info.stub ? 'stub' : errs.length ? 'error' : info.len < 4 ? 'empty' : 'ok';
        results.push({ ...it, status, panel: info.key, text: info.txt, errs, dialog });
      } catch (e) {
        results.push({ ...it, status: 'fail', note: String(e.message).slice(0, 120), errs, dialog });
      }
      await page.close();
    }
  };
  await Promise.all([worker(), worker(), worker(), worker()]);
  await ctx.close();
  results.sort((a, b) => a.group.localeCompare(b.group, 'zh') || a.id.localeCompare(b.id));
  writeFileSync(`${out}/sweep.json`, JSON.stringify(results, null, 1));
  const by = (s) => results.filter((r) => r.status === s);
  console.log(`\n巡检 ${results.length} 个旧版面板：ok ${by('ok').length} / stub ${by('stub').length} / empty ${by('empty').length} / error ${by('error').length} / fail ${by('fail').length + by('fail-login').length} / skip ${by('skip').length}`);
  for (const s of ['stub', 'empty', 'error', 'fail', 'fail-login']) for (const r of by(s)) console.log(`  [${s}] ${r.group}/${r.title} (${r.id}) ${r.note || r.errs?.[0] || r.text || ''}`);
  check(by('fail').length + by('fail-login').length === 0, '每个旧版项都能在内嵌页里打开（无超时 / 无掉登录）');
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
