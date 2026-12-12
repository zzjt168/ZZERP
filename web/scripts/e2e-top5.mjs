// 触控 Top5 + 2 风险 e2e（12-13）：
//  1 整行可点 + 操作列右 sticky（平板内联块状钮 / 手机「操作」钮 + 底部面板）  2 行内操作钮 ≥44×44、间距 ≥8、有背景块
//  3 开单页窄屏保存栏 sticky 底部、钮 ≥44、文案无 (Esc)/(F2)  4 底部 Tab + 添加到主屏幕引导  5 数量/单价 +/- 与 1/5/10/整箱
//  风险：新建单本机草稿自动保存与恢复；商品列表不再显示「管家婆」。桌面 ≥1024 不回退。
// 前置：后端（一次性数据目录 + seed-demo + seed-categories，且 T-0001 有「箱」换算 100、T-0002/H-0003 有 gjp_id）与 `npm run dev` 已在跑。
// 用法：node scripts/e2e-top5.mjs [前端地址] [后端地址]   CHROME_PATH 指向 Chrome；E2E_OUT 截图目录。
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

async function open(viewport, path, { view = 'table', fresh = true } = {}) {
  const touch = viewport.width < 1024;
  const ctx = await browser.newContext({ viewport, hasTouch: touch, isMobile: touch });
  await ctx.addInitScript(([t, u, v, f]) => {
    if (sessionStorage.getItem('__seeded')) return;
    sessionStorage.setItem('__seeded', '1');
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:list-view', v);
    if (f) Object.keys(localStorage).filter((k) => k.startsWith('zz:order-draft:') || k === 'zz:a2hs-dismissed').forEach((k) => localStorage.removeItem(k));
  }, [login.token, login.user, view, fresh]);
  const page = await ctx.newPage();
  page.on('dialog', (d) => d.accept());
  await page.goto(web + path);
  return { ctx, page };
}

const box = async (loc) => loc.evaluate((el) => {
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return { x: r.x, y: r.y, w: r.width, h: r.height, r: r.right, b: r.bottom, bg: cs.backgroundColor, text: el.innerText };
});
const gapsOk = (boxes, min = 8) => boxes.every((b, i) => i === 0 || Math.max(b.x - boxes[i - 1].r, b.y - boxes[i - 1].b) >= min - 0.5);
const transparent = (bg) => bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent';

/* ───────── 1/2 平板 820：操作列右 sticky、内联块状钮 ───────── */
{
  const { ctx, page } = await open({ width: 820, height: 1180 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const row = page.locator('.zz-applist .el-table__body tr').first();
  const btns = row.locator('td.col-ops .zz-op');
  const bs = [];
  for (let i = 0; i < (await btns.count()); i++) bs.push(await box(btns.nth(i)));
  check(bs.length >= 2, `820 平板：首行操作钮 ${bs.length} 个（内联块状钮）`);
  check(bs.every((b) => b.w >= 44 && b.h >= 44), `820 平板：操作钮 ≥44×44（${bs.map((b) => `${b.w.toFixed(0)}x${b.h.toFixed(0)}`).join(' ')}）`);
  check(gapsOk(bs, 8), `820 平板：操作钮间距 ≥8`);
  check(bs.every((b) => !transparent(b.bg)), `820 平板：操作钮有背景块（${bs[0] && bs[0].bg}）`);
  const sticky = await page.evaluate(() => {
    const w = document.querySelector('.zz-applist .el-table__body-wrapper .el-scrollbar__wrap') || document.querySelector('.zz-applist .el-scrollbar__wrap');
    const td = document.querySelector('.zz-applist .el-table__body tr td.col-ops');
    const before = td.getBoundingClientRect().left;
    const max = w.scrollWidth - w.clientWidth;
    w.scrollLeft = max;
    const atEnd = td.getBoundingClientRect().left;
    w.scrollLeft = 0;
    const atStart = td.getBoundingClientRect().left;
    return { max, before, atEnd, atStart, vw: innerWidth, right: td.getBoundingClientRect().right };
  });
  check(sticky.max > 0 && Math.abs(sticky.atEnd - sticky.atStart) < 1 && sticky.right <= sticky.vw + 1, `820 平板：横滑到底/回头，操作列位置不变（${sticky.atStart.toFixed(0)}→${sticky.atEnd.toFixed(0)}）且在视口内`);
  // 整行可点：点日期格（非链接、非操作列）进详情
  await row.locator('td', { hasText: /^2026-12-\d\d$/ }).first().click();
  await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 5000 }).then(
    () => check(true, '820 平板：点行内非链接格 → 进详情（整行可点）'),
    () => check(false, '820 平板：点行内非链接格 → 进详情（整行可点）'),
  );
  await ctx.close();
}

