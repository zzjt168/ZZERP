// 触控批次 2 e2e：商品批量条（US-005）/ 摄像头扫码（US-007）/ 分类多选抽屉（US-008）/ 仓库「已选 N 个」弹窗（US-009）。
// 前置同 e2e-p1：后端（:8765，一次性数据目录 + seed-demo.mjs + seed-categories.py）与 `npm run dev`（:5173）已在跑。
// 用法：node scripts/e2e-picks.mjs [前端地址] [后端地址]   E2E_OUT 截图目录；CHROME_PATH 指向 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { fmt, hitBox, hitOk } from './hit.mjs';
import { advChip, advConfirm, openAdv } from './lfb.mjs';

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

// 补灌：东莞仓 / 深圳仓各一张订单（默认仓已有），用来验仓库多选
const have = new Set(((await call('/api/erp/docs?type=so&limit=200')).rows || []).map((r) => r.warehouse));
for (const wh of ['东莞仓', '深圳仓']) {
  if (have.has(wh)) continue;
  await call('/api/erp/docs', {
    type: 'so', partner: '演示客户（测试）', doc_date: '2026-12-12', warehouse: wh, note: `picks e2e ${wh}`, salesperson: login.user,
    lines: [{ sku: 'T-0001', product_name: '端子 2.54mm 公头', qty: 1, price: 0.5, unit: 'PCS', amount: 0.5 }],
  });
}

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || '/usr/local/bin/google-chrome',
  headless: true,
  args: ['--no-sandbox', '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
});
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};
const NARROW = { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2, permissions: ['camera'] };
const WIDE = { viewport: { width: 1920, height: 1080 } };
const tap = (loc, narrow) => (narrow ? loc.tap() : loc.click());
const box = (loc) => loc.boundingBox();

async function open(opts, path) {
  const ctx = await browser.newContext(opts);
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  await page.goto(web + path);
  return { ctx, page };
}

