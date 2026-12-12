// 字号/行高实测：登录取 token（不落盘），在 390×844 / 874×402 / 1440×900 下量关键元素 computed 值，输出 JSON。
// 用法：node scripts/measure-typography.mjs [前端地址] [后端地址]   CHROME_PATH 指向本机 Chrome
import { chromium } from 'playwright-core';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const login = await (
  await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败');

const PROBES = {
  home: [['body', 'body'], ['.zz-nav .el-menu-item,.zz-side .el-menu-item', '侧栏菜单项'], ['.zz-topbar', '顶栏'], ['.zz-tab', '标签页'], ['.home-card-title', '首页卡片标题'], ['.home-card-desc', '首页卡片说明'], ['.el-button:not(.is-link)', '按钮']],
  '/sales/orders': [['.zz-card-title', '卡片标题'], ['.zz-card-sub', '卡片副字段'], ['.zz-card-label', '卡片标签'], ['.el-table th.el-table__cell', '表头'], ['.el-table td.el-table__cell', '表格单元格'], ['.el-table__row', '表格行'], ['.lfb-chip', '筛选chip'], ['.el-input__inner', '输入框'], ['.zz-op', '表内操作钮'], ['.el-button:not(.is-link)', '按钮'], ['.zz-tab', '标签页']],
};
const VIEWS = [
  { name: '390x844', viewport: { width: 390, height: 844 }, mobile: true },
  { name: '874x402', viewport: { width: 874, height: 402 }, mobile: true },
  { name: '1440x900', viewport: { width: 1440, height: 900 }, mobile: false },
];

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true });
const out = {};
for (const v of VIEWS) {
  const ctx = await browser.newContext({ viewport: v.viewport, hasTouch: v.mobile, isMobile: v.mobile, deviceScaleFactor: 3 });
  await ctx.addInitScript(([t, u]) => { localStorage.setItem('zezong_token', t); localStorage.setItem('zezong_user', u); }, [login.token, login.user]);
  const page = await ctx.newPage();
  out[v.name] = {};
  for (const path of ['/', '/sales/orders']) {
    await page.goto(web + path);
    await page.waitForTimeout(1500);
    const probes = path === '/' ? PROBES.home : PROBES['/sales/orders'];
    out[v.name][path] = await page.evaluate((ps) => {
      const r = {};
      for (const [sel, label] of ps) {
        const el = document.querySelector(sel);
        if (!el) { r[label] = null; continue; }
        const cs = getComputedStyle(el);
        const b = el.getBoundingClientRect();
        r[label] = `${cs.fontSize} / lh ${cs.lineHeight} / h ${Math.round(b.height)}`;
      }
      r._textSizeAdjust = getComputedStyle(document.documentElement).webkitTextSizeAdjust;
      r._fontLevel = document.documentElement.getAttribute('data-font');
      return r;
    }, probes);
  }
  await page.screenshot({ path: `${process.env.E2E_OUT || '/tmp'}/measure-${v.name}.png` });
  await ctx.close();
}
await browser.close();
console.log(JSON.stringify(out, null, 2));