/* ───────── 1/2 手机 390：sticky「操作」钮 + 底部面板；卡片内联块状钮 ───────── */
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const op = page.locator('.zz-applist .el-table__body tr').first().locator('td.col-ops .zz-ops-open');
  const b0 = await box(op);
  check(b0.w >= 44 && b0.h >= 44 && !transparent(b0.bg), `390 手机：sticky「操作」钮 ${b0.w.toFixed(0)}x${b0.h.toFixed(0)} 有背景（${b0.bg}）`);
  check(b0.r <= 390 + 1, '390 手机：「操作」钮在首屏视口内（不用横滑到底）');
  const sc = await page.evaluate(() => {
    const w = document.querySelector('.zz-applist .el-scrollbar__wrap');
    const td = document.querySelector('.zz-applist .el-table__body tr td.col-ops');
    const a = td.getBoundingClientRect().left;
    w.scrollLeft = w.scrollWidth;
    return { max: w.scrollWidth - w.clientWidth, a, b: td.getBoundingClientRect().left };
  });
  check(Math.abs(sc.a - sc.b) < 1, `390 手机：横滑后「操作」列位置不变（${sc.a.toFixed(0)}→${sc.b.toFixed(0)}）`);
  await page.screenshot({ path: `${out}/top5-phone-table.png` });
  await op.click();
  await page.waitForSelector('.ras-drawer .zz-op');
  const sb = [];
  const sheetBtns = page.locator('.ras-drawer .ras-body .el-button');
  for (let i = 0; i < (await sheetBtns.count()); i++) sb.push(await box(sheetBtns.nth(i)));
  check(sb.length >= 3 && sb.every((b) => b.h >= 44 && b.w >= 44), `390 手机：操作面板 ${sb.length} 个钮均 ≥44×44`);
  check(gapsOk(sb, 8), '390 手机：面板钮间距 ≥8');
  await page.screenshot({ path: `${out}/top5-phone-sheet.png` });
  await page.locator('.ras-drawer .zz-op', { hasText: '编辑' }).first().click();
  await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 5000 }).then(
    () => check(true, '390 手机：面板里点「编辑」→ 进详情且面板收起'),
    () => check(false, '390 手机：面板里点「编辑」→ 进详情且面板收起'),
  );
  await ctx.close();

  const c = await open({ width: 390, height: 844 }, '/sales/orders', { view: 'card' });
  await c.page.waitForSelector('.zz-card');
  const cb = [];
  const cbtn = c.page.locator('.zz-card').first().locator('.zz-card-ops .zz-op');
  for (let i = 0; i < (await cbtn.count()); i++) cb.push(await box(cbtn.nth(i)));
  check(cb.length >= 2 && cb.every((b) => b.h >= 44 && b.w >= 44 && !transparent(b.bg)), `390 卡片：底栏操作钮 ≥44×44 有背景（${cb.map((b) => `${b.w.toFixed(0)}x${b.h.toFixed(0)}`).join(' ')}）`);
  check(gapsOk(cb, 8), '390 卡片：底栏操作钮间距 ≥8');
  await c.page.screenshot({ path: `${out}/top5-phone-card.png` });
  await c.ctx.close();
}

/* ───────── 商品列表：同样 sticky 操作；不显示「管家婆」 ───────── */
{
  const { ctx, page } = await open({ width: 820, height: 1180 }, '/goods');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const txt = await page.locator('body').innerText();
  check(!txt.includes('管家婆'), '820 商品列表：页面文本不含「管家婆」');
  const ops = page.locator('.zz-applist .el-table__body tr').first().locator('td.col-ops .zz-op');
  const bb = await box(ops.first());
  check(bb.h >= 44 && bb.w >= 44, `820 商品列表：操作钮 ≥44×44（${bb.w.toFixed(0)}x${bb.h.toFixed(0)}）`);
  await ctx.close();
  const c = await open({ width: 390, height: 844 }, '/goods', { view: 'card' });
  await c.page.waitForSelector('.zz-card');
  const t2 = await c.page.locator('body').innerText();
  check(!t2.includes('管家婆'), '390 商品卡片：页面文本不含「管家婆」');
  await c.ctx.close();
  const d = await open({ width: 1280, height: 800 }, '/goods');
  await d.page.waitForSelector('.zz-applist .el-table tbody tr');
  check(!(await d.page.locator('body').innerText()).includes('管家婆'), '1280 商品列表：页面文本不含「管家婆」');
  await d.ctx.close();
}

