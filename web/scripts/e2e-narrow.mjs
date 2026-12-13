// 窄屏管家婆化 e2e：<1024 列表默认「触控表格」（可横向左滑、首列组 齿轮序号 + 勾选 左冻结、卡片开关）、
// 侧栏子菜单右侧弹层、按钮视觉 ≈28 + 伪元素热区 ≥ 40、字号疏密（正文 14 / 次要 12，行高 ≈35）；并验桌面 ≥1024 没被带歪。
// 视口：390×844（iPhone 竖屏）、820×1180（iPad 竖屏），桌面 1440×900 作回归对照。
// 前置同 e2e-cards.mjs：后端（:8765，一次性数据目录 + seed-demo.mjs + seed-categories.py）与 `npm run dev`（:5173）已在跑。
// 用法：node scripts/e2e-narrow.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { fmt, hitBox, hitOk } from './hit.mjs';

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

async function open(viewport, path, { touch = true, view } = {}) {
  const ctx = await browser.newContext({ viewport, ...(touch ? { hasTouch: true, isMobile: true, deviceScaleFactor: 2 } : {}) });
  await ctx.addInitScript(([t, u, v]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    if (v) localStorage.setItem('zz:list-view', v);
  }, [login.token, login.user, view || '']);
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(web + path);
  return { ctx, page, errs };
}
const box = (l) => l.boundingBox();
const scroller = (page) => page.locator('.zz-applist .el-table__body-wrapper .el-scrollbar__wrap').first();
const noXScroll = (page) => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);
const fontOf = (loc) => loc.evaluate((e) => parseFloat(getComputedStyle(e).fontSize));

/** 真手指横滑：CDP 触摸事件（touchStart → 逐步 touchMove → touchEnd），不是直接改 scrollLeft */
async function swipeLeft(page, loc, dx = 240) {
  const b = await box(loc);
  const cdp = await page.context().newCDPSession(page);
  const x0 = Math.round(b.x + b.width * 0.8);
  const y = Math.round(b.y + b.height / 2);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y }] });
  for (let i = 1; i <= 12; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 - (dx / 12) * i, y }] });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForTimeout(450);
}

const VIEWPORTS = [
  { w: 390, h: 844 },
  { w: 820, h: 1180 },
];

