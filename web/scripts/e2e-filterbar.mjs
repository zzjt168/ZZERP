// 销售订单「0 张 / 筛选条占满手机」回归：列表必须有数据、窄屏筛选条一行、表格至少露出 5 行（含手机横屏）、
// 日期 / 状态 / 仓库收进「高级查询」抽屉（确定才生效、重置可清），≥1024 桌面仍是原来的标签条；加载失败要看得见。
// 前置：后端（:8765，一次性数据目录 + seed-demo.mjs）与 `npm run dev`（:5173）已在跑。会补灌订单到 ≥ 8 张（只写一次性库）。
// 用法：node scripts/e2e-filterbar.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { ADV_DRAWER, advChip, advConfirm, openAdv } from './lfb.mjs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const call = async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': login.token }, body: body ? JSON.stringify(body) : undefined })).json();

let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

// 后端接口本身：type=so 能列出订单（0 张不是接口问题）
{
  let rows = (await call('/api/erp/docs?type=so&limit=2000')).rows || [];
  for (let i = rows.length; i < 8; i++) {
    await call('/api/erp/docs', {
      type: 'so', partner: '演示客户（测试）', doc_date: '2026-11-02', warehouse: '默认仓', note: `FB 补灌 ${i}`, salesperson: login.user,
      lines: [{ sku: 'T-0001', product_name: '端子 2.54mm 公头', qty: 1, price: 0.5, unit: 'PCS', amount: 0.5 }],
    });
  }
  rows = (await call('/api/erp/docs?type=so&limit=2000')).rows || [];
  check(rows.length >= 8 && rows.every((r) => r.doc_type === 'so'), `/api/erp/docs?type=so → ${rows.length} 张订单`);
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome', headless: true, args: ['--no-sandbox'] });

async function open(viewport, { touch = true } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter')).forEach((k) => localStorage.removeItem(k));
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  return { ctx, page };
}

/** 完整露在表头下、合计栏上的表格行数 */
const visibleRows = (page) =>
  page.evaluate(() => {
    const pager = document.querySelector('.so-pager').getBoundingClientRect();
    const head = document.querySelector('.zz-applist .el-table__header-wrapper').getBoundingClientRect();
    return [...document.querySelectorAll('.zz-applist .el-table__body tr')]
      .map((r) => r.getBoundingClientRect())
      .filter((r) => r.top >= head.bottom - 1 && r.bottom <= pager.top + 1 && r.bottom <= innerHeight).length;
  });
const totalOf = async (page) => Number(((await page.locator('.so-total').innerText()).match(/当前筛选\s*(\d+)\s*张/) || [])[1]);

for (const [name, vp] of [['竖屏 390×844', { width: 390, height: 844 }], ['横屏 874×402', { width: 874, height: 402 }]]) {
  const { ctx, page } = await open(vp);
  await page.goto(web + '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table__body tr');
  await page.waitForTimeout(400);
  const n = await totalOf(page);
  check(n >= 8, `${name} 合计「当前筛选 ${n} 张」不为 0`);
  const lfb = (await page.locator('.lfb').boundingBox()).height;
  check(lfb <= 60 && (await page.locator('.lfb-chip').count()) === 0, `${name} 筛选条一行 ${lfb.toFixed(0)}px，条上无日期/状态/仓库标签`);
  const names = await page.locator('.lfb-row .el-button').allInnerTexts();
  check(names.length === 2 && names.some((t) => t.includes('新增订单')) && names.some((t) => t.includes('高级查询')), `${name} 条上只有：${names.join(' / ')}`);
  const rowH = await page.locator('.zz-applist .el-table__body tr').first().evaluate((e) => e.getBoundingClientRect().height);
  const vis = await visibleRows(page);
  // 竖屏：操作列有 ≥44 的块状钮，行高 ≥44；横屏矮视口（≤520）钮视觉回 28 + 伪元素热区 44，行高仍 35、≥5 行
  const landscape = vp.height <= 520;
  check(vis >= (landscape ? 5 : 8) && (landscape ? Math.abs(rowH - 35) <= 1 : rowH >= 44), `${name} 表格露出 ${vis} 行（行高 ${rowH.toFixed(0)}）`);
  const fs = await page.locator('.zz-applist .el-table__body td .cell').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  check(fs === 14, `${name} 表格正文字号 ${fs}px 不放大`);
  check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name} 无横向滚动`);
  await page.screenshot({ path: `${out}/filterbar-sale-${vp.width}x${vp.height}.png` });

  // 高级查询：草稿 → 确定才生效 → 徽标 + 回显标签；重置清空
  await openAdv(page);
  await advChip(page, '状态', '草稿').tap();
  check((await totalOf(page)) === n, `${name} 抽屉里点标签还没确定，列表不变`);
  await page.screenshot({ path: `${out}/filterbar-adv-${vp.width}x${vp.height}.png` });
  await advConfirm(page);
  await page.waitForTimeout(500);
  const drafts = await page.locator('.zz-applist .el-table__body .zz-status').allInnerTexts();
  check(drafts.length > 0 && drafts.every((t) => t.includes('草稿')) && (await totalOf(page)) < n, `${name} 确定后只剩草稿 ${drafts.length} 条`);
  check((await page.locator('.lfb-adv .lfb-badge').innerText()).trim() === '1' && (await page.locator('.lfb-tag').count()) === 1, `${name} 高级查询带徽标 1，回显 1 个标签`);
  await openAdv(page);
  await page.locator(`${ADV_DRAWER} .lfb-range-foot .el-button`, { hasText: '重置' }).tap();
  await advConfirm(page);
  await page.waitForTimeout(500);
  check((await totalOf(page)) === n && (await page.locator('.lfb-adv .lfb-badge').count()) === 0, `${name} 重置 + 确定 → 回到 ${n} 张，徽标消失`);
  await ctx.close();
}

// 加载失败要看得见（以前 0 张 + 满屏标签把报错挤到屏幕外）
{
  const { ctx, page } = await open({ width: 874, height: 402 });
  await page.route('**/api/erp/docs?**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: false, error: '模拟：会话失效' }) }));
  await page.goto(web + '/sales/orders');
  await page.waitForSelector('.so-table .el-alert');
  const al = await page.locator('.so-table .el-alert').boundingBox();
  check(al && al.y + al.height <= 402, `横屏 加载失败的红条在屏内（y=${al && al.y.toFixed(0)}）`);
  check((await page.locator('.so-total').innerText()).includes('加载失败'), '合计栏写「加载失败」而不是「0 张」');
  await ctx.close();
}

// ≥1024 桌面不回退：标签条照旧，没有「高级查询」按钮
for (const [w, h] of [[1024, 768], [1440, 900]]) {
  const { ctx, page } = await open({ width: w, height: h }, { touch: false });
  await page.goto(web + '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table__body tr');
  const tag = `桌面 ${w}×${h}`;
  check((await page.locator('.lfb-adv').count()) === 0, `${tag} 无「高级查询」按钮`);
  const groups = await page.locator('.lfb-group').allInnerTexts();
  check(groups.length === 3 && groups.some((t) => t.includes('日期')) && groups.some((t) => t.includes('状态')) && groups.some((t) => t.includes('仓库')), `${tag} 日期 / 状态 / 仓库标签仍在条上`);
  const btns = await page.locator('.lfb-row .el-button').allInnerTexts();
  check(['新增订单', '导出', '扫码'].every((t) => btns.some((b) => b.includes(t))), `${tag} 条上按钮：${btns.map((b) => b.trim()).join(' / ')}`);
  const rowH = await page.locator('.zz-applist .el-table__body tr').first().evaluate((e) => e.getBoundingClientRect().height);
  check(Math.abs(rowH - 35) <= 1, `${tag} 行高 ${rowH.toFixed(0)}`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