/* ───────── 第三批新页（操作员 / 档案 / 分类）也走 44/8 + sticky 操作列 ───────── */
for (const [path, name] of [['/operators', '操作员'], ['/archives/warehouse', '仓库档案'], ['/archives/customer-category', '客户分类'], ['/goods/unit', '商品单位档案'], ['/goods/brand', '商品品牌档案']]) {
  const t = await open({ width: 820, height: 1180 }, path);
  await t.page.waitForSelector('.zz-applist .el-table__body tr', { timeout: 15000 }).catch(() => {});
  const rows = await t.page.locator('.zz-applist .el-table__body tr').count();
  if (!rows) { check(false, `820 ${name}：没有数据行可验`); await t.ctx.close(); continue; }
  const ops = t.page.locator('.zz-applist .el-table__body tr').first().locator('td.col-ops .zz-op');
  const bs = [];
  for (let i = 0; i < (await ops.count()); i++) bs.push(await box(ops.nth(i)));
  check(bs.length >= 1 && bs.every((b) => b.w >= 44 && b.h >= 44 && !transparent(b.bg)), `820 ${name}：操作钮 ${bs.length} 个均 ≥44×44 有背景（${bs.map((b) => `${b.w.toFixed(0)}x${b.h.toFixed(0)}`).join(' ')}）`);
  check(gapsOk(bs, 8), `820 ${name}：操作钮间距 ≥8`);
  const st = await t.page.evaluate(() => {
    const w = document.querySelector('.zz-applist .el-scrollbar__wrap');
    const td = document.querySelector('.zz-applist .el-table__body tr td.col-ops');
    const a = td.getBoundingClientRect().left;
    w.scrollLeft = w.scrollWidth;
    return { a, b: td.getBoundingClientRect().left, r: td.getBoundingClientRect().right, vw: innerWidth };
  });
  check(Math.abs(st.a - st.b) < 1 && st.r <= st.vw + 1, `820 ${name}：操作列右 sticky（${st.a.toFixed(0)}→${st.b.toFixed(0)}）`);
  await t.ctx.close();
  const p = await open({ width: 390, height: 844 }, path);
  await p.page.waitForSelector('.zz-applist .el-table__body tr', { timeout: 15000 });
  const op = p.page.locator('.zz-applist .el-table__body tr').first().locator('td.col-ops .zz-ops-open');
  const ob = await box(op);
  check(ob.w >= 44 && ob.h >= 44 && ob.r <= 391, `390 ${name}：「操作」钮 ${ob.w.toFixed(0)}x${ob.h.toFixed(0)} 在首屏内`);
  await op.click();
  await p.page.waitForSelector('.ras-drawer .zz-op');
  const sb = [];
  const sbtn = p.page.locator('.ras-drawer .ras-body .el-button');
  for (let i = 0; i < (await sbtn.count()); i++) sb.push(await box(sbtn.nth(i)));
  check(sb.length >= 2 && sb.every((b) => b.h >= 44) && gapsOk(sb, 8), `390 ${name}：面板 ${sb.length} 钮 ≥44 高、间距 ≥8`);
  await p.ctx.close();
}

/* ───────── 第五批报表页：无行内操作，批量条「导出所选」是 .zz-op，也要 ≥44；窄屏不横向撑页、无对手品牌 ───────── */
for (const [path, name] of [['/reports/sales', '销售分析'], ['/reports/sales-detail', '销售明细'], ['/reports/profit', '利润分析']]) {
  const { ctx, page } = await open({ width: 390, height: 844 }, path);
  await page.waitForSelector('.zz-applist', { timeout: 15000 });
  await page.waitForTimeout(800);
  check(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `390 ${name}：页面无横向滚动`);
  check(!(await page.locator('body').innerText()).includes('管家婆'), `390 ${name}：页面文本不含「管家婆」`);
  if (await page.locator('.zz-applist .el-table__body tr td.zz-sel-col').count()) {
    await page.locator('.zz-applist .el-table__body tr td.zz-sel-col').first().click();
    await page.waitForSelector('.zz-batch');
    const bb = await box(page.locator('.zz-batch .zz-op').first());
    check(bb.h >= 44 && bb.w >= 44 && !transparent(bb.bg), `390 ${name}：批量条「导出所选」${bb.w.toFixed(0)}x${bb.h.toFixed(0)} ≥44 有背景`);
  } else check(true, `390 ${name}：本页无数据行（跳过批量条）`);
  await ctx.close();
}