for (const [name, opts] of [['390', NARROW], ['1920', WIDE]]) {
  const narrow = name === '390';
  const tag = name;
  const rowSel = narrow ? '.zz-card' : '.zz-applist .el-table__body tbody tr';

  // ───── US-005：商品列表勾选 + 批量条 ─────
  {
    const { ctx, page } = await open(opts, '/goods');
    await page.waitForSelector(rowSel);
    if (narrow) {
      const t = await box(page.locator('.zz-card .zz-card-title').first());
      await page.mouse.move(t.x + 10, t.y + 5);
      await page.mouse.down();
      await page.waitForTimeout(650);
      await page.mouse.up();
      await page.locator('.zz-batch').waitFor();
      const cb = await box(page.locator('.zz-card-check').first());
      check(cb.width >= 40 && cb.height >= 40, `${tag} 商品卡勾选热区 ${cb.width.toFixed(0)}×${cb.height.toFixed(0)} ≥ 40`);
      await page.locator('.zz-card').nth(1).tap();
    } else {
      const cell = await box(page.locator('.zz-sel-col').nth(1));
      check(cell.width >= 40 && cell.height >= 32, `${tag} 商品表勾选格 ${cell.width.toFixed(0)}×${cell.height.toFixed(0)} ≥ 40×32`);
      await page.locator('.zz-sel-col').nth(1).click({ position: { x: 4, y: 4 } });
      await page.locator('.zz-sel-col').nth(2).click({ position: { x: 4, y: 4 } });
    }
    await page.locator('.zz-batch').waitFor();
    const n = (await page.locator('.zz-batch-n').innerText()).trim();
    check(n === '已选 2 项', `${tag} 商品批量条：${n}`);
    const ex = page.locator('.zz-batch .zz-op', { hasText: '导出所选' });
    const eb = await box(ex);
    if (narrow) {
      const hb = await hitBox(ex);
      check(hb.vis.h >= 44 && hb.hit.w >= 44, `${tag} 「导出所选」${fmt(hb)}（12-13 起 .zz-op 视觉 ≥44）`);
    } else check(eb.height >= 24 && eb.width >= 40, `${tag} 「导出所选」${eb.width.toFixed(0)}×${eb.height.toFixed(0)} ≥ 40×24（桌面紧凑钮）`);
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 8000 }), tap(ex, narrow)]);
    check(/商品资料_所选2条/.test(dl.suggestedFilename()), `${tag} 导出所选文件名：${dl.suggestedFilename()}`);
    await page.screenshot({ path: `${out}/picks-goods-batch-${name}.png` });
    await ctx.close();
  }

  // ───── US-008：分类多选 ─────
  {
    const { ctx, page } = await open(opts, '/goods');
    await page.waitForSelector(rowSel);
    if (narrow) {
      await openAdv(page);
      const trig = page.locator('.lfb-pick[data-picker=cat]');
      const tb = await box(trig);
      const hb = await hitBox(trig);
      check(hb.vis.h >= 26 && hb.vis.h <= 30 && hb.hit.h >= 40, `${tag} 「分类」按钮 ${fmt(hb)}`);
      check((await trig.innerText()).includes('全部'), `${tag} 未选时显示「全部」`);
      await trig.tap();
      await page.locator('.mss-row').first().waitFor();
      const hs = await Promise.all((await page.locator('.mss-row').all()).map(async (r) => (await box(r)).height));
      check(hs.length >= 3 && hs.every((h) => h >= 40), `${tag} 分类弹窗 ${hs.length} 行，行高均 ≥ 40（${Math.min(...hs).toFixed(0)}）`);
      const gaps = [];
      const rects = await Promise.all((await page.locator('.mss-row').all()).map((r) => box(r)));
      for (let i = 1; i < rects.length; i++) gaps.push(rects[i].y - rects[i - 1].y - rects[i - 1].height);
      check(gaps.every((g) => g >= 5.5), `${tag} 分类弹窗行间距 ≥ 6（${Math.min(...gaps).toFixed(1)}）`);
      await page.locator('.mss-row', { hasText: '连接器' }).tap();
      await page.locator('.mss-row', { hasText: '线材' }).tap();
      check((await page.locator('.mss-n').innerText()).trim() === '已选 2 个', `${tag} 底栏「已选 2 个」`);
      await page.screenshot({ path: `${out}/picks-cat-sheet-${name}.png` });
      await page.locator('.mss-foot .el-button', { hasText: '取消' }).tap();
      check((await trig.innerText()).includes('全部'), `${tag} 取消后不生效`);
      await trig.tap();
      await page.locator('.mss-row', { hasText: '连接器' }).tap();
      await page.locator('.mss-row', { hasText: '线材' }).tap();
      await page.locator('.mss-foot .el-button--primary').tap();
      await page.waitForTimeout(700);
      check((await trig.innerText()).includes('已选 2 个'), `${tag} 确定后按钮显示「已选 2 个」`);
      await advConfirm(page);
      await page.waitForTimeout(700);
    } else {
      await page.locator('.pl-tree .el-tree-node__content', { hasText: '连接器' }).locator('.el-checkbox').click();
      await page.locator('.pl-tree .el-tree-node__content', { hasText: '线材' }).locator('.el-checkbox').click();
      await page.waitForTimeout(700);
    }
    const tags = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(tags.length === 1 && tags[0].includes('分类') && tags[0].includes('连接器') && tags[0].includes('线材'), `${tag} 顶部回显：${tags.join(' / ')}`);
    const cnt = await page.locator(rowSel).count();
    check(cnt === 5, `${tag} 多选并集 5 个商品（${cnt}）`);
    await page.reload();
    await page.waitForSelector(rowSel);
    await page.waitForTimeout(900);
    const t2 = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(t2.length === 1 && t2[0].includes('连接器') && t2[0].includes('线材'), `${tag} 刷新后保留多选：${t2.join(' / ')}`);
    await tap(page.locator('.lfb-tag', { hasText: '分类' }), narrow);
    await page.waitForTimeout(600);
    check((await page.locator('.lfb-tags').count()) === 0, `${tag} 点标签清除多选`);
    await ctx.close();
  }

  // ───── US-009：销售订单「仓库」已选 N 个 ─────
  {
    const { ctx, page } = await open(opts, '/sales/orders');
    await page.waitForSelector(rowSel);
    const total0 = await page.locator(rowSel).count();
    if (narrow) await openAdv(page);
    const trig = page.locator('.lfb-pick[data-picker=wh]');
    const tb = await box(trig);
    if (narrow) {
      const hb = await hitBox(trig);
      check(hb.vis.h >= 26 && hb.vis.h <= 30 && hb.hit.h >= 40, `${tag} 「仓库」按钮 ${fmt(hb)}`);
    } else check(tb.height >= 30, `${tag} 「仓库」按钮 ${tb.width.toFixed(0)}×${tb.height.toFixed(0)}`);
    await tap(trig, narrow);
    await page.locator('.mss-row').first().waitFor();
    const labels = await page.locator('.mss-row').allInnerTexts();
    check(['默认仓', '东莞仓', '深圳仓'].every((w) => labels.some((l) => l.includes(w))), `${tag} 仓库弹窗选项：${labels.join(' / ')}`);
    await tap(page.locator('.mss-row', { hasText: '东莞仓' }), narrow);
    await tap(page.locator('.mss-row', { hasText: '深圳仓' }), narrow);
    check((await page.locator('.mss-n').innerText()).trim() === '已选 2 个', `${tag} 底栏「已选 2 个」`);
    await page.screenshot({ path: `${out}/picks-wh-sheet-${name}.png` });
    await tap(page.locator('.mss-foot .el-button--primary'), narrow);
    await page.waitForTimeout(700);
    check((await trig.innerText()).includes('已选 2 个'), `${tag} 按钮显示「已选 2 个」`);
    if (narrow) {
      await advConfirm(page);
      await page.waitForTimeout(700);
    }
    const n = await page.locator(rowSel).count();
    check(n === 2, `${tag} 只剩东莞仓+深圳仓的订单（${n} / 原 ${total0}）`);
    const tg = (await page.locator('.lfb-tag').allInnerTexts()).map((t) => t.replace(/\s+/g, ''));
    check(tg.some((t) => t.includes('仓库') && t.includes('东莞仓') && t.includes('深圳仓')), `${tag} 顶部回显：${tg.join(' / ')}`);
    const sum = await page.locator('.so-total').innerText();
    check(sum.includes('当前筛选 2 张'), `${tag} 合计跟随筛选：${sum.replace(/\s+/g, ' ').slice(0, 30)}`);
    await page.reload();
    await page.waitForSelector(rowSel);
    await page.waitForTimeout(800);
    check((await page.locator(rowSel).count()) === 2, `${tag} 刷新后记忆仍生效`);
    await tap(page.locator('.lfb-tag', { hasText: '仓库' }), narrow);
    await page.waitForTimeout(600);
    check((await page.locator(rowSel).count()) === total0, `${tag} 点标签清除后回到 ${total0} 张`);
    await ctx.close();
  }
}

