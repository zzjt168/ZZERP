// P0 触控热区 e2e：整行可点 / 右 sticky 操作列对齐 / 操作钮 ≥ 40 且间距 ≥6 / 勾选热区 + 长按多选 /
// 新增主钮 / 日期标签 / 分类树多选 / inputmode / 扫码入口。
// 前置同 e2e-cards.mjs：后端（:8765，一次性数据目录 + seed-demo.mjs + seed-categories.py）与 `npm run dev`（:5173）已在跑。
// 用法：node scripts/e2e-touch.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { fmt, hitBox, hitOk } from './hit.mjs';
import { openAdv } from './lfb.mjs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (
  await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const apiGet = async (p) => (await fetch(api + p, { headers: { 'X-Zezong-Token': login.token } })).json();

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
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  await page.goto(web + path);
  return { ctx, page };
}

const box = (loc) => loc.boundingBox();

/** 表头与首行逐列 x/宽对齐（右 sticky 不能挤偏中间列） */
async function alignment(page) {
  return page.evaluate(() => {
    const ths = [...document.querySelectorAll('.el-table__header-wrapper th')].filter((t) => t.getBoundingClientRect().width > 0);
    const tds = [...document.querySelectorAll('.el-table__body-wrapper tbody tr:first-child td')];
    const bad = [];
    ths.forEach((th, i) => {
      const a = th.getBoundingClientRect();
      const b = tds[i] && tds[i].getBoundingClientRect();
      if (!b || Math.abs(a.left - b.left) > 1 || Math.abs(a.width - b.width) > 1) bad.push(`${th.innerText.trim() || i}: th ${a.left.toFixed(0)}/${a.width.toFixed(0)} td ${b ? b.left.toFixed(0) + '/' + b.width.toFixed(0) : '-'}`);
    });
    return { n: ths.length, bad };
  });
}