/* ───────── 桌面 ≥1024 不回退 ───────── */
for (const [w, h] of [[1024, 800], [1280, 800], [1920, 1080]]) {
  const { ctx, page } = await open({ width: w, height: h }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table tbody tr');
  const b = await box(page.locator('.zz-applist .el-table__body tr').first().locator('td.col-ops .zz-op').first());
  check(Math.abs(b.h - 24) < 1, `${w} 桌面：行内操作钮仍是 24 紧凑钮（${b.h.toFixed(0)}）`);
  check((await page.locator('.zz-bottomtabs').count()) === 0, `${w} 桌面：无底部 Tab`);
  check((await page.locator('.zz-ops-open').count()) === 0, `${w} 桌面：无「操作」面板钮`);
  check((await page.locator('.a2hs').count()) === 0, `${w} 桌面：无添加到主屏幕引导`);
  await ctx.close();
}

/* ───────── 4 底部 Tab + 添加到主屏幕 ───────── */
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/');
  await page.waitForSelector('.zz-bottomtabs');
  const tabs = page.locator('.zz-bottomtabs .zz-bt');
  check((await tabs.count()) === 4, '390：底部 Tab 4 个');
  const labels = await tabs.allInnerTexts();
  check(labels.join('|') === '工作台|开单|查库存|我的', `390：Tab 文案 ${labels.join('/')}`);
  const tb = [];
  for (let i = 0; i < 4; i++) tb.push(await box(tabs.nth(i)));
  check(tb.every((b) => b.h >= 44 && b.w >= 44), `390：Tab 均 ≥44×44（${tb.map((b) => `${b.w.toFixed(0)}x${b.h.toFixed(0)}`).join(' ')}）`);
  const nb = await box(page.locator('.zz-bottomtabs'));
  check(Math.abs(nb.b - 844) < 1, `390：Tab 栏贴视口底（bottom=${nb.b.toFixed(0)}）`);
  check((await page.locator('.zz-bt.is-active').innerText()) === '工作台', '390：首页高亮「工作台」');
  await page.screenshot({ path: `${out}/top5-home-tabs.png` });
  // A2HS
  const guide = page.locator('.a2hs');
  check((await guide.count()) === 1 && /添加到主屏幕/.test(await guide.innerText()), '390：工作台顶部有「添加到主屏幕」引导');
  const manifest = await page.evaluate(() => ({
    m: document.querySelector('link[rel="manifest"]')?.getAttribute('href'),
    cap: document.querySelector('meta[name="apple-mobile-web-app-capable"]')?.content,
    vp: document.querySelector('meta[name="viewport"]')?.content,
  }));
  check(!!manifest.m && manifest.cap === 'yes' && /viewport-fit=cover/.test(manifest.vp), `390：manifest/apple meta 在位（${manifest.m}）`);
  await guide.locator('button', { hasText: '知道了' }).click();
  check((await page.locator('.a2hs').count()) === 0, '390：点「知道了」后引导收起');
  await page.reload();
  await page.waitForSelector('.zz-bottomtabs');
  check((await page.locator('.a2hs').count()) === 0, '390：刷新后 14 天内不再弹');
  // 查库存
  await page.locator('.zz-bt', { hasText: '查库存' }).click();
  await page.waitForURL(/\/stock$/);
  check((await page.locator('.zz-bt.is-active').innerText()) === '查库存', '390：点「查库存」→ /stock 且高亮');
  // 我的
  await page.locator('.zz-bt', { hasText: '我的' }).click();
  await page.waitForURL(/\/settings$/);
  check((await page.locator('.a2hs.is-always').count()) === 1, '390：「我的」页常驻添加到主屏幕说明');
  // 开单
  await page.locator('.zz-bt', { hasText: '开单' }).click();
  await page.waitForURL(/\/sales\/orders\/new$/);
  await page.waitForSelector('.soe');
  check((await page.locator('.zz-bottomtabs').count()) === 0, '390：开单页隐藏底部 Tab（只留保存栏）');
  await ctx.close();
}

