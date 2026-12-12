// 列表卡片化 e2e：窄屏 390×844 看到卡片并点卡进详情；宽屏 1920×1080 仍是表格、列配置不退化。
// 前置：后端（:8765，一次性数据目录 + seed-demo）与 `npm run dev`（:5173）已在跑。
// 用法：node scripts/e2e-cards.mjs [前端地址] [后端地址]   环境变量 CHROME_PATH 指向本机 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (
  await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome', headless: true, args: ['--no-sandbox'] });
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

async function open(viewport, path, extra = {}) {
  const ctx = await browser.newContext({ viewport, ...extra });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  await page.goto(web + path);
  return { ctx, page };
}

// ───── 窄屏 390×844（触屏） ─────
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/goods', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await page.waitForSelector('.zz-card');
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'card', '窄屏 商品列表为卡片模式');
  check((await page.locator('.zz-applist .el-table').count()) === 0, '窄屏 商品列表无表格');
  const cards = await page.locator('.zz-card').count();
  check(cards >= 3, `窄屏 商品卡片数量 ${cards}`);
  const box = await page.locator('.zz-card').first().boundingBox();
  check(box.height >= 56, `卡片高度 ${box.height.toFixed(0)}px ≥ 56`);
  const second = await page.locator('.zz-card').nth(1).boundingBox();
  check(Math.abs(second.y - (box.y + box.height) - 12) <= 1, `卡片间距 ${(second.y - box.y - box.height).toFixed(1)}px = 12`);
  check((await page.locator('.zz-card').first().locator('.zz-status').count()) === 1, '卡片带 1 个状态 Tag');
  check((await page.locator('.zz-card').first().locator('.zz-card-sub').count()) === 2, '卡片带 2 个副字段（+标题共 3 个）');
  check((await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)), '窄屏无横向滚动');
  const fold = await page.locator('.zz-fold').boundingBox();
  check(fold.width >= 44 && fold.height >= 44, `菜单钮热区 ${fold.width}×${fold.height} ≥ 44`);
  await page.screenshot({ path: `${out}/goods-390x844.png` });
  await page.locator('.zz-card').first().tap();
  await page.waitForSelector('.el-dialog');
  check((await page.locator('.el-dialog__title').innerText()) === '商品详情', '点商品卡 → 打开商品详情');
  await page.screenshot({ path: `${out}/goods-detail-390x844.png` });
  check((await page.locator('.el-dialog__footer', { hasText: '编辑' }).count()) === 1, '商品详情里有「编辑」入口（窄屏卡片无行内操作）');
  await page.locator('.el-dialog__footer button', { hasText: '关闭' }).tap();
  await page.locator('.zz-fold').tap();
  await page.locator('.zz-side.is-open').waitFor();
  await page.locator('.zz-side .el-menu-item', { hasText: '商品' }).waitFor();
  await page.screenshot({ path: `${out}/menu-drawer-390x844.png` });
  check(true, '窄屏侧栏为抽屉，点菜单钮可展开');
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await page.waitForSelector('.zz-card');
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'card', '窄屏 销售订单为卡片模式');
  await page.screenshot({ path: `${out}/sales-390x844.png` });
  const title = await page.locator('.zz-card').first().locator('.zz-card-title').innerText();
  await page.locator('.zz-card').first().tap();
  await page.waitForURL(/\/sales\/orders\/\d+$/);
  check(true, `点销售订单卡「${title}」→ 进入详情 ${new URL(page.url()).pathname}`);
  await page.waitForTimeout(600);
  check((await page.locator('.zz-tab', { hasText: '销售订单' }).count()) >= 1, '详情以标签页打开');
  await page.screenshot({ path: `${out}/sales-detail-390x844.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/customers', { hasTouch: true, isMobile: true });
  await page.waitForSelector('.zz-soon');
  check((await page.locator('.zz-soon-tag').innerText()) === '即将上线', '客户占位页显示「即将上线」');
  await page.screenshot({ path: `${out}/customers-soon-390x844.png` });
  await ctx.close();
}

// ───── 宽屏 1920×1080 ─────
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/goods');
  await page.waitForSelector('.zz-applist .el-table');
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', '宽屏 商品列表仍是表格');
  check((await page.locator('.zz-card').count()) === 0, '宽屏 无卡片');
  const heads = await page.locator('.el-table__header th .cell').allInnerTexts();
  const want = ['商品编号', '名称', '分类', '单位', '采购价', '销售价', '库存', '操作'];
  check(want.every((w) => heads.includes(w)), `商品表头完整：${heads.filter(Boolean).join(' / ')}`);
  check((await page.locator('.pl-tree').count()) === 1, '宽屏保留左侧分类树');
  await page.screenshot({ path: `${out}/goods-1920x1080.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table');
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', '宽屏 销售订单仍是表格');
  const heads = (await page.locator('.el-table__header th .cell').allInnerTexts()).map((t) => t.trim()).filter(Boolean);
  const want = ['单据编号', '序号', '业务日期', '单据备注', '状态', '客户名称', '订货金额', '出库仓库', '业务员', '订货数量', '收款金额', '操作'];
  check(JSON.stringify(heads) === JSON.stringify(want), `销售订单 12 列不退化：${heads.join(' / ')}`);
  const fixed = await page.locator('.el-table__fixed, .el-table-fixed-column--left').count();
  check(fixed > 0, '左冻结列仍在');
  await page.screenshot({ path: `${out}/sales-1920x1080.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table');
  await page.setViewportSize({ width: 800, height: 900 });
  await page.waitForSelector('.zz-card');
  check(true, '窗口缩到 <1024：表格即时切为卡片');
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.waitForSelector('.zz-applist .el-table');
  check(true, '窗口放回 ≥1024：卡片即时切回表格');
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
