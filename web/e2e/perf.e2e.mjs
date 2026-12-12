// 2000+ 张销售订单列表的排序 / 搜索 / 分页 / 筛选耗时（从点击到首行 DOM 更新）。
// 前置：已 `node scripts/seed-edge.mjs`（默认 2500 单），前端 dev :5173 或 `vite preview`。
import { BASE, setup } from './lib.mjs';

const t = await setup();
const { page, sleep, check } = t;
const FIRST = '.so-table .el-table__body-wrapper tbody';
const sig = () => page.evaluate((sel) => (document.querySelector(sel) || {}).innerText || '', FIRST);

// prepare：铺垫动作（不计时）；trigger：计时的那一下（点击/回车）。量的是“触发 → 首行 DOM 变化”
async function timed(label, prepare, trigger, budgetMs) {
  await prepare();
  const before = await sig();
  const t0 = Date.now();
  await trigger();
  const ms = await page.evaluate(async ([sel, prev, start]) => {
    const t1 = performance.now();
    while (performance.now() - t1 < 4000) {
      const cur = (document.querySelector(sel) || {}).innerText || '';
      if (cur !== prev) return Date.now() - start;
      await new Promise((r) => requestAnimationFrame(r));
    }
    return -1;
  }, [FIRST, before, t0]);
  console.log(`  ${label}: ${ms < 0 ? '未变化' : ms + ' ms'}`);
  check(`${label} < ${budgetMs}ms`, ms >= 0 && ms < budgetMs, ms + 'ms');
  return ms;
}
const noop = async () => {};

const loadT0 = Date.now();
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
console.log('  首次进入列表（取2000张+渲染）:', Date.now() - loadT0, 'ms');
await sleep(500);
const total = await page.locator('.so-pager .so-total').innerText();
console.log('  ', total.replace(/\s+/g, ' '));

const th = (name) => page.locator('.so-table .el-table__header th', { hasText: name }).first();
await timed('点表头排序（客户名称升序，2000行全量）', noop, () => th('客户名称').click(), 400);
await timed('点表头排序（订货金额升序）', noop, () => th('订货金额').click(), 400);
await timed('再点：订货金额降序', noop, () => th('订货金额').click(), 400);
await timed('翻到第 2 页', noop, () => page.locator('.el-pagination .number', { hasText: /^2$/ }).click(), 300);
await timed('翻到第 40 页', noop, () => page.locator('.el-pagination .number', { hasText: /^40$/ }).click(), 300);
await timed('每页 100 条', async () => { await page.locator('.el-pagination .el-select').click(); await sleep(300); }, () => page.locator('.el-select-dropdown__item:visible', { hasText: '100条/页' }).click(), 500);
await timed('服务端搜索（备注含“压测备注 100”）', () => page.getByPlaceholder('单号 / 备注 / 商品').fill('压测备注 100'), () => page.getByRole('button', { name: '查询' }).click(), 1200);
await timed('清空搜索重新取 2000 张', () => page.getByPlaceholder('单号 / 备注 / 商品').fill(''), () => page.getByRole('button', { name: '查询' }).click(), 1500);
await timed('状态筛选：已过账', async () => { await page.locator('.so-toolbar .el-select').first().click(); await sleep(300); }, () => page.locator('.el-select-dropdown__item:visible', { hasText: '已过账' }).click(), 1500);

// 商品列表：3000+ 商品，服务端分页
await page.goto(BASE + '/goods');
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row');
const pf = '.pl-table .el-table__body-wrapper .el-table__row:first-child';
const t1 = Date.now();
await page.locator('.pl-pager .el-pagination .number', { hasText: /^5$/ }).click();
await page.waitForFunction((s) => (document.querySelector(s) || {}).innerText && !(document.querySelector(s).innerText.includes('BULK-00001')), pf, { timeout: 4000 }).catch(() => {});
console.log('  商品翻页(服务端分页):', Date.now() - t1, 'ms');
await t.finish();
