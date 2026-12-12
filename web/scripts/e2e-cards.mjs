// 列表卡片化 / 筛选条 / 字号三档 / 开单窄屏 e2e：窄屏 390×844 看到卡片、筛选条、可展开明细；宽屏 1920×1080 仍是表格、列配置不退化。
// 前置：后端（:8765，一次性数据目录 + seed-demo）与 `npm run dev`（:5173）已在跑。
// 用法：node scripts/e2e-cards.mjs [前端地址] [后端地址]   环境变量 CHROME_PATH 指向本机 Chrome。
import { chromium } from 'playwright-core';
import { mkdirSync } from 'node:fs';
import { fmt, hitBox, hitOk } from './hit.mjs';
import { ADV_DRAWER, advChip, advClose, advConfirm, openAdv } from './lfb.mjs';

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
    localStorage.setItem('zz:list-view', 'card'); // 这些用例验卡片流；表格形态见 e2e-narrow.mjs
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
  check(box.height >= 44, `卡片高度 ${box.height.toFixed(0)}px ≥ 44`);
  const second = await page.locator('.zz-card').nth(1).boundingBox();
  check(Math.abs(second.y - (box.y + box.height) - 8) <= 1, `卡片间距 ${(second.y - box.y - box.height).toFixed(1)}px = 8`);
  check((await page.locator('.zz-card').first().locator('.zz-status').count()) === 1, '卡片带 1 个状态 Tag');
  check((await page.locator('.zz-card').first().locator('.zz-card-sub').count()) === 2, '卡片带 2 个副字段（+标题共 3 个）');
  check((await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)), '窄屏无横向滚动');
  const fold = await page.locator('.zz-fold').boundingBox();
  check(fold.width >= 40 && fold.height >= 40, `菜单钮热区 ${fold.width}×${fold.height} ≥ 40`);
  await page.screenshot({ path: `${out}/goods-390x844.png` });
  await page.locator('.zz-card').first().locator('.zz-card-title').tap();
  await page.waitForSelector('.el-dialog');
  check((await page.locator('.el-dialog__title').innerText()) === '商品详情', '点商品卡 → 打开商品详情');
  await page.screenshot({ path: `${out}/goods-detail-390x844.png` });
  check((await page.locator('.el-dialog__footer', { hasText: '编辑' }).count()) === 1, '商品详情里有「编辑」入口（窄屏卡片无行内操作）');
  await page.locator('.el-dialog__footer button', { hasText: '关闭' }).tap();
  await page.locator('.zz-fold').tap();
  await page.locator('.zz-side.is-open').waitFor();
  await page.locator('.zz-nav-item', { hasText: /^\s*商品\s*$/ }).tap();
  await page.locator('.zz-fly .zz-fly-item', { hasText: /^\s*商品信息\s*$/ }).waitFor();
  await page.screenshot({ path: `${out}/menu-drawer-390x844.png` });
  check(true, '窄屏侧栏为抽屉，点菜单钮可展开，点一级项右侧弹出子菜单层');
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await page.waitForSelector('.zz-card');
  check((await page.locator('.zz-applist').getAttribute('data-mode')) === 'card', '窄屏 销售订单为卡片模式');
  await page.screenshot({ path: `${out}/sales-390x844.png` });
  const title = await page.locator('.zz-card').first().locator('.zz-card-title').innerText();
  await page.locator('.zz-card').first().locator('.zz-card-title').tap();
  await page.waitForURL(/\/sales\/orders\/\d+$/);
  check(true, `点销售订单卡「${title}」→ 进入详情 ${new URL(page.url()).pathname}`);
  await page.waitForTimeout(600);
  check((await page.locator('.zz-tab', { hasText: '销售订单' }).count()) >= 1, '详情以标签页打开');
  await page.screenshot({ path: `${out}/sales-detail-390x844.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/customers', { hasTouch: true, isMobile: true });
  await page.waitForSelector('iframe[data-legacy="customer_list"]');
  check((await page.locator('.zz-soon').count()) === 0 && (await page.locator('iframe[data-legacy="customer_list"]').getAttribute('src')).includes('embed=1#open=customer_list'), '客户页不再是占位：内嵌旧版「客户」面板');
  await page.screenshot({ path: `${out}/customers-embed-390x844.png` });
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

// ───── 筛选条（窄屏） ─────
const TOUCH = { hasTouch: true, isMobile: true, deviceScaleFactor: 2 };
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders', TOUCH);
  await page.waitForSelector('.zz-card');
  check((await page.locator('.lfb').count()) === 1, '销售订单顶部是 ListFilterBar（旧零散工具栏已去掉）');
  check((await page.locator('.so-toolbar, .pl-toolbar').count()) === 0, '无旧工具栏');
  const btns = await page.locator('.lfb-row .el-button').all();
  const names = await Promise.all(btns.map((b) => b.innerText()));
  check(names.length === 2 && ['新增订单', '高级查询'].every((n) => names.some((x) => x.includes(n))), `窄屏筛选条只剩主按钮 + 高级查询：${names.join(' / ')}`);
  check((await page.locator('.lfb-chip').count()) === 0 && (await page.locator('.lfb-chips').count()) === 0, '窄屏筛选条上无日期 / 状态 / 仓库标签');
  const lfbH = (await page.locator('.lfb').boundingBox()).height;
  check(lfbH <= 64, `窄屏筛选条只占一行（${lfbH.toFixed(0)}px ≤ 64）`);
  const hs = await Promise.all(btns.map((b) => hitBox(b)));
  check(hs.every((b) => hitOk(b)), `快捷按钮视觉 ≈28、热区 ≥ 40：${hs.map(fmt).join(' | ')}`);
  check((await page.locator('.lfb-adv .el-icon').count()) === 1, '高级查询带漏斗图标');
  await openAdv(page);
  const chipHs = await Promise.all((await page.locator(`${ADV_DRAWER} .lfb-chip`).all()).map((c) => hitBox(c)));
  check(chipHs.length >= 12 && chipHs.every((b) => b.vis.h >= 26 && b.vis.h <= 30 && b.hit.h >= 40), `抽屉内标签按钮 ${chipHs.length} 个，视觉 ≈28、热区高均 ≥ 40`);
  check((await page.locator(`${ADV_DRAWER} .lfb-adv-group`).count()) >= 4, '抽屉分组：日期 / 状态 / 仓库 / 更多');
  await page.screenshot({ path: `${out}/filterbar-adv-390x844.png` });
  await advClose(page);
  check((await page.locator('.lfb select, .lfb .el-select').count()) === 0, '筛选条无下拉框');
  await page.screenshot({ path: `${out}/filterbar-sales-390x844.png` });

  // 标签点选：状态=草稿
  const before = await page.locator('.zz-card').count();
  await openAdv(page);
  await advChip(page, '状态', '草稿').tap();
  await advConfirm(page);
  await page.waitForFunction((n) => document.querySelectorAll('.zz-card').length < n, before);
  const drafts = await page.locator('.zz-card .zz-status', { hasText: '草稿' }).count();
  check(drafts === (await page.locator('.zz-card').count()) && drafts >= 1, `状态=草稿 后只剩草稿卡 ${drafts} 张`);
  await openAdv(page);
  await advChip(page, '状态', '草稿').tap();
  await advConfirm(page);
  await page.waitForFunction((n) => document.querySelectorAll('.zz-card').length === n, before);
  check(true, '再点一次标签取消筛选');

  // 日期：自定义 → 抽屉（P1），取消后筛选不变
  await openAdv(page);
  await advChip(page, '日期', '自定义').tap();
  await page.locator(`${ADV_DRAWER} .lfb-adv-range .lfb-date`).first().waitFor();
  check(true, '日期「自定义」在抽屉里露出起止日期');
  await advClose(page);
  check((await page.locator('.lfb-tags').count()) === 0, '关闭抽屉不确定 → 筛选不变');

  // 搜索防抖 300ms
  await page.waitForTimeout(600);
  let reqs = 0;
  page.on('request', (r) => r.url().includes('/api/erp/docs?') && reqs++);
  const input = page.locator('.lfb-search input');
  await input.click();
  await page.keyboard.type('联创五金', { delay: 40 });
  await page.waitForTimeout(150);
  check(reqs === 0, `输入后 300ms 内不发请求（${reqs}）`);
  await page.waitForTimeout(500);
  check(reqs === 1, `停止输入后只发 1 次请求（${reqs}）`);
  await page.waitForFunction(() => document.querySelectorAll('.zz-card').length === 1);
  check(true, '搜索「联创五金」→ 1 张卡（q 同时匹配客户名）');
  await input.fill('');
  await page.locator('.lfb-search .el-input__clear').click({ trial: true }).catch(() => {});

  // 扫码：聚焦输入框 + 摄像头扫码入口可用
  await openAdv(page);
  await advChip(page, '更多', '扫码').tap();
  await page.locator('.lfb-scan').waitFor();
  check(await page.evaluate(() => !!document.activeElement.closest('.lfb-scan')), '扫码：扫码枪输入框已聚焦');
  check(!(await page.locator('.lfb-cam').isDisabled()), '摄像头扫码入口可点（US-007）');
  await page.screenshot({ path: `${out}/filterbar-scan-390x844.png` });
  await page.keyboard.type('XSDD2612100001');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.querySelectorAll('.zz-card').length === 1);
  check((await input.inputValue()) === 'XSDD2612100001', '扫码枪输入 + 回车 → 搜索框带入并筛选');
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/goods', TOUCH);
  await page.waitForSelector('.zz-card');
  const names = await page.locator('.lfb-row .el-button').allInnerTexts();
  check(['新增商品', '高级查询'].every((n) => names.some((x) => x.includes(n))), `商品页窄屏按钮：${names.join(' / ')}`);
  await page.locator('.lfb-search input').fill('端子');
  await page.waitForTimeout(700);
  check((await page.locator('.zz-card').count()) === 2, '商品搜索「端子」→ 2 张卡');
  await page.screenshot({ path: `${out}/filterbar-goods-390x844.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/goods');
  await page.waitForSelector('.zz-applist .el-table');
  check((await page.locator('.lfb-row .el-button').count()) === 3, '宽屏筛选条同样有三个快捷按钮');
  check((await page.locator('.lfb-chip').count()) === 0, '宽屏商品页分类走左侧树，不重复出标签');
  await page.screenshot({ path: `${out}/filterbar-goods-1920x1080.png` });
  await ctx.close();
}

// ───── 字体大小三档 ─────
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/settings', TOUCH);
  await page.waitForSelector('.st-level');
  const fs = () => page.evaluate(() => ({
    base: getComputedStyle(document.documentElement).getPropertyValue('--font-base').trim(),
    body: parseFloat(getComputedStyle(document.body).fontSize),
    ls: localStorage.getItem('zezong_font_level'),
  }));
  let f = await fs();
  check(f.base === '14px' && f.body === 14, `默认标准 --font-base=${f.base}`);
  await page.locator('.st-level[data-font-option="large"]').tap();
  f = await fs();
  check(f.base === '16.1px' && Math.abs(f.body - 16.1) < 0.01 && f.ls === 'large', `设置页选「大」→ ${f.base}，已存 localStorage`);
  await page.locator('.st-level[data-font-option="xlarge"]').tap();
  f = await fs();
  check(f.base === '18.2px' && f.ls === 'xlarge', `选「特大」→ ${f.base}`);
  await page.screenshot({ path: `${out}/settings-font-390x844.png` });
  await page.reload();
  await page.waitForSelector('.st-level');
  check((await fs()).base === '18.2px', '刷新后字号保持');
  await ctx.close();
}
{
  // 顶栏 Aa 快捷切换 + 卡片 / 表格 / 控件 跟随
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders', TOUCH);
  await page.waitForSelector('.zz-card');
  const t0 = await page.locator('.zz-card-title').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  const inp0 = (await page.locator('.lfb-search .el-input__wrapper').boundingBox()).height;
  await page.locator('[data-testid="font-switch"]').tap();
  await page.locator('.el-dropdown-menu__item[data-font-option="xlarge"]').tap();
  await page.waitForTimeout(300);
  const t1 = await page.locator('.zz-card-title').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  await openAdv(page);
  const chip = await page.locator(`${ADV_DRAWER} .lfb-chip`).first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  await advClose(page);
  check(t1 > t0 * 1.25, `顶栏 Aa 切「特大」：卡片标题 ${t0.toFixed(1)} → ${t1.toFixed(1)}px`);
  check(chip > 14, `筛选标签字号跟随（${chip.toFixed(1)}px）`);
  const inp1 = (await page.locator('.lfb-search .el-input__wrapper').boundingBox()).height;
  check(inp1 >= inp0, `Element Plus 输入框高度不缩小（${inp0.toFixed(0)}→${inp1.toFixed(0)}）`);
  await page.screenshot({ path: `${out}/sales-xlarge-390x844.png` });
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders');
  await page.waitForSelector('.zz-applist .el-table');
  const rowH = () => page.locator('.el-table__body tr').first().evaluate((e) => e.getBoundingClientRect().height);
  const cellF = () => page.locator('.el-table__body td .cell').first().evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
  const h0 = await rowH();
  const f0 = await cellF();
  await page.locator('[data-testid="font-switch"]').click();
  await page.locator('.el-dropdown-menu__item[data-font-option="large"]').click();
  await page.waitForTimeout(300);
  const h1 = await rowH();
  const f1 = await cellF();
  check(f1 > f0 && h1 > h0, `宽屏表格跟随字号：字 ${f0.toFixed(1)}→${f1.toFixed(1)}px，行高 ${h0.toFixed(0)}→${h1.toFixed(0)}px`);
  await page.screenshot({ path: `${out}/sales-large-1920x1080.png` });
  await ctx.close();
}

