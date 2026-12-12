// 销售订单列表窄屏（iPhone 横屏 844×390 / 竖屏 390×844）复现 + 验收：筛选条高度、表格是否露出数据行、API 返回条数。
// 前置：后端 :8765（本机库，密码关闭）与前端 dev（默认 :5199）已在跑。
// 用法：node scripts/repro-sale-list.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome；E2E_USER 账号（默认 体验演示）
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5199';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (
  await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: process.env.E2E_USER || '体验演示', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
});
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

for (const vp of [
  { name: 'landscape', w: 844, h: 390 },
  { name: 'portrait', w: 390, h: 844 },
]) {
  const ctx = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  const errs = [];
  const apis = [];
  page.on('pageerror', (e) => errs.push(e.message));
  page.on('response', async (r) => {
    if (r.url().includes('/api/erp/docs?')) {
      let n = -1;
      try {
        n = ((await r.json()).rows || []).length;
      } catch (_) {}
      apis.push(`${r.status()} rows=${n} ${decodeURIComponent(r.url().split('?')[1])}`);
    }
  });
  await page.goto(web + '/sales/orders');
  await page.waitForTimeout(2500);
  console.log(`--- ${vp.name} ${vp.w}x${vp.h}`);
  apis.forEach((a) => console.log('  api:', a));
  const info = await page.evaluate(() => {
    const r = (sel) => {
      const e = document.querySelector(sel);
      if (!e) return null;
      const b = e.getBoundingClientRect();
      return { top: Math.round(b.top), bottom: Math.round(b.bottom), h: Math.round(b.height) };
    };
    return {
      lfb: r('.lfb'),
      table: r('.so-table .el-table__body-wrapper'),
      pager: r('.so-pager'),
      rows: document.querySelectorAll('.so-table .el-table__body tr').length,
      visibleRows: [...document.querySelectorAll('.so-table .el-table__body tr')].filter((tr) => {
        const b = tr.getBoundingClientRect();
        const w = document.querySelector('.so-table .el-table__body-wrapper').getBoundingClientRect();
        return b.height > 0 && b.top >= w.top - 1 && b.bottom <= w.bottom + 1;
      }).length,
      total: (document.querySelector('.so-total') || {}).textContent || '',
      fs: getComputedStyle(document.querySelector('.lfb-chip, .lfb-btn') || document.body).fontSize,
    };
  });
  console.log('  ', JSON.stringify(info));
  await page.screenshot({ path: `${out}/sale-list-${vp.name}.png` });
  check(errs.length === 0, `${vp.name} 无 pageerror ${errs.join('|')}`);
  check(apis.some((a) => /rows=[1-9]/.test(a)), `${vp.name} API 返回订单行`);
  check(info.rows > 0, `${vp.name} 表格有数据行 (${info.rows})`);
  check(info.visibleRows >= (vp.h < 500 ? 3 : 8), `${vp.name} 首屏完整露出数据行 ≥ ${vp.h < 500 ? 3 : 8} (实际 ${info.visibleRows})`);
  check(!!info.lfb && info.lfb.h <= (vp.h < 500 ? 96 : 120), `${vp.name} 筛选条高度 ≤ ${vp.h < 500 ? 96 : 120} (实际 ${info.lfb && info.lfb.h})`);
  // 高级查询抽屉：默认收起；点「筛选」展开，日期/状态/仓库在里面；点「草稿」即时生效并回显标签
  check((await page.locator('.lfb-chip').count()) === 0, `${vp.name} 默认不铺日期/状态标签行`);
  await page.locator('.lfb-adv').tap();
  await page.locator('.lfb-adv-drawer .lfb-chip').first().waitFor();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${out}/sale-list-${vp.name}-drawer.png` });
  const chipFs = await page.locator('.lfb-adv-drawer .lfb-chip').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  check(chipFs === 14, `${vp.name} 抽屉标签字号 14 (实际 ${chipFs})`);
  await page.locator('.lfb-adv-drawer .lfb-group', { hasText: '状态' }).locator('.lfb-chip', { hasText: '草稿' }).tap();
  await page.waitForTimeout(1200);
  check((await page.locator('.lfb-tag:not(.lfb-tag-all)').count()) === 1, `${vp.name} 选「草稿」后顶部回显 1 个标签`);
  check(apis.some((a) => a.includes('status=draft')), `${vp.name} 选「草稿」后重新请求 status=draft`);
  await page.locator('.lfb-adv-drawer .el-button', { hasText: '完成' }).tap();
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${out}/sale-list-${vp.name}-filtered.png` });
  await ctx.close();
}
await browser.close();
process.exit(failed ? 1 : 0);