/* ───────── 3/5 开单页：保存栏 sticky、步进、快捷值；风险：草稿 ───────── */
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders/new');
  await page.waitForSelector('.soe .lc.is-open');
  const foot = page.locator('.soe-foot');
  const fb = await box(foot);
  check(Math.abs(fb.b - 844) < 1.5, `390 开单：保存栏贴视口底（bottom=${fb.b.toFixed(0)}）`);
  const footBtns = [];
  const fl = foot.locator('.el-button');
  for (let i = 0; i < (await fl.count()); i++) footBtns.push(await box(fl.nth(i)));
  check(footBtns.length >= 3 && footBtns.every((b) => b.h >= 44), `390 开单：保存栏按钮 ≥44 高（${footBtns.map((b) => b.h.toFixed(0)).join('/')}）`);
  check(gapsOk(footBtns, 8), '390 开单：保存栏按钮间距 ≥8');
  const footText = await foot.innerText();
  check(!/\(Esc\)|\(F2\)|（Esc）|（F2）/.test(footText), `390 开单：按钮文案无 (Esc)(F2)（${footText.replace(/\s+/g, ' ')}）`);
  // 页面滚动后保存栏仍在底
  await page.evaluate(() => { const s = document.querySelector('.soe'); s.scrollTop = s.scrollHeight; });
  const fb2 = await box(foot);
  check(Math.abs(fb2.b - 844) < 1.5, '390 开单：内容滚到底，保存栏仍贴底');

  // 选客户
  await page.locator('[data-field="partner"] .el-select').click();
  await page.locator('.el-select-dropdown__item:visible', { hasText: '演示客户' }).first().click();
  // 选商品
  const prodSel = page.locator('.lc.is-open [data-cell="0|product"] .el-select');
  await prodSel.click();
  await page.keyboard.type('T-0001');
  await page.locator('.el-select-dropdown__item:visible', { hasText: 'T-0001' }).first().click();
  await page.waitForTimeout(400);
  const qtyInput = page.locator('.lc.is-open [data-cell="0|qty"] input');
  const priceInput = page.locator('.lc.is-open [data-cell="0|price"] input');
  const val = async (l) => Number(await l.inputValue());
  check((await val(qtyInput)) === 1, '步进：选商品后数量默认 1');
  const stepBtns = page.locator('.lc.is-open .stp-btn');
  const sbBoxes = [];
  for (let i = 0; i < (await stepBtns.count()); i++) sbBoxes.push(await box(stepBtns.nth(i)));
  check(sbBoxes.length === 4 && sbBoxes.every((b) => b.w >= 44 && b.h >= 44), `步进：+/- 按钮 ≥44×44（${sbBoxes.map((b) => `${b.w.toFixed(0)}x${b.h.toFixed(0)}`).join(' ')}）`);
  await page.locator('.lc.is-open [aria-label="数量加一"]').click();
  check((await val(qtyInput)) === 2, '步进：数量 + → 2');
  await page.locator('.lc.is-open [aria-label="数量减一"]').click();
  await page.locator('.lc.is-open [aria-label="数量减一"]').click();
  check((await val(qtyInput)) === 0 || (await qtyInput.inputValue()) === '', '步进：数量 − 到 0 停住，不为负');
  const chips = page.locator('.lc.is-open .chip');
  check((await chips.allInnerTexts()).map((t) => t.trim()).join('|') === '1|5|10|整箱 100', `快捷值：${(await chips.allInnerTexts()).join('|')}`);
  const cb = [];
  for (let i = 0; i < (await chips.count()); i++) cb.push(await box(chips.nth(i)));
  check(cb.every((b) => b.h >= 44 && b.w >= 44) && gapsOk(cb, 8), '快捷值：chip ≥44×44、间距 ≥8');
  await chips.nth(1).click();
  check((await val(qtyInput)) === 5, '快捷值：5');
  await chips.nth(2).click();
  check((await val(qtyInput)) === 10, '快捷值：10');
  await chips.nth(3).click();
  check((await val(qtyInput)) === 100, '快捷值：整箱 → 100（T-0001 箱=100）');
  const p0 = await val(priceInput);
  await page.locator('.lc.is-open [aria-label="单价加"]').click();
  check(Math.abs((await val(priceInput)) - Math.round((p0 + 0.1) * 10000) / 10000) < 1e-9, `步进：单价 + → ${await val(priceInput)}（原 ${p0}，步长 0.1）`);
  await page.screenshot({ path: `${out}/top5-edit-stepper.png` });
  // 无整箱规格的商品：整箱置灰
  await page.locator('.soe-linebar .el-button', { hasText: '添加行' }).click();
  const prodSel2 = page.locator('.lc.is-open [data-cell="1|product"] .el-select');
  await prodSel2.click();
  await page.keyboard.type('W-0004');
  await page.locator('.el-select-dropdown__item:visible', { hasText: 'W-0004' }).first().click();
  await page.waitForTimeout(300);
  check(await page.locator('.lc.is-open .chip', { hasText: '整箱' }).isDisabled(), '快捷值：无整箱规格的商品「整箱」置灰');

  // 草稿：自动保存 → 刷新恢复
  await page.waitForTimeout(900);
  const key = await page.evaluate(() => Object.keys(localStorage).find((k) => k.startsWith('zz:order-draft:so:')));
  check(!!key, `草稿：已自动保存到本机（${key}）`);
  const saved = await page.evaluate((k) => JSON.parse(localStorage.getItem(k)), key);
  check(saved && /演示客户/.test(saved.form.partner) && saved.form.lines.some((l) => l.sku === 'T-0001' && l.qty === 100), `草稿：含客户 + T-0001×100（${JSON.stringify(saved && saved.form).slice(0, 260)}）`);
  await page.reload();
  await page.waitForSelector('.soe-restored', { timeout: 8000 }).then(
    () => check(true, '草稿：刷新后出现「已恢复…草稿」提示'),
    () => check(false, '草稿：刷新后出现「已恢复…草稿」提示'),
  );
  await page.waitForSelector('.soe .lc');
  const sums = await page.locator('.lc-sum .lc-name').allInnerTexts();
  check(sums.some((t) => /端子/.test(t)), `草稿：明细恢复（${sums.join(' / ')}）`);
  check(/演示客户/.test(await page.locator('[data-field="partner"]').innerText()), '草稿：客户恢复');
  // 模拟「掉登录」：清 token，请求触发 401 → 跳登录，草稿仍在
  await page.evaluate(() => localStorage.removeItem('zezong_token'));
  const stillThere = await page.evaluate(() => Object.keys(localStorage).some((k) => k.startsWith('zz:order-draft:so:')));
  check(stillThere, '草稿：登录态丢失后本机草稿仍在');
  await page.reload();
  await page.waitForURL(/login/i, { timeout: 8000 }).then(
    () => check(true, '掉登录后跳登录页'),
    () => check(false, '掉登录后跳登录页'),
  );
  await page.evaluate(([t]) => localStorage.setItem('zezong_token', t), [login.token]);
  await page.goto(web + '/sales/orders/new');
  await page.waitForSelector('.soe-restored', { timeout: 8000 }).then(
    () => check(true, '重新登录后回到开单页：草稿恢复'),
    () => check(false, '重新登录后回到开单页：草稿恢复'),
  );
  // 丢弃
  await page.locator('.soe-restored-btn').click();
  check((await page.evaluate(() => Object.keys(localStorage).some((k) => k.startsWith('zz:order-draft:so:')))) === false, '草稿：点「丢弃，重新开单」清掉本机草稿');
  await ctx.close();
}

/* ───────── 桌面开单页：热键仍在、文案无 (Esc)(F2) ───────── */
{
  const { ctx, page } = await open({ width: 1280, height: 800 }, '/sales/orders/new');
  await page.waitForSelector('.soe-foot');
  const t = await page.locator('.soe-foot').innerText();
  check(!/\(Esc\)|\(F2\)/.test(t), `1280 开单：按钮文案无 (Esc)(F2)（${t.replace(/\s+/g, ' ')}）`);
  const title = await page.locator('.soe-foot .el-button', { hasText: '保存' }).first().getAttribute('title');
  check(title === '快捷键 F2', `1280 开单：F2 保留为悬停提示（title=${title}）`);
  check((await page.locator('.stp').count()) === 0, '1280 开单：明细仍是表格，无步进条');
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