// ───── 开单页窄屏适配 ─────
{
  const { ctx, page } = await open({ width: 390, height: 844 }, '/sales/orders', TOUCH);
  await page.waitForSelector('.zz-card');
  await page.locator('.zz-card', { hasText: '草稿' }).first().locator('.zz-card-title').tap();
  await page.waitForURL(/\/sales\/orders\/\d+$/);
  await page.waitForSelector('.lc-sum');
  check((await page.locator('.soe-table').count()) === 0, '窄屏开单页无宽表格');
  check((await page.locator('.lc-body').count()) === 0, '明细默认收起');
  check((await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)), '开单页无横向滚动');
  await page.waitForTimeout(800);
  await page.locator('.lc-sum').first().waitFor({ state: 'visible' });
  const sumH = (await page.locator('.lc-sum').first().boundingBox()).height;
  check(sumH >= 44, `明细行摘要高度 ${sumH.toFixed(0)}px ≥44`);
  const totalBefore = await page.locator('.soe-foot .sum .money').innerText();
  await page.screenshot({ path: `${out}/saleedit-collapsed-390x844.png` });
  await page.locator('.lc-sum').first().tap();
  await page.locator('.lc-body').waitFor();
  check((await page.locator('.lc-body').count()) === 1, '点一行展开编辑（同时只展开一行）');
  const qty = page.locator('.lc-body [data-cell$="|qty"] input');
  await qty.fill('50');
  await page.locator('.lc-body [data-cell$="|price"] input').fill('2');
  await page.locator('.lc-body [data-cell$="|note"] input').click();
  check((await page.locator('.lc-amt').first().innerText()) === '100.00', '改数量 50 × 单价 2 → 行金额 100.00');
  const totalAfter = await page.locator('.soe-foot .sum .money').innerText();
  check(totalAfter !== totalBefore, `底部合计随之变化 ${totalBefore} → ${totalAfter}`);
  await page.screenshot({ path: `${out}/saleedit-expanded-390x844.png` });
  // 底部固定栏：滚到页面最底部/顶部，合计栏都贴着视口底
  await page.locator('.soe').evaluate((e) => (e.scrollTop = 0));
  const foot = await page.locator('.soe-foot').boundingBox();
  check(Math.abs(foot.y + foot.height - 844) <= 2, `底部合计 + 按钮栏固定在视口底部（bottom=${(foot.y + foot.height).toFixed(0)}）`);
  const bh = await Promise.all((await page.locator('.soe-foot .el-button').all()).map((b) => hitBox(b)));
  check(bh.length >= 3 && bh.every((b) => hitOk(b)), `底部按钮 ${bh.length} 个，视觉 ≈28、热区 ≥ 40`);
  const del = await hitBox(page.locator('.lc-del'));
  check(hitOk({ ...del, probeOk: true }), `展开区「删除此行」${fmt(del)}`);
  // 添加行：自动展开新行
  await page.locator('.soe-linebar .el-button', { hasText: '添加行' }).tap();
  await page.waitForFunction(() => document.querySelectorAll('.lc').length === 2 && document.querySelectorAll('.lc-body').length === 1);
  check((await page.locator('.lc').nth(1).locator('.lc-body').count()) === 1, '添加行后新行自动展开、旧行收起');
  await ctx.close();
}
{
  const { ctx, page } = await open({ width: 1920, height: 1080 }, '/sales/orders/3');
  await page.waitForSelector('.soe-table .el-table');
  check((await page.locator('.lc').count()) === 0, '宽屏开单页仍是明细表格');
  await page.screenshot({ path: `${out}/saleedit-1920x1080.png` });
  await ctx.close();
}

await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