for (const { w, h } of VIEWPORTS) {
  // 商品窄屏已换成管家婆 iShop 式列表（e2e-mobile-shell.mjs），窄屏表格形态只验销售订单
for (const [name, path, title] of [['sales', '/sales/orders', '销售订单']]) {
    const tag = `${w}×${h} ${title}`;
    const { ctx, page, errs } = await open({ width: w, height: h }, path);
    await page.waitForSelector('.zz-applist .el-table__body tbody tr');
    const app = page.locator('.zz-applist');
    check((await app.getAttribute('data-mode')) === 'table', `${tag} 窄屏默认是表格`);
    check((await page.locator('.zz-card').count()) === 0, `${tag} 没有卡片`);
    check(await noXScroll(page), `${tag} 页面无横向滚动（只有表格内部横滑）`);

    // 行高 / 字号：沿用管家婆无缩放截图（正文 14、行距 ≈35）
    const row = await box(page.locator('.zz-applist .el-table__body tbody tr').first());
    const head = await box(page.locator('.zz-applist .el-table__header th').nth(2));
    check(row.height >= 44 && row.height <= 60, `${tag} 行高 ${row.height.toFixed(1)}（操作列有 ≥44 的块状钮，行高随之 ≥44；横屏矮视口见 e2e-filterbar）`);
    check(head.height >= 32 && head.height <= 36, `${tag} 表头高 ${head.height.toFixed(1)}`);
    const cellF = await fontOf(page.locator('.zz-applist .el-table__body tbody tr').first().locator('td').nth(2));
    const headF = await fontOf(page.locator('.zz-applist .el-table__header th').nth(2));
    check(cellF === 14 && headF === 14, `${tag} 单元格 ${cellF}px / 表头 ${headF}px = 14（不放大）`);
    const hintF = await fontOf(page.locator('.zz-viewbar-hint'));
    check(hintF === 12, `${tag} 次要说明 ${hintF}px = 12`);

    // 冻结组：齿轮 + 勾选 + 序号
    check((await page.locator('.zz-applist th.zz-idx-col .bt-gear').count()) === 1, `${tag} 首列表头是设置齿轮`);
    check((await page.locator('.zz-applist th.zz-sel-col .el-checkbox').count()) === 1, `${tag} 第二列是勾选框`);
    const seqs = await page.locator('.zz-applist .el-table__body tbody tr td.zz-idx-col').allInnerTexts();
    check(seqs.slice(0, 3).map((s) => s.trim()).join(',') === '1,2,3', `${tag} 序号 ${seqs.slice(0, 3).join(',')}…`);
    const fixedCols = await page.locator('.zz-applist .el-table__body tbody tr:first-child td.el-table-fixed-column--left').count();
    check(fixedCols === 2, `${tag} 左冻结 2 列（齿轮序号 + 勾选），编号列随表滚动（${fixedCols}）`);
    check((await page.locator('.zz-applist .el-table__body tbody tr:first-child td.el-table-fixed-column--right').count()) === 1, `${tag} 操作列右 sticky（12-13 起，手指不用横滑到底）`);

    // 左滑：冻结组不动，其余列动
    const sc = scroller(page);
    const dim = await sc.evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
    check(dim.sw > dim.cw + 40, `${tag} 表格可横向滚动（${dim.sw} > ${dim.cw}）`);
    const idx0 = await box(page.locator('.zz-applist tbody tr:first-child td.zz-idx-col'));
    const sel0 = await box(page.locator('.zz-applist tbody tr:first-child td.zz-sel-col'));
    const col0 = await box(page.locator('.zz-applist tbody tr:first-child td').nth(2));
    await page.screenshot({ path: `${out}/narrow-${name}-${w}-0.png` });
    await swipeLeft(page, page.locator('.zz-applist .el-table__body-wrapper').first());
    const scrolled = await sc.evaluate((e) => e.scrollLeft);
    check(scrolled > 80, `${tag} 手指左滑 scrollLeft=${scrolled.toFixed(0)}`);
    const idx1 = await box(page.locator('.zz-applist tbody tr:first-child td.zz-idx-col'));
    const sel1 = await box(page.locator('.zz-applist tbody tr:first-child td.zz-sel-col'));
    const col1 = await box(page.locator('.zz-applist tbody tr:first-child td').nth(2));
    check(Math.abs(idx1.x - idx0.x) <= 1 && Math.abs(sel1.x - sel0.x) <= 1, `${tag} 左滑后齿轮序号 x ${idx0.x.toFixed(0)}→${idx1.x.toFixed(0)}、勾选 x ${sel0.x.toFixed(0)}→${sel1.x.toFixed(0)} 不动（冻结）`);
    check(col1.x < col0.x - 60, `${tag} 编号列被滑走 x ${col0.x.toFixed(0)}→${col1.x.toFixed(0)}`);
    check(idx1.width + sel1.width === 80, `${tag} 冻结组宽 ${idx1.width}+${sel1.width} = 80`);
    check((await page.locator('.zz-applist .el-table.is-scrolling-middle').count()) === 1, `${tag} 左滑后冻结组右缘出阴影（is-scrolling-middle）`);
    await page.screenshot({ path: `${out}/narrow-${name}-${w}-1.png` });
    const hdr = await alignmentOf(page);
    check(hdr.bad.length === 0, `${tag} 横滑后表头与首行逐列对齐 ${hdr.bad.join(' | ')}`);

    // 滑到底：操作列仍在视口内（右 sticky）；钮 ≥44×44（手机是「操作」钮，点开底部面板）
    await sc.evaluate((e) => (e.scrollLeft = e.scrollWidth));
    await page.waitForTimeout(200);
    const op = page.locator('.zz-applist tbody tr:first-child td.col-ops .zz-op').first();
    check(await op.isVisible(), `${tag} 滑到底看得见操作钮`);
    const ob = await hitBox(op);
    check(ob.vis.w >= 44 && ob.vis.h >= 44, `${tag} 表内操作钮 ${fmt(ob)} ≥44×44`);
    const op2 = page.locator('.zz-applist tbody tr:nth-child(2) td.col-ops .zz-op').first();
    const o2 = await box(op2);
    await page.touchscreen.tap(o2.x + o2.width / 2, o2.y + o2.height / 2);
    if (w < 768) {
      await page.locator('.ras-drawer .zz-op').first().waitFor({ timeout: 4000 }).then(() => check(true, `${tag} 点「操作」钮 → 底部操作面板`)).catch(() => check(false, `${tag} 点「操作」钮 → 底部操作面板`));
      await page.keyboard.press('Escape');
      await page.waitForTimeout(400);
    } else if (name === 'sales') {
      await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 4000 }).then(() => check(true, `${tag} 点操作钮 → 触发该钮`)).catch(() => check(false, `${tag} 点操作钮 → 触发该钮`));
      await page.goBack();
      await page.waitForSelector('.zz-applist .el-table__body tbody tr');
    } else {
      await page.locator('.el-dialog__title', { hasText: '商品详情' }).waitFor({ timeout: 4000 }).then(() => check(true, `${tag} 点操作钮 → 触发该钮`)).catch(() => check(false, `${tag} 点操作钮 → 触发该钮`));
      await page.keyboard.press('Escape');
      await page.waitForTimeout(300);
    }
    const opF = await fontOf(op);
    check(opF === 14, `${tag} 操作钮字号 ${opF}px = 14`);
    await page.screenshot({ path: `${out}/narrow-${name}-${w}-2.png` });
    await sc.evaluate((e) => (e.scrollLeft = 0));

    // 勾选 → 批量条
    await page.locator('.zz-applist tbody tr:nth-child(2) td.zz-sel-col').tap();
    await page.locator('.zz-batch').waitFor();
    check((await page.locator('.zz-batch-n').innerText()).includes('1'), `${tag} 点勾选格 → 批量条「已选 1 项」`);
    const bb = await hitBox(page.locator('.zz-batch-btn', { hasText: '取消' }));
    check(hitOk({ ...bb, probeOk: true }), `${tag} 批量条「取消」${fmt(bb)}`);
    await page.locator('.zz-batch-btn', { hasText: '取消' }).tap();
    check((await page.locator('.zz-batch').count()) === 0, `${tag} 取消 → 批量条消失`);

    // 齿轮：列配置
    const cols0 = await page.locator('.zz-applist .el-table__header th').count();
    await page.locator('.zz-applist th.zz-idx-col .bt-gear').tap();
    await page.locator('.bt-cfg').waitFor();
    const gearHit = await hitBox(page.locator('.zz-applist th.zz-idx-col .bt-gear'));
    check(gearHit.hit.w >= 40 && gearHit.hit.h >= 40, `${tag} 齿轮 ${fmt(gearHit)}`);
    const firstOpt = page.locator('.bt-cfg-row').nth(0).locator('.el-checkbox');
    const firstLabel = (await page.locator('.bt-cfg-row').nth(0).innerText()).trim();
    await firstOpt.tap();
    await page.waitForTimeout(250);
    const cols1 = await page.locator('.zz-applist .el-table__header th').count();
    check(cols1 === cols0 - 1, `${tag} 齿轮里取消「${firstLabel}」→ 列 ${cols0}→${cols1}`);
    await page.locator('.bt-cfg-head .el-button', { hasText: '恢复默认' }).tap();
    await page.waitForTimeout(250);
    check((await page.locator('.zz-applist .el-table__header th').count()) === cols0, `${tag} 恢复默认 → 列数回到 ${cols0}`);
    await page.keyboard.press('Escape');
    await page.mouse.click(w - 4, 4);

    // 点行 → 详情
    await page.locator('.zz-applist tbody tr:first-child td').nth(3).tap();
    if (name === 'sales') {
      await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 5000 });
      check(true, `${tag} 点行 → 进入单据详情`);
    } else {
      await page.locator('.el-dialog__title', { hasText: '商品详情' }).waitFor({ timeout: 5000 });
      check(true, `${tag} 点行 → 商品详情`);
    }
    check(errs.length === 0, `${tag} 无页面报错 ${errs.join(';')}`);
    await ctx.close();
  }

  // ───── 卡片开关：可切卡片、偏好存本机、刷新保持 ─────
  {
    const tag = `${w}×${h} 卡片开关`;
    const { ctx, page } = await open({ width: w, height: h }, '/sales/orders');
    await page.waitForSelector('.zz-applist .el-table__body tbody tr');
    const sw = await hitBox(page.locator('.zz-seg-btn[data-view=card]'));
    check(sw.hit.h >= 40 && sw.hit.w >= 40, `${tag} 「卡片」切换钮 ${fmt(sw)}`);
    await page.locator('.zz-seg-btn[data-view=card]').tap();
    await page.waitForSelector('.zz-card');
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'card' && (await page.locator('.zz-applist .el-table').count()) === 0, `${tag} 切到卡片`);
    check((await page.evaluate(() => localStorage.getItem('zz:list-view'))) === 'card', `${tag} 偏好存 localStorage`);
    await page.reload();
    await page.waitForSelector('.zz-card');
    check(true, `${tag} 刷新后仍是卡片`);
    await page.screenshot({ path: `${out}/narrow-sales-${w}-card.png` });
    await page.locator('.zz-seg-btn[data-view=table]').tap();
    await page.waitForSelector('.zz-applist .el-table__body tbody tr');
    check(true, `${tag} 切回表格`);
    await ctx.close();
  }

  // ───── 侧栏子菜单：右侧弹层 ─────
  {
    const tag = `${w}×${h} 侧栏弹层`;
    const { ctx, page } = await open({ width: w, height: h }, '/sales/orders');
    await page.waitForSelector('.zz-fold');
    check((await page.locator('.zz-side .el-sub-menu').count()) === 0, `${tag} 窄屏侧栏不再是手风琴`);
    await page.locator('.zz-fold').tap();
    await page.locator('.zz-side.is-open').waitFor();
    const nav = await box(page.locator('.zz-nav-item').first());
    const navF = await fontOf(page.locator('.zz-nav-item').first());
    check(Math.abs(nav.height - 40) <= 1 && navF === 14, `${tag} 一级项 14px / 高 ${nav.height.toFixed(0)}（管家婆 ≈40）`);
    await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
    const fly = page.locator('.zz-fly');
    await fly.waitFor();
    const side = await box(page.locator('.zz-side.is-open'));
    const fb = await box(fly);
    check(Math.abs(fb.x - (side.x + side.width)) <= 1, `${tag} 弹层紧贴侧栏右缘 x=${fb.x.toFixed(0)}`);
    check(fb.width <= 269.5 && fb.x + fb.width <= w && fb.y >= 0 && fb.y + fb.height <= h, `${tag} 弹层 ${fb.width.toFixed(0)}×${fb.height.toFixed(0)} 完整在视口内`);
    check((await fontOf(fly.locator('.zz-fly-item').first())) === 14 && (await fly.locator('.zz-fly-title').innerText()).includes('销售'), `${tag} 弹层标题「销售管理」红字、子项 14px`);
    const tc = await fly.locator('.zz-fly-title').evaluate((e) => getComputedStyle(e).color);
    check(tc === 'rgb(255, 77, 79)', `${tag} 标题红色（${tc}）`);
    const fi = await hitBox(fly.locator('.zz-fly-item').first());
    check(fi.vis.h >= 26 && fi.vis.h <= 30 && fi.hit.h >= 40, `${tag} 子项行 ${fmt(fi)}`);
    await page.screenshot({ path: `${out}/narrow-flyout-${w}.png` });
    await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
    check((await page.locator('.zz-fly').count()) === 0, `${tag} 再点同一项 → 收起`);
    await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
    await page.locator('.zz-fly').waitFor();
    await page.locator('.zz-fly .zz-fly-item', { hasText: /^\s*销售订单\s*$/ }).tap();
    await page.waitForURL(/\/sales\/orders$/, { timeout: 5000 });
    check((await page.locator('.zz-side.is-open').count()) === 0 && (await page.locator('.zz-fly').count()) === 0, `${tag} 点子项 → 进入列表，抽屉与弹层收起`);
    await ctx.close();
  }
}