// ───── US-007：摄像头扫码（假摄像头 + 假 BarcodeDetector，验证入口→取流→识别→带入搜索） ─────
{
  const ctx = await browser.newContext(NARROW);
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
    window.BarcodeDetector = class {
      async detect() {
        return window.__hit ? [{ rawValue: 'W-0004' }] : [];
      }
    };
  }, [login.token, login.user]);
  const page = await ctx.newPage();
  await page.goto(web + '/goods');
  await page.waitForSelector('.zz-card');
  await openAdv(page);
  await advChip(page, '更多', '扫码').tap();
  const cam = page.locator('.lfb-cam');
  const cb = await box(cam);
  const cbh = await hitBox(cam);
  check(cbh.vis.h >= 26 && cbh.vis.h <= 30 && cbh.hit.h >= 40, `390 「摄像头扫码」按钮 ${fmt(cbh)} 可用（不再置灰：${!(await cam.isDisabled())}）`);
  await cam.tap();
  await page.locator('.cam-video').waitFor();
  await page.waitForFunction(() => {
    const v = document.querySelector('.cam-video');
    return v && v.videoWidth > 0 && !v.paused;
  }, null, { timeout: 8000 });
  check(true, '390 摄像头取流成功（video 正在播放）');
  check((await page.locator('.cam-tip').innerText()).includes('条码放进画面'), '390 扫描中提示');
  await page.screenshot({ path: `${out}/picks-camera-390x844.png` });
  await page.evaluate(() => (window.__hit = true));
  await page.locator('.cam-video').waitFor({ state: 'hidden', timeout: 5000 });
  check(true, '390 识别后弹窗自动关闭');
  await page.waitForTimeout(800);
  const kw = await page.locator('.lfb-search input').inputValue();
  check(kw === 'W-0004', `390 条码带入搜索框：${kw}`);
  const cards = await page.locator('.zz-card').count();
  check(cards === 1, `390 按扫出的编码筛出 ${cards} 张商品卡`);
  check((await page.evaluate(() => navigator.mediaDevices && true)) === true, '390 mediaDevices 可用');
  await ctx.close();

  // 不支持 BarcodeDetector 的浏览器：给原因，不报错
  const ctx2 = await browser.newContext(NARROW);
  await ctx2.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
    delete window.BarcodeDetector;
  }, [login.token, login.user]);
  const p2 = await ctx2.newPage();
  await p2.goto(web + '/goods');
  await p2.waitForSelector('.zz-card');
  await openAdv(p2);
  await advChip(p2, '更多', '扫码').tap();
  await p2.locator('.lfb-cam').tap();
  await p2.locator('.cam-err').waitFor();
  check((await p2.locator('.cam-err').innerText()).includes('不支持摄像头识别'), '390 不支持 BarcodeDetector 时提示改用扫码枪/手输');
  await ctx2.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