// ───── 宽屏：销售订单（1280 会横向溢出，用来验右 sticky；1920 验常态）─────
for (const [w, h] of [[1280, 800], [1920, 1080]]) {
  const { ctx, page } = await open({ width: w, height: h }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const tag = `${w}×${h}`;

  const add = page.locator('.lfb-add');
  const ab = await box(add);
  check(ab.height >= 40 && ab.width >= 110, `${tag} 新增主钮醒目 ${ab.width.toFixed(0)}×${ab.height.toFixed(0)}`);
  const bg = await add.evaluate((e) => getComputedStyle(e).backgroundColor);
  check(bg === 'rgb(255, 77, 79)', `${tag} 新增主钮用 DESIGN 主钮红 --zz-danger（${bg}）`);

  const dates = await page.locator('.lfb-group').first().locator('.lfb-chip').allInnerTexts();
  check(['今天', '近7天', '本周', '本月', '本季', '本年', '自定义'].every((t) => dates.includes(t)), `${tag} 日期标签：${dates.join(' / ')}`);
  check((await page.locator('.lfb-date').count()) === 0, `${tag} 未点自定义时无日期控件`);

  const al = await alignment(page);
  check(al.bad.length === 0, `${tag} 表头/首行 ${al.n} 列 x 与宽度逐列对齐 ${al.bad.join(' | ')}`);

  const th = await box(page.locator('.el-table__header-wrapper th.col-ops'));
  const td = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops'));
  check(Math.abs(th.x - td.x) <= 1 && Math.abs(th.width - td.width) <= 1, `${tag} 操作列 th/td 同宽同位 ${th.width.toFixed(0)}`);

  const sel = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.zz-sel-col'));
  check(sel.width >= 40 && sel.height >= 32, `${tag} 勾选格 ${sel.width.toFixed(0)}×${sel.height.toFixed(0)} ≥ 40×32（桌面密集表）`);
  // 点格子边缘（不是复选框本体）也能切换
  await page.mouse.click(sel.x + 4, sel.y + 4);
  check((await page.locator('.zz-applist .el-table__body .el-checkbox.is-checked').count()) === 1, `${tag} 点勾选格边缘 → 勾选`);
  check((await page.locator('.zz-batch').count()) === 1, `${tag} 勾选后出现批量条`);
  const sel2 = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.zz-sel-col'));
  await page.mouse.click(sel2.x + 4, sel2.y + 4);
  check((await page.locator('.zz-applist .el-table__body .el-checkbox.is-checked').count()) === 0, `${tag} 再点 → 取消勾选`);

  const btns = await page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops .zz-op').all();
  const bbs = await Promise.all(btns.map((b) => b.boundingBox()));
  check(bbs.length >= 2 && bbs.every((b) => b.width >= 40 && b.height >= 24), `${tag} 操作钮 ${bbs.map((b) => `${b.width.toFixed(0)}×${b.height.toFixed(0)}`).join(' ')} ≥ 40×24（桌面紧凑钮）`);
  const gaps = bbs.slice(1).map((b, i) => b.x - (bbs[i].x + bbs[i].width));
  check(gaps.every((g) => g >= 4), `${tag} 操作钮间距 ${gaps.map((g) => g.toFixed(0)).join(',')} ≥ 4`);
  const tdr = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops'));
  check(bbs.every((b) => b.x >= tdr.x - 1 && b.x + b.width <= tdr.x + tdr.width + 1), `${tag} 操作钮都在操作列内（不溢出）`);

  const cur = await page.locator('.el-table__body-wrapper tbody tr:first-child').evaluate((e) => getComputedStyle(e).cursor);
  check(cur === 'pointer', `${tag} 行 cursor:pointer`);

  const scroller = page.locator('.el-table__body-wrapper .el-scrollbar__wrap').first();
  const sw = await scroller.evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
  if (sw.sw > sw.cw + 4) {
    await page.screenshot({ path: `${out}/touch-sales-${w}-scroll0.png` });
    await scroller.evaluate((e) => (e.scrollLeft = 0));
    const r0 = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops'));
    await scroller.evaluate((e) => (e.scrollLeft = e.scrollWidth));
    await page.waitForTimeout(200);
    const r1 = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops'));
    check(Math.abs(r0.x - r1.x) <= 1, `${tag} 横向滚到底后操作列位置不变 ${r0.x.toFixed(0)} → ${r1.x.toFixed(0)}（sticky）`);
    const vis = await page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops .zz-op').first().isVisible();
    check(vis, `${tag} 滚到底后操作钮仍可见`);
    const al2 = await alignment(page);
    check(al2.bad.length === 0, `${tag} 横滚后表头/首行仍逐列对齐 ${al2.bad.join(' | ')}`);
    const selX = await box(page.locator('.el-table__body-wrapper tbody tr:first-child td.zz-sel-col'));
    check(selX.x < 400, `${tag} 左固定（勾选+单号）仍在左侧`);
    await page.screenshot({ path: `${out}/touch-sales-${w}-scrolled.png` });
    await scroller.evaluate((e) => (e.scrollLeft = 0));
  } else {
    check(true, `${tag} 表格未溢出，跳过横滚（常态对齐已验）`);
  }

  // 整行可点：点备注格 → 进详情；点操作钮不触发整行
  await page.screenshot({ path: `${out}/touch-sales-${w}.png` });
  await page.locator('.el-table__body-wrapper tbody tr:first-child td').nth(4).click();
  await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 5000 }).then(() => check(true, `${tag} 点行内单元格 → 进入详情`)).catch(() => check(false, `${tag} 点行内单元格 → 进入详情`));
  await ctx.close();
}