// ───── 桌面 ≥1024 不回退 ─────
for (const [w, h] of [[1024, 768], [1440, 900]]) {
  for (const [path, title] of [['/sales/orders', '销售订单'], ['/goods', '商品']]) {
    const tag = `${w}×${h} ${title}`;
    const { ctx, page } = await open({ width: w, height: h }, path, { touch: false });
    await page.waitForSelector('.zz-applist .el-table__body tbody tr');
    check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'table', `${tag} 桌面仍是表格`);
    check((await page.locator('.zz-viewbar, .zz-idx-col, .zz-nav').count()) === 0, `${tag} 无窄屏专属控件（切换条 / 序号冻结列 / 窄屏导航）`);
    await page.locator('.zz-side > .el-menu').waitFor();
    check((await page.locator('.zz-side > .el-menu').count()) === 1, `${tag} 侧栏仍是 el-menu 手风琴`);
    const row = await box(page.locator('.zz-applist .el-table__body tbody tr').first());
    check(row.height >= 33 && row.height <= 36, `${tag} 行高 ${row.height.toFixed(1)}`);
    check((await page.locator('.zz-applist tbody tr:first-child td.el-table-fixed-column--right').count()) === 1, `${tag} 操作列仍右钉`);
    const opH = await box(page.locator('.zz-applist tbody tr:first-child td.col-ops .zz-op').first().or(page.locator('.zz-applist tbody tr:first-child td.col-ops button').first()));
    check(opH.height >= 24 && opH.height <= 25, `${tag} 桌面操作钮 ${opH.height.toFixed(0)}（24 紧凑钮不变）`);
    const lfb = await box(page.locator('.lfb-add'));
    check(lfb.height >= 39, `${tag} 新增主钮 ${lfb.height.toFixed(0)}（桌面不缩）`);
    if (w === 1440 && path === '/sales/orders') await page.screenshot({ path: `${out}/narrow-desktop-${w}.png` });
    await ctx.close();
  }
}

async function alignmentOf(page) {
  return page.evaluate(() => {
    const ths = [...document.querySelectorAll('.zz-applist .el-table__header-wrapper th')].filter((t) => t.getBoundingClientRect().width > 0);
    const tds = [...document.querySelectorAll('.zz-applist .el-table__body-wrapper tbody tr:first-child td')];
    const bad = [];
    ths.forEach((th, i) => {
      const a = th.getBoundingClientRect();
      const b = tds[i] && tds[i].getBoundingClientRect();
      if (!b || Math.abs(a.left - b.left) > 1 || Math.abs(a.width - b.width) > 1) bad.push(`${i}: th ${a.left.toFixed(0)}/${a.width.toFixed(0)} td ${b ? b.left.toFixed(0) + '/' + b.width.toFixed(0) : '-'}`);
    });
    return { bad };
  });
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
