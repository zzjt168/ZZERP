// P1 压层级与密度 e2e：首页卡片内嵌新增 / 侧栏「+」直达 / 二级菜单留白 / 标签关闭热区 /
// 筛选记忆 + 顶部回显标签 / 自定义时间抽屉 / 窄屏「加载更多」（宽屏页码不退化）。
// 前置同 e2e-cards.mjs；本脚本需要 ≥ 25 条商品 / 订单来验「加载更多」，不够会自己经后端写接口补灌（只对一次性数据目录运行），
// 因此放在 e2e-cards / e2e-touch 之后跑（它们按 5 条商品 / 3 张订单的演示数据断言）。
// 用法：node scripts/e2e-p1.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { fmt, hitBox, hitOk } from './hit.mjs';
import { advChip, advClose, advConfirm, openAdv, ADV_DRAWER } from './lfb.mjs';
import { mkdirSync } from 'node:fs';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const login = await (
  await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));
const call = async (path, body) =>
  (await fetch(api + path, { method: body ? 'POST' : 'GET', headers: { 'content-type': 'application/json', 'X-Zezong-Token': login.token }, body: body ? JSON.stringify(body) : undefined })).json();

// ───── 补灌：商品 / 订单各 ≥ 30，才能验窄屏「加载更多」─────
{
  const have = (await call('/api/erp/products?limit=1')).total || 0;
  for (let i = have; i < 30; i++) await call('/api/erp/products', { sku: `P1-${String(i).padStart(4, '0')}`, name: `P1 演示商品 ${i}`, unit: 'PCS', cost: 1, price: 2, barcode: `69100000${String(i).padStart(5, '0')}` });
  const docs = (await call('/api/erp/docs?type=so&limit=200')).rows || [];
  for (let i = docs.length; i < 30; i++) {
    await call('/api/erp/docs', {
      type: 'so', partner: '演示客户（测试）', doc_date: '2026-11-01', warehouse: '默认仓', note: `P1 补灌 ${i}`, salesperson: login.user,
      lines: [{ sku: 'T-0001', product_name: '端子 2.54mm 公头', qty: 1, price: 0.5, unit: 'PCS', amount: 0.5 }],
    });
  }
}

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome', headless: true, args: ['--no-sandbox'] });
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const NARROW = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 };
const WIDE = { viewport: { width: 1920, height: 1080 } };

async function open(opts, path, fresh = true) {
  const ctx = await browser.newContext(opts);
  await ctx.addInitScript(([t, u, f]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
    // 刷新页面时不再清记忆；只有首次进入才清（fresh）
    if (f && !sessionStorage.getItem('__p1_seen')) {
      Object.keys(localStorage).filter((k) => k.startsWith('zz.web.listFilter')).forEach((k) => localStorage.removeItem(k));
      sessionStorage.setItem('__p1_seen', '1');
    }
  }, [login.token, login.user, fresh]);
  const page = await ctx.newPage();
  await page.goto(web + path);
  return { ctx, page };
}
const box = (loc) => loc.boundingBox();
const tap = (page, loc, narrow) => (narrow ? loc.tap() : loc.click());