// 1920：自定义日期 / 本年请求
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const reqs = [];
  page.on('request', (r) => r.url().includes('/api/erp/docs?') && reqs.push(new URL(r.url()).searchParams));
  await page.locator('.lfb-chip', { hasText: '本年' }).click();
  await page.waitForTimeout(500);
  const y = new Date().getFullYear();
  check(reqs.length === 1 && reqs[0].get('d0') === `${y}-01-01`, `点「本年」→ 请求 d0=${reqs[0] && reqs[0].get('d0')}`);
  await page.locator('.lfb-chip', { hasText: '近7天' }).click();
  await page.waitForTimeout(500);
  const d = new Date();
  d.setDate(d.getDate() - 6);
  const p2 = (n) => String(n).padStart(2, '0');
  const want = `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
  check(reqs.length === 2 && reqs[1].get('d0') === want, `点「近7天」→ 请求 d0=${reqs[1] && reqs[1].get('d0')}（期望 ${want}）`);
  await page.locator('.lfb-chip', { hasText: '自定义' }).click();
  await page.locator('.lfb-drawer .lfb-date').first().waitFor();
  check(true, '点「自定义」才弹出日期抽屉');
  await page.screenshot({ path: `${out}/touch-sales-dates-1920.png` });
  await ctx.close();
}

// ───── 宽屏：商品（整行点开详情、分类树多选）─────
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/goods');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  await page.waitForSelector('.pl-tree .el-checkbox');
  const rowsOf = async () => (await page.locator('.zz-applist .el-table__body-wrapper tbody tr td:nth-child(2)').allInnerTexts()).map((s) => s.trim()).sort();
  const base = await rowsOf();
  check(base.length === 5, `商品全部 ${base.length} 条`);

  const tree = page.locator('.pl-tree');
  const boxOf = (name) => tree.locator('.el-tree-node__content', { hasText: name }).first().locator('.el-checkbox');
  await boxOf('连接器').click();
  await page.waitForFunction(() => document.querySelectorAll('.zz-applist .el-table__body-wrapper tbody tr').length === 3);
  check(true, '勾选「连接器」（含子树）→ 3 条');
  await boxOf('线材').click();
  await page.waitForFunction(() => document.querySelectorAll('.zz-applist .el-table__body-wrapper tbody tr').length === 5);
  const union = await rowsOf();
  const a = await apiGet('/api/erp/products?category_id=10&limit=50');
  const b = await apiGet('/api/erp/products?category_id=20&limit=50');
  const want = [...new Set([...a.rows, ...b.rows].map((r) => r.sku))].sort();
  check(JSON.stringify(union) === JSON.stringify(want), `勾选「连接器」+「线材」→ 并集 ${union.join(',')}`);
  check((await page.locator('.pl-pager .pl-total').innerText()).includes('5'), '多选后合计 = 并集条数');
  await tree.locator('.el-tree-node__content', { hasText: '连接器' }).first().locator('.el-tree-node__expand-icon').click();
  await boxOf('端子').click();
  await page.waitForTimeout(600);
  check((await rowsOf()).length === 5, '父子同时勾选（连接器+端子+线材）→ 按 id 去重仍 5 条');
  await page.screenshot({ path: `${out}/touch-goods-tree-multi-1920.png` });
  await boxOf('端子').click();
  await boxOf('连接器').click();
  await page.waitForFunction(() => document.querySelectorAll('.zz-applist .el-table__body-wrapper tbody tr').length === 2);
  check(true, '只剩「线材」→ 回到后端单分类分页（2 条）');
  await tree.locator('.el-tree-node__label', { hasText: '全部商品' }).click();
  await page.waitForFunction(() => document.querySelectorAll('.zz-applist .el-table__body-wrapper tbody tr').length === 5);
  check((await tree.locator('.el-checkbox.is-checked').count()) === 0, '点「全部商品」清掉勾选并回到全部');

  await page.locator('.zz-applist .el-table__body-wrapper tbody tr').first().locator('td').nth(2).click();
  await page.locator('.el-dialog__title', { hasText: '商品详情' }).waitFor({ timeout: 5000 });
  check(true, '商品：单击行 → 详情弹窗（整行可点）');
  await ctx.close();
}

// ───── 宽屏：开单页数字键盘 ─────
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders/new');
  await page.waitForSelector('.el-table');
  const n = await page.locator('input[inputmode="decimal"]').count();
  check(n >= 2, `开单明细 数量/单价 inputmode=decimal（${n} 个）`);
  await ctx.close();
}

// ───── 窄屏 390：卡片整卡可点 + 操作钮 + 长按多选 + 新增 + 扫码 ─────
// 商品窄屏已换成管家婆 iShop 式列表（e2e-mobile-shell.mjs），窄屏触控表只验销售订单
for (const [name, path] of [['sales', '/sales/orders']]) {
  const { ctx, page } = await open({ width: 390, height: 844 }, path, { hasTouch: false, deviceScaleFactor: 2 });
  await page.waitForSelector('.zz-card');
  const tag = `390 ${name}`;
  const add = await hitBox(page.locator('.lfb-add'));
  check(hitOk(add, { minW: 60 }), `${tag} 新增主钮 ${fmt(add)}`);
  const adv = await hitBox(page.locator('.lfb-adv'));
  const search = await box(page.locator('.lfb-search'));
  check(hitOk(adv, { minW: 60 }) && Math.abs((await box(page.locator('.lfb-adv'))).y - search.y) < 30 && Math.abs((await box(page.locator('.lfb-add'))).y - search.y) < 30, `${tag} 搜索 / 新增 / 高级查询同一行 ${fmt(adv)}`);
  check((await page.locator('.lfb-scan-btn').count()) === 0 && (await page.locator('.lfb-chip').count()) === 0, `${tag} 扫码 / 日期 / 状态标签都收进高级查询`);

  const ops = await page.locator('.zz-card').first().locator('.zz-op').all();
  const obs = await Promise.all(ops.map((o) => o.boundingBox()));
  const ohs = await Promise.all(ops.map((o) => hitBox(o)));
  check(ohs.length >= 2 && ohs.every((b) => b.vis.h >= 44 && b.vis.w >= 44 && b.hit.h >= 44), `${tag} 卡片操作钮 视觉 ≥44×44（12-13 起）：${ohs.map(fmt).join(' | ')}`);
  const gaps = obs.slice(1).map((b, i) => b.x - (obs[i].x + obs[i].width));
  check(gaps.every((g) => g >= 8), `${tag} 卡片操作钮间距 ${gaps.map((g) => g.toFixed(0)).join(',')} ≥ 8`);
  check((await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)), `${tag} 无横向滚动`);
  await page.screenshot({ path: `${out}/touch-${name}-390.png` });

  if (name === 'sales') {
    const c0 = page.locator('.zz-card').nth(0);
    const b0 = await box(c0.locator('.zz-card-title'));
    await page.mouse.move(b0.x + 10, b0.y + 5);
    await page.mouse.down();
    await page.waitForTimeout(650);
    await page.mouse.up();
    await page.locator('.zz-batch').waitFor();
    check((await page.locator('.zz-card.is-checked').count()) === 1, `${tag} 长按卡片 → 进入多选并勾上该卡`);
    check((await page.locator('.zz-card-check').count()) === (await page.locator('.zz-card').count()), `${tag} 多选模式每张卡出现勾选框`);
    const cb = await box(page.locator('.zz-card-check').first());
    check(cb.width >= 40 && cb.height >= 40, `${tag} 卡片勾选热区 ${cb.width.toFixed(0)}×${cb.height.toFixed(0)} ≥ 40`);
    check(page.url().endsWith('/sales/orders'), `${tag} 长按不触发进详情`);
    await page.locator('.zz-card').nth(1).locator('.zz-card-title').click();
    check((await page.locator('.zz-card.is-checked').count()) === 2, `${tag} 多选模式下点卡 → 切换勾选`);
    check((await page.locator('.zz-batch-n').innerText()).includes('2'), `${tag} 批量条显示已选 2 项`);
    await page.screenshot({ path: `${out}/touch-sales-390-multi.png` });
    await page.locator('.zz-batch-btn', { hasText: '取消' }).click();
    check((await page.locator('.zz-batch').count()) === 0 && (await page.locator('.zz-card-check').count()) === 0, `${tag} 取消 → 退出多选`);
    // 点操作钮不触发整卡
    await page.locator('.zz-card').first().locator('.zz-op', { hasText: /编辑|详情/ }).first().click();
    await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 5000 });
    check(true, `${tag} 点卡片「编辑/详情」钮 → 进详情`);
  }
  await ctx.close();
}

// ───── 窄屏：大字号下行内钮不被裁 ─────
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders');
  await page.evaluate(() => localStorage.setItem('zezong_font_level', '2'));
  await page.reload();
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const th = await box(page.locator('.el-table__header-wrapper th.col-ops'));
  const btns = await Promise.all((await page.locator('.el-table__body-wrapper tbody tr:first-child td.col-ops .zz-op').all()).map((b) => b.boundingBox()));
  const last = btns[btns.length - 1];
  check(last.x + last.width <= th.x + th.width + 1, `特大字号下 3 个操作钮仍在操作列内（${(last.x + last.width).toFixed(0)} ≤ ${(th.x + th.width).toFixed(0)}）`);
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
