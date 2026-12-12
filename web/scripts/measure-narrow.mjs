// 窄屏实测量尺：390×844 / 820×1180 下销售订单列表的形态、行高、字号、按钮视觉高与热区、侧栏项高。
// 用法：node scripts/measure-narrow.mjs [前端地址] [后端地址]（对 main 与本分支各跑一次做前后对比）。
import { chromium } from 'playwright-core';
import { hitBox } from './hit.mjs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome', headless: true, args: ['--no-sandbox'] });
const f = (n) => (n == null ? '-' : Number(n).toFixed(0));

for (const [w, h] of [[390, 844], [820, 1180]]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await ctx.addInitScript(([t, u]) => { localStorage.setItem('zezong_token', t); localStorage.setItem('zezong_user', u); }, [login.token, login.user]);
  const page = await ctx.newPage();
  await page.goto(web + '/sales/orders');
  await page.waitForSelector('.zz-card, .el-table__body tbody tr');
  await page.waitForTimeout(400);
  const mode = await page.locator('.zz-applist').getAttribute('data-mode');
  const out = { 视口: `${w}×${h}`, 形态: mode };
  const sizeOf = async (sel, key) => {
    const l = page.locator(sel).first();
    if (!(await l.count())) return;
    const b = await hitBox(l);
    out[key] = `视觉 ${f(b.vis.w)}×${f(b.vis.h)} / 热区 ${f(b.hit.w)}×${f(b.hit.h)} / ${await l.evaluate((e) => getComputedStyle(e).fontSize)}`;
  };
  await sizeOf('.lfb-add', '新增主钮');
  await sizeOf('.lfb-chip', '筛选芯片');
  await sizeOf('.lfb-scan-btn', '扫码钮');
  if (mode === 'card') {
    await sizeOf('.zz-card', '卡片');
    await sizeOf('.zz-card .zz-op', '卡片操作钮');
    await sizeOf('.zz-card-title', '卡片标题');
  } else {
    await sizeOf('.el-table__body tbody tr', '表格行');
    await sizeOf('.el-table__header th', '表头');
    await sizeOf('.el-table__body tbody tr td:nth-child(3)', '单元格');
    const sc = page.locator('.zz-applist .el-table__body-wrapper .el-scrollbar__wrap').first();
    await sc.evaluate((e) => (e.scrollLeft = e.scrollWidth));
    await page.waitForTimeout(200);
    await sizeOf('.zz-applist tbody tr:first-child td.col-ops .zz-op', '表内操作钮');
  }
  await page.locator('.zz-fold').tap();
  await page.waitForTimeout(400);
  const nav = page.locator('.zz-nav-item, .zz-side .el-menu-item, .zz-side .el-sub-menu__title').first();
  out['侧栏一级项'] = `${f((await nav.boundingBox()).height)} 高 / ${await nav.evaluate((e) => getComputedStyle(e).fontSize)}`;
  const sales = page.locator('.zz-nav-item, .zz-side .el-sub-menu__title', { hasText: '销售' }).first();
  await sales.tap();
  await page.waitForTimeout(400);
  out['点「销售」后子菜单'] = (await page.locator('.zz-fly').count()) ? '右侧弹层' : (await page.locator('.zz-side .el-sub-menu.is-opened').count()) ? '侧栏内手风琴展开' : '?';
  console.log(JSON.stringify(out, null, 1));
  await ctx.close();
}
await browser.close();