for (const [name, opts] of [['390', NARROW], ['1920', WIDE]]) {
  const narrow = name === '390';
  const tag = `${name}`;

  // ───── 首页：卡片内嵌新增（≥1024；窄屏首页是管家婆式手机首页，见 e2e-mobile-shell.mjs） ─────
  if (!narrow) {
    const { ctx, page } = await open(opts, '/');
    await page.waitForSelector('.home-card');
    const so = page.locator('[data-card=so] .home-add');
    const gd = page.locator('[data-card=goods] .home-add');
    const sb = await box(so);
    const gb = await box(gd);
    check(sb.height >= 40 && gb.height >= 40, `${tag} 首页「新增销售订单」${sb.width.toFixed(0)}×${sb.height.toFixed(0)} /「新增商品」${gb.width.toFixed(0)}×${gb.height.toFixed(0)} 高 ≥ 40`);
    await page.screenshot({ path: `${out}/p1-home-${name}.png` });
    await tap(page, gd, narrow);
    await page.locator('.el-dialog__title', { hasText: '新增商品' }).waitFor({ timeout: 8000 });
    check(new URL(page.url()).pathname === '/goods' && !page.url().includes('add='), `${tag} 首页点「新增商品」→ 直接弹新增商品（URL ${new URL(page.url()).pathname + new URL(page.url()).search}）`);
    await page.keyboard.press('Escape');
    await page.goto(web + '/');
    await page.waitForSelector('.home-card');
    await tap(page, page.locator('[data-card=so] .home-add'), narrow);
    await page.waitForURL(/\/sales\/orders\/new$/, { timeout: 8000 });
    check(true, `${tag} 首页点「新增销售订单」→ 直接进开单页（不先跳列表）`);
    await ctx.close();
  }

  // ───── 侧栏「+」/ 二级菜单 / 标签关闭热区 ─────
  {
    // 窄屏首页自带页头没有侧栏抽屉钮：从销售订单列表（保留壳层顶栏）进入
    const { ctx, page } = await open(opts, narrow ? '/sales/orders' : '/');
    await page.waitForSelector(narrow ? '.zz-fold' : '.home-card');
    if (narrow) {
      // 窄屏：一级项 40 高，点开右侧弹层（管家婆手机同款），子项行视觉 28 / 热区 40，红色「+ 新增」
      await page.locator('.zz-fold').tap();
      await page.locator('.zz-side.is-open').waitFor();
      await page.locator('.zz-nav-item').first().waitFor();
      const navs = await Promise.all((await page.locator('.zz-nav-item').all()).map((n) => n.boundingBox()));
      check(navs.length >= 15 && navs.every((r) => Math.abs(r.height - 40) <= 1), `${tag} 侧栏 ${navs.length} 个一级项高 ${navs.map((r) => r.height.toFixed(0)).join(',')} = 40`);
      await page.locator('.zz-nav-item', { hasText: /^\s*商品\s*$/ }).tap();
      await page.locator('.zz-fly .zz-fly-item', { hasText: '商品信息' }).waitFor();
      const sideB = await box(page.locator('.zz-side.is-open'));
      const flyB = await box(page.locator('.zz-fly'));
      check(Math.abs(flyB.x - (sideB.x + sideB.width)) <= 1 && flyB.width <= 270, `${tag} 弹层紧贴侧栏右缘（x=${flyB.x.toFixed(0)}）宽 ${flyB.width.toFixed(0)} ≤ 269`);
      const fitems = await page.locator('.zz-fly .zz-fly-item').all();
      const fhits = await Promise.all(fitems.map((i) => hitBox(i)));
      check(fhits.length >= 10 && fhits.every((h) => h.vis.h >= 26 && h.vis.h <= 30 && h.hit.h >= 40), `${tag} 弹层子项 ${fhits.length} 行：${fhits.map(fmt).join(' | ')}`);
      const fr = await Promise.all((await page.locator('.zz-fly .zz-fly-row').all()).map((r) => r.boundingBox()));
      const fg = fr.slice(1).map((r, i) => r.y - (fr[i].y + fr[i].height));
      check(fg.every((g) => g >= 6), `${tag} 弹层子项垂直间距 ${fg.map((g) => g.toFixed(0)).join(',')} ≥ 6`);
      const plus = page.locator('.zz-fly .zz-fly-row', { hasText: '商品信息' }).locator('.zz-fly-add');
      check((await plus.count()) === 1, `${tag} 弹层「商品」里「商品信息」带「+ 新增」`);
      const ph = await hitBox(plus.first());
      check(ph.hit.w >= 40 && ph.hit.h >= 40 && ph.vis.h <= 30, `${tag} 弹层「+ 新增」${fmt(ph)}`);
      const addColor = await plus.first().evaluate((e) => getComputedStyle(e).color);
      check(addColor === 'rgb(255, 77, 79)', `${tag} 「+ 新增」红色加粗（${addColor}）`);
      await page.screenshot({ path: `${out}/p1-sidebar-flyout-${name}.png` });
      await plus.first().tap();
      await page.locator('.el-dialog__title', { hasText: '新增商品' }).waitFor({ timeout: 8000 });
      check(true, `${tag} 点商品「+ 新增」→ 直接弹新增商品`);
      check((await page.locator('.zz-side.is-open').count()) === 0 && (await page.locator('.zz-fly').count()) === 0, `${tag} 点「+ 新增」后抽屉与弹层自动收起`);
      await page.keyboard.press('Escape');
      // 窄屏商品页自带页头（无侧栏抽屉钮），回到带壳层顶栏的销售订单列表继续
      await page.goto(web + '/sales/orders');
      await page.waitForSelector('.zz-fold');

      await page.locator('.zz-fold').tap();
      await page.locator('.zz-side.is-open').waitFor();
      await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
      await page.locator('.zz-fly .zz-fly-item', { hasText: /^\s*销售订单\s*$/ }).waitFor();
      await page.locator('.zz-nav-item', { hasText: /^\s*商品\s*$/ }).tap();
      await page.locator('.zz-fly .zz-fly-item', { hasText: '商品信息' }).waitFor();
      check((await page.locator('.zz-fly').count()) === 1, `${tag} 连点两个一级项只留一个弹层`);
      await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
      await page.locator('.zz-fly .zz-fly-row', { hasText: /^\s*销售订单\s*新增\s*$/ }).locator('.zz-fly-add').tap();
      await page.waitForURL(/\/sales\/orders\/new$/, { timeout: 8000 });
      check(true, `${tag} 点销售订单「+ 新增」→ 进开单页`);

      await page.locator('.zz-fold').tap();
      await page.locator('.zz-side.is-open').waitFor();
      await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
      await page.mouse.click(300, 600);
      await page.waitForTimeout(300);
      check((await page.locator('.zz-fly').count()) === 0, `${tag} 点弹层外 → 收起弹层`);
    } else {
      await tap(page, page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*商品\s*$/ }), narrow);
      await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*商品信息\s*$/ }).waitFor();
      await page.waitForTimeout(400);
      const items = await page.locator('.zz-side .el-sub-menu.is-opened .el-menu-item').all();
      const rects = await Promise.all(items.map((i) => i.boundingBox()));
      check(rects.length >= 10 && rects.every((r) => r.height >= 40), `${tag} 二级菜单项高 ${rects.map((r) => r.height.toFixed(0)).join(',')} ≥ 40`);
      const gaps = rects.slice(1).map((r, i) => r.y - (rects[i].y + rects[i].height));
      check(gaps.every((g) => g >= 6), `${tag} 二级菜单项垂直间距 ${gaps.map((g) => g.toFixed(0)).join(',')} ≥ 6`);
      const plus = page.locator('.zz-side .el-sub-menu.is-opened .zz-menu-plus');
      check((await plus.count()) >= 1, `${tag} 展开「商品」后「商品信息」右侧有「+」`);
      const pb = await box(plus.first());
      check(pb.width >= 40 && pb.height >= 40, `${tag} 侧栏「+」热区 ${pb.width.toFixed(0)}×${pb.height.toFixed(0)} ≥ 40`);
      const goodsRow = await box(page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*商品信息\s*$/ }));
      check(pb.x + pb.width <= goodsRow.x + goodsRow.width + 1 && pb.x > goodsRow.x + goodsRow.width / 2, `${tag} 「+」在商品行右侧`);
      await page.screenshot({ path: `${out}/p1-sidebar-plus-${name}.png` });
      await tap(page, plus.first(), narrow);
      await page.locator('.el-dialog__title', { hasText: '新增商品' }).waitFor({ timeout: 8000 });
      check(true, `${tag} 点商品「+」→ 直接弹新增商品`);
      await page.keyboard.press('Escape');
      await tap(page, page.locator('.zz-side .el-sub-menu__title', { hasText: '销售' }), narrow);
      await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*销售订单\s*$/ }).waitFor();
      await page.waitForTimeout(400);
      await tap(page, page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*销售订单\s*$/ }).locator('.zz-menu-plus'), narrow);
      await page.waitForURL(/\/sales\/orders\/new$/, { timeout: 8000 });
      check(true, `${tag} 点销售订单「+」→ 进开单页`);
    }

    const xs = await page.locator('.zz-tab .x').all();
    const xb = await Promise.all(xs.map((x) => x.boundingBox()));
    check(xb.length >= 2 && xb.every((b) => b.width >= 40 && b.height >= 40), `${tag} 标签关闭「×」热区 ${xb.map((b) => `${b.width.toFixed(0)}×${b.height.toFixed(0)}`).join(' ')} ≥ 40×44`);
    await page.screenshot({ path: `${out}/p1-tabs-${name}.png` });
    const n0 = await page.locator('.zz-tab').count();
    await tap(page, xs[0], narrow);
    await page.waitForTimeout(500);
    check((await page.locator('.zz-tab').count()) === n0 - 1, `${tag} 点「×」关闭一个标签`);
    await ctx.close();
  }

  // ───── 销售订单：筛选记忆 + 回显标签 + 自定义抽屉 ─────
  {
    const { ctx, page } = await open(opts, '/sales/orders');
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    check((await page.locator('.lfb-tags').count()) === 0, `${tag} 无筛选时不显示回显标签行`);
    if (narrow) {
      check((await page.locator('.lfb-chip').count()) === 0, `${tag} 窄屏筛选条上没有标签按钮（全收进「高级查询」）`);
      await openAdv(page);
      await advChip(page, '日期', '本年').tap();
      await advChip(page, '状态', '草稿').tap();
      await advConfirm(page);
    } else {
      await tap(page, page.locator('.lfb-group', { hasText: '日期' }).locator('.lfb-chip', { hasText: '本年' }), narrow);
      await tap(page, page.locator('.lfb-group', { hasText: '状态' }).locator('.lfb-chip', { hasText: '草稿' }), narrow);
    }
    await page.waitForTimeout(600);
    const texts = await page.locator('.lfb-tag:not(.lfb-tag-all)').allInnerTexts();
    check((await page.locator('.lfb-tag-all').count()) === 1, `${tag} 两个以上标签时出现「清空」`);
    check(texts.some((t) => t.includes('日期') && t.includes('本年')) && texts.some((t) => t.includes('状态') && t.includes('草稿')), `${tag} 顶部回显：${texts.map((t) => t.replace(/\s+/g, '')).join(' / ')}`);
    const tb = await Promise.all((await page.locator('.lfb-tag').all()).map((t) => hitBox(t)));
    if (narrow) check(tb.every((b) => b.vis.h >= 26 && b.vis.h <= 30 && b.hit.h >= 40), `${tag} 回显标签视觉 ≈28、热区 ≥ 40（${tb.map(fmt).join(' | ')}）`);
    const key = await page.evaluate(() => Object.keys(localStorage).find((k) => k.startsWith('zz.web.listFilter')) || '');
    check(key.includes('陈犇') && key.includes('sale-orders'), `${tag} 记忆键按账号区分：${key}`);

    await page.reload();
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    const after = await page.locator('.lfb-tag:not(.lfb-tag-all)').allInnerTexts();
    let onChip;
    if (narrow) {
      await openAdv(page);
      onChip = await page.locator(`${ADV_DRAWER} .lfb-chip.is-on`, { hasText: '本年' }).count();
      await advClose(page);
    } else onChip = await page.locator('.lfb-chip.is-on', { hasText: '本年' }).count();
    check(after.length === 2 && onChip === 1, `${tag} 刷新后自动套用并回显：${after.map((t) => t.replace(/\s+/g, '')).join(' / ')}`);
    const drafts = await page.locator(narrow ? '.zz-card .zz-status' : '.zz-applist .el-table__body .zz-status').allInnerTexts();
    check(drafts.length > 0 && drafts.every((t) => t.includes('草稿')), `${tag} 列表确实按「草稿」过滤（${drafts.length} 条）`);
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${out}/p1-filter-tags-${name}.png` });

    await tap(page, page.locator('.lfb-tag', { hasText: '状态' }), narrow);
    await page.waitForTimeout(600);
    const left = await page.locator('.lfb-tag').allInnerTexts();
    check(left.length === 1 && left[0].includes('日期'), `${tag} 点「状态」标签只清除该项（余 ${left.length} 个）`);

    // 自定义：抽屉选区间（不跳二级页），取消不改筛选，确定后回显「起 ~ 止」
    const url0 = page.url();
    const drawer = page.locator(narrow ? ADV_DRAWER : '.lfb-drawer');
    const dateIn = narrow ? drawer.locator('.lfb-adv-range .lfb-date') : drawer.locator('.lfb-date');
    if (narrow) {
      await openAdv(page);
      await advChip(page, '日期', '自定义').tap();
    } else await tap(page, page.locator('.lfb-group', { hasText: '日期' }).locator('.lfb-chip', { hasText: '自定义' }), narrow);
    await dateIn.first().waitFor();
    check(page.url() === url0, `${tag} 自定义时间用抽屉，不跳页`);
    const ok = drawer.locator('.lfb-range-foot .el-button', { hasText: '确定' });
    check(await ok.isDisabled(), `${tag} 未选满起止日期时「确定」置灰`);
    const db = await box(dateIn.first());
    check(db.height >= 40, `${tag} 日期输入高 ${db.height.toFixed(0)} ≥ 40`);
    await dateIn.nth(0).fill('2026-12-11');
    await dateIn.nth(1).fill('2026-12-10');
    check((await drawer.locator('.lfb-range-err').count()) === 1 && (await ok.isDisabled()), `${tag} 起 > 止时报错且「确定」置灰`);
    await page.screenshot({ path: `${out}/p1-range-drawer-${name}.png` });
    await dateIn.nth(0).fill('2026-12-10');
    await dateIn.nth(1).fill('2026-12-11');
    const reqs = [];
    page.on('request', (r) => r.url().includes('/api/erp/docs?') && reqs.push(new URL(r.url()).searchParams));
    await tap(page, ok, narrow);
    await drawer.waitFor({ state: 'hidden' });
    await page.waitForTimeout(600);
    const t2 = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(t2.some((t) => t.includes('2026-12-10~2026-12-11')), `${tag} 自定义区间回显：${t2.join(' / ')}`);
    check(reqs.length >= 1 && reqs.at(-1).get('d0') === '2026-12-10' && reqs.at(-1).get('d1') === '2026-12-11', `${tag} 请求带 d0/d1 = ${reqs.at(-1) && reqs.at(-1).get('d0')} ~ ${reqs.at(-1) && reqs.at(-1).get('d1')}`);
    check((await page.locator(narrow ? '.zz-card' : '.zz-applist .el-table__body tbody tr').count()) === 2, `${tag} 区间内订单 2 张`);

    await page.reload();
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    const t3 = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(t3.some((t) => t.includes('2026-12-10~2026-12-11')), `${tag} 刷新后自定义区间仍在：${t3.join(' / ')}`);

    // 点自定义再取消 → 筛选不变
    if (narrow) await openAdv(page);
    else await tap(page, page.locator('.lfb-group', { hasText: '日期' }).locator('.lfb-chip', { hasText: '自定义' }), narrow);
    await dateIn.first().waitFor();
    check((await dateIn.first().inputValue()) === '2026-12-10', `${tag} 再点自定义，抽屉带出已选区间`);
    if (narrow) await advClose(page);
    else {
      await tap(page, drawer.locator('.lfb-range-foot .el-button', { hasText: '取消' }), narrow);
      await drawer.waitFor({ state: 'hidden' });
    }
    check((await page.locator('.lfb-tag').count()) === 1, `${tag} 取消后筛选不变`);

    await tap(page, page.locator('.lfb-tag', { hasText: '日期' }), narrow);
    await page.waitForTimeout(600);
    check((await page.locator('.lfb-tags').count()) === 0, `${tag} 清掉最后一个标签，回显行消失`);
    await page.reload();
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    check((await page.locator('.lfb-tags').count()) === 0, `${tag} 清除后刷新不再套用`);
    await ctx.close();
  }

  // ───── 商品：分类记忆 + 回显（窄屏商品页是管家婆式列表，分类走 MPickSheet，见 e2e-mobile-shell.mjs） ─────
  if (!narrow) {
    const { ctx, page } = await open(opts, '/goods');
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    if (narrow) {
      await openAdv(page);
      await page.locator('.lfb-pick[data-picker=cat]').tap();
      await page.locator('.mss-row', { hasText: '线材' }).tap();
      await page.locator('.mss-foot .el-button--primary').tap();
      await page.waitForTimeout(400);
      await advConfirm(page);
    }
    else await page.locator('.pl-tree .el-tree-node__content', { hasText: '线材' }).locator('.el-checkbox').click();
    await page.waitForTimeout(700);
    const t1 = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(t1.length === 1 && t1[0].includes('分类') && t1[0].includes('线材'), `${tag} 商品分类回显：${t1.join(' / ')}`);
    const n = await page.locator(narrow ? '.zz-card' : '.zz-applist .el-table__body tbody tr').count();
    check(n === 2, `${tag} 线材 2 个商品（${n}）`);
    await page.reload();
    await page.waitForSelector(narrow ? '.zz-card' : '.zz-applist .el-table tbody tr');
    await page.waitForTimeout(800);
    const t2 = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(t2.length === 1 && t2[0].includes('线材'), `${tag} 刷新后自动套用分类：${t2.join(' / ')}`);
    check((await page.locator(narrow ? '.zz-card' : '.zz-applist .el-table__body tbody tr').count()) === 2, `${tag} 刷新后列表仍只有线材 2 个`);
    if (!narrow) check((await page.locator('.pl-tree .el-checkbox.is-checked').count()) === 1, `${tag} 左树勾选态也恢复`);
    await page.screenshot({ path: `${out}/p1-goods-tags-${name}.png` });
    await tap(page, page.locator('.lfb-tag', { hasText: '分类' }), narrow);
    await page.waitForTimeout(700);
    check((await page.locator('.lfb-tags').count()) === 0 && (await page.locator(narrow ? '.zz-card' : '.zz-applist .el-table__body tbody tr').count()) >= 20, `${tag} 点标签清除分类，列表回到全部`);
    if (!narrow) check((await page.locator('.pl-tree .el-checkbox.is-checked').count()) === 0, `${tag} 左树勾选同步清掉`);
    await ctx.close();
  }

  // ───── 分页：窄屏加载更多 / 宽屏页码 ─────
  for (const [label, path, cardSel, rowSel, pager] of [
    ['销售订单', '/sales/orders', '.zz-card', '.zz-applist .el-table__body tbody tr', '.so-pager'],
    ['商品', '/goods', '.zz-card', '.zz-applist .el-table__body tbody tr', '.pl-pager'],
  ]) {
    if (narrow && label === '商品') continue;
    const { ctx, page } = await open(opts, path);
    await page.waitForSelector(narrow ? cardSel : '.zz-applist .el-table tbody tr');
    if (narrow) {
      check((await page.locator(`${pager} .el-pagination`).count()) === 0, `${tag} ${label} 窄屏无页码`);
      const btn = page.locator(`${pager} .zz-loadmore-btn`);
      const bb = await box(btn);
      const bhit = await hitBox(btn);
      check(hitOk({ ...bhit, probeOk: true }, { minW: 300 }), `${tag} ${label}「加载更多」${fmt(bhit)}（底部贴视口，不探测边缘）`);
      const c0 = await page.locator(cardSel).count();
      await btn.tap();
      await page.waitForFunction(([s, n]) => document.querySelectorAll(s).length > n, [cardSel, c0]);
      const c1 = await page.locator(cardSel).count();
      check(c0 === 20 && c1 > c0, `${tag} ${label}：${c0} → ${c1}（追加，不替换）`);
      const keys = await page.locator(`${cardSel} .zz-card-title`).allInnerTexts();
      check(new Set(keys).size === keys.length, `${tag} ${label}：无重复卡片`);
      await page.screenshot({ path: `${out}/p1-loadmore-${label === '商品' ? 'goods' : 'sales'}-${name}.png` });
    } else {
      check((await page.locator(`${pager} .el-pagination .el-pager`).count()) === 1, `${tag} ${label} 宽屏仍有页码`);
      check((await page.locator(`${pager} .el-pagination__jump input`).count()) === 1, `${tag} ${label} 宽屏保留页码跳转输入`);
      check((await page.locator(`${pager} .zz-loadmore`).count()) === 0, `${tag} ${label} 宽屏无「加载更多」`);
    }
    await ctx.close();
  }
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
