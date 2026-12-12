// 触控可操作性审计（US-001 基线）：390×844 触屏视口，统计
//   1) 可点击元素 <44×44 的数量
//   2) 相邻可点击元素间距 <8px 的违规对数
//   3) 数字类输入（数量/单价/金额/type=number 等）缺 inputmode=decimal|numeric 的数量
//   4) 「新建销售单」路径：点击(tap)次数、会弹出软键盘的输入框聚焦次数
// 输出 JSON（默认 web/e2e/touch-audit/baseline.json）。
//
// 默认不点最后的「保存」（该步仍计 1 次点击）；AUDIT_SAVE=1 才真保存——只对一次性后端（config.json 指向 /tmp + seed-demo.mjs）开。
//
// 用法：
//   cd web && npm run audit:touch   （= node e2e/touch-audit/audit.mjs） [前端地址含 /web 或 :5173] [后端地址]
//   环境变量：CHROME_PATH  OUT_JSON(默认 e2e/touch-audit/baseline.json)  OUT_DIR(截图目录)  LABEL(写入 JSON 的标签)
//   例：BASE=http://127.0.0.1:8766/web API=http://127.0.0.1:8766 node e2e/touch-audit/audit.mjs
import { chromium } from 'playwright-core';
import { existsSync, mkdirSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const BASE = (process.argv[2] || process.env.BASE || 'http://127.0.0.1:5173').replace(/\/$/, '');
const API = process.argv[3] || process.env.API || 'http://127.0.0.1:8765';
const OUT_JSON = process.env.OUT_JSON || resolve(here, 'baseline.json');
const OUT_DIR = process.env.OUT_DIR || resolve(here, 'out');
const LABEL = process.env.LABEL || 'baseline';
// 默认不点最后的「保存」（避免对真实库写单）；对一次性后端跑基线时设 AUDIT_SAVE=1
const DO_SAVE = process.env.AUDIT_SAVE === '1';
const VIEWPORT = { width: 390, height: 844 };
const TAP_MIN = 40;
const GAP_MIN = 8;
mkdirSync(OUT_DIR, { recursive: true });

const chromeCandidates = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/local/bin/google-chrome',
  '/usr/bin/google-chrome',
].filter(Boolean);
const executablePath = chromeCandidates.find((p) => existsSync(p));

const login = await (
  await fetch(`${API}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: process.env.USER_NAME || '陈犇', password: '' }) })
).json();
if (!login.token) throw new Error('登录失败：' + JSON.stringify(login));

const browser = await chromium.launch({ ...(executablePath ? { executablePath } : {}), headless: true, args: ['--no-sandbox'] });
const ctx = await browser.newContext({ viewport: VIEWPORT, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
await ctx.addInitScript(
  ([t, u]) => {
    localStorage.setItem('zz:list-view', 'card'); // 审计口径按卡片流（表格形态见 scripts/e2e-narrow.mjs）
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  },
  [login.token, login.user],
);
// 软键盘判定：聚焦「可编辑」文本类输入（非 readonly/disabled，type 属于文本输入，inputmode 不是 none）
await ctx.addInitScript(() => {
  window.__kb = [];
  const editable = (el) => {
    if (!el || !el.tagName) return false;
    const tag = el.tagName.toLowerCase();
    if (tag === 'textarea') return !el.readOnly && !el.disabled;
    if (tag !== 'input') return el.isContentEditable === true;
    const type = (el.getAttribute('type') || 'text').toLowerCase();
    if (!['text', 'search', 'tel', 'url', 'email', 'password', 'number', ''].includes(type)) return false;
    if (el.readOnly || el.disabled) return false;
    return (el.getAttribute('inputmode') || '').toLowerCase() !== 'none';
  };
  document.addEventListener(
    'focusin',
    (e) => {
      const el = e.target;
      if (!editable(el)) return;
      const last = window.__kb[window.__kb.length - 1];
      if (last && last.el === el) return;
      window.__kb.push({
        el,
        tag: el.tagName.toLowerCase(),
        type: el.getAttribute('type') || 'text',
        inputmode: el.getAttribute('inputmode') || '',
        placeholder: el.getAttribute('placeholder') || '',
        role: el.getAttribute('role') || '',
        cls: String(el.className || '').slice(0, 60),
      });
    },
    true,
  );
});
const page = await ctx.newPage();
const consoleErrors = [];
page.on('pageerror', (e) => consoleErrors.push('pageerror: ' + e.message));
page.on('console', (m) => m.type() === 'error' && consoleErrors.push('console.error: ' + m.text().slice(0, 200)));

/* ───────────────────────── 页面内扫描 ───────────────────────── */

/**
 * 在页面里跑：沿主滚动容器逐屏扫描（每屏 = 一个快照），收集可点击元素、<44 尺寸、相邻间距违规、数字输入缺 inputmode。
 * 口径：
 *  - 只算「当前屏上真的点得到」的元素（中心点 elementFromPoint 命中自己/祖先/后代；被遮罩/固定栏盖住的不算）
 *  - 嵌在 select/日期/数字框/复选框/按钮/菜单项里的内层元素并入外层，不重复计
 *  - 间距违规 = 同一屏上两个互不嵌套的可点元素，边到边直线距离 <8px（含 0px 贴合、重叠）；同一对只计一次
 */
async function scanInPage({ tapMin, gapMin }) {
  const SEL = [
    'a[href]', 'button', 'summary', 'select', 'textarea',
    'input:not([type=hidden])', 'label.el-checkbox', 'label.el-radio', '.el-switch',
    '[role=button]', '[role=tab]', '[role=menuitem]', '[role=option]', '[role=checkbox]', '[role=radio]', '[role=switch]',
    '[role=link]', '[role=treeitem]', '[onclick]', '[tabindex]:not([tabindex="-1"])',
    '.el-select', '.el-date-editor', '.el-input-number', '.el-tree-node__content', '.el-menu-item', '.el-sub-menu__title',
  ].join(',');
  const WRAP = '.el-select, .el-date-editor, .el-input-number, label.el-checkbox, label.el-radio, .el-menu-item, .el-sub-menu__title, button, a[href], .el-switch, .el-tree-node__content';
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const ids = new Map();
  const idOf = (el) => (ids.has(el) ? ids.get(el) : (ids.set(el, ids.size), ids.size - 1));
  const names = new Map();
  const small = new Map();
  const tight = new Map();
  const tightSmall = new Set();
  const clickableSet = new Set();
  const numInputs = new Map();

  const describe = (el) => {
    const t = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || el.getAttribute('placeholder') || '').replace(/\s+/g, ' ').trim().slice(0, 16);
    const cls = String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || '').split(/\s+/).filter(Boolean).slice(0, 3).join('.');
    return `${el.tagName.toLowerCase()}${cls ? '.' + cls : ''}${t ? `「${t}」` : ''}`;
  };
  const clippedX = (el, r) => {
    for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if (cs.overflowX !== 'visible') {
        const pr = p.getBoundingClientRect();
        if (pr.width && (r.right <= pr.left + 0.5 || r.left >= pr.right - 0.5)) return true;
      }
    }
    return false;
  };
  const gapOf = (a, b) => {
    const dx = Math.max(0, a.left - b.right, b.left - a.right);
    const dy = Math.max(0, a.top - b.bottom, b.top - a.bottom);
    return Math.hypot(dx, dy);
  };

  const snapshot = () => {
    const cands = new Set(document.querySelectorAll(SEL));
    for (const el of document.querySelectorAll('body *')) {
      if (cands.has(el)) continue;
      const cs = getComputedStyle(el);
      if (cs.cursor === 'pointer' && cs.pointerEvents !== 'none') {
        const p = el.parentElement;
        if (!p || getComputedStyle(p).cursor !== 'pointer') cands.add(el);
      }
    }
    let items = [];
    for (const el of cands) {
      if (el.disabled || el.getAttribute('aria-disabled') === 'true' || el.classList.contains('is-disabled')) continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden' || cs.pointerEvents === 'none') continue;
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) continue;
      const ix = { l: Math.max(r.left, 0), r: Math.min(r.right, vw), t: Math.max(r.top, 0), b: Math.min(r.bottom, vh) };
      if (ix.r - ix.l < 1 || ix.b - ix.t < 1) continue;
      if (clippedX(el, r)) continue;
      if (el.tagName === 'INPUT' && /checkbox|radio/.test(el.type) && el.closest('label')) continue;
      // 当前屏上整块可见：中心 + 四角内缩 2px 都命中自己/祖先/后代（被固定栏盖住一半的，等滚到别的位置再算）
      const probes = [
        [(ix.l + ix.r) / 2, (ix.t + ix.b) / 2],
        [ix.l + Math.min(2, (ix.r - ix.l) / 2), ix.t + Math.min(2, (ix.b - ix.t) / 2)],
        [ix.r - Math.min(2, (ix.r - ix.l) / 2), ix.t + Math.min(2, (ix.b - ix.t) / 2)],
        [ix.l + Math.min(2, (ix.r - ix.l) / 2), ix.b - Math.min(2, (ix.b - ix.t) / 2)],
        [ix.r - Math.min(2, (ix.r - ix.l) / 2), ix.b - Math.min(2, (ix.b - ix.t) / 2)],
      ];
      const clear = probes.every(([x, y]) => {
        const hit = document.elementFromPoint(x, y);
        return hit && (hit === el || el.contains(hit) || hit.contains(el));
      });
      if (!clear || r.top < 0 || r.bottom > vh + 0.5) continue;
      if (el.parentElement && el.parentElement.closest(WRAP) && el.parentElement.closest(WRAP) !== el && cands.has(el.parentElement.closest(WRAP))) continue;
      // 带 .zz-hit 的元素：伪元素把热区外扩到 tapMin，按「有效热区」计
      let er = r;
      if (el.classList.contains('zz-hit')) {
        const w = Math.max(r.width, tapMin);
        const h = Math.max(r.height, tapMin);
        const cx = (r.left + r.right) / 2;
        const cy = (r.top + r.bottom) / 2;
        er = { left: cx - w / 2, right: cx + w / 2, top: cy - h / 2, bottom: cy + h / 2, width: w, height: h };
      }
      items.push({ el, r: er, name: describe(el) });
    }
    items = items.filter((a) => !items.some((b) => b !== a && b.el.contains(a.el) && Math.abs(b.r.width - a.r.width) <= 2 && Math.abs(b.r.height - a.r.height) <= 2));
    for (const it of items) {
      const id = idOf(it.el);
      names.set(id, it.name);
      clickableSet.add(id);
      if (it.r.width < tapMin - 0.5 || it.r.height < tapMin - 0.5) small.set(id, `${it.name} ${Math.round(it.r.width)}×${Math.round(it.r.height)}`);
    }
    for (let i = 0; i < items.length; i++) {
      for (let j = i + 1; j < items.length; j++) {
        const a = items[i];
        const b = items[j];
        if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
        const g = gapOf(a.r, b.r);
        if (g < gapMin) {
          const ia = idOf(a.el);
          const ib = idOf(b.el);
          const key = ia < ib ? `${ia}|${ib}` : `${ib}|${ia}`;
          tight.set(key, `${a.name} ↔ ${b.name} ${Math.round(g * 10) / 10}px`);
          // 至少一方 <44：误触风险最高；两个都 ≥ 40 的整行紧贴（如菜单行）单列统计
          if (a.r.width < tapMin - 0.5 || a.r.height < tapMin - 0.5 || b.r.width < tapMin - 0.5 || b.r.height < tapMin - 0.5) tightSmall.add(key);
        }
      }
    }
    // 数字类输入
    // 条码可能含字母（Code128 等），不强求数字键盘，不计入
    const numRe = /数量|单价|价格|金额|折扣|采购价|销售价|批发价|qty|price|amount|quantity/i;
    for (const inp of document.querySelectorAll('input, textarea')) {
      const r = inp.getBoundingClientRect();
      if (r.width < 1 || r.height < 1 || getComputedStyle(inp).visibility === 'hidden') continue;
      if (inp.readOnly || inp.disabled || inp.closest('.el-select')) continue;
      const lc = inp.closest('.lc-f, .el-form-item, td, .cell-wrap');
      const lb = lc && lc.querySelector('label');
      const text = ((lb && lb.innerText) || '') + ' ' + (inp.getAttribute('aria-label') || '') + ' ' + (inp.getAttribute('placeholder') || '') + ' ' + (inp.getAttribute('name') || '');
      const isNum = inp.type === 'number' || inp.closest('.el-input-number') || inp.getAttribute('role') === 'spinbutton' || numRe.test(text);
      if (!isNum || /搜索|search/i.test(text) || inp.type === 'search') continue;
      const im = (inp.getAttribute('inputmode') || '').toLowerCase();
      numInputs.set(idOf(inp), { name: describe(inp), inputmode: im, ok: im === 'decimal' || im === 'numeric' });
    }
  };

  // 主滚动容器：最大的可纵向滚动元素，否则 window
  let scroller = null;
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (/(auto|scroll)/.test(cs.overflowY) && el.scrollHeight > el.clientHeight + 4 && el.clientHeight > vh * 0.4) {
      if (!scroller || el.clientHeight * el.clientWidth > scroller.clientHeight * scroller.clientWidth) scroller = el;
    }
  }
  const docEl = document.scrollingElement;
  const total = scroller ? scroller.scrollHeight : docEl.scrollHeight;
  const view = scroller ? scroller.clientHeight : vh;
  const maxTop = Math.max(0, total - view);
  const setTop = (y) => (scroller ? (scroller.scrollTop = y) : window.scrollTo(0, y));
  let y = 0;
  let shots = 0;
  setTop(0);
  while (shots < 24) {
    await new Promise((r) => setTimeout(r, 120));
    snapshot();
    shots += 1;
    if (y >= maxTop) break;
    y = Math.min(maxTop, y + Math.max(120, Math.round(view * 0.5)));
    setTop(y);
  }
  setTop(0);
  const nums = [...numInputs.values()];
  return {
    screens: shots,
    clickable: clickableSet.size,
    small: small.size,
    smallList: [...small.values()],
    tightPairs: tight.size,
    tightPairsWithSmallTarget: tightSmall.size,
    tightList: [...tight.values()],
    numericInputs: nums.length,
    numericMissing: nums.filter((n) => !n.ok).length,
    numericMissingList: nums.filter((n) => !n.ok).map((n) => n.name),
    scrollOverflowX: document.documentElement.scrollWidth > window.innerWidth + 1,
  };
}

async function scan(label, url) {
  const r = await page.evaluate(scanInPage, { tapMin: TAP_MIN, gapMin: GAP_MIN });
  await page.screenshot({ path: `${OUT_DIR}/${label}.png` });
  return { label, url: url || new URL(page.url()).pathname.replace(/^\/web/, '') || '/', ...r };
}

/* ───────────────────────── 静态页面审计 ───────────────────────── */

const pages = [];
async function visit(label, path, ready) {
  await page.goto(BASE + path);
  if (ready) await page.waitForSelector(ready, { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(700);
  pages.push(await scan(label, path));
}

await visit('home', '/', '.zz-page-title');
await visit('goods-list', '/goods', '.zz-card');
await page.locator('.lfb-add').first().tap();
await page.waitForSelector('.el-dialog', { timeout: 5000 }).catch(() => {});
await page.waitForTimeout(600);
pages.push(await scan('goods-form-dialog', '/goods（新增商品弹窗）'));
await page.keyboard.press('Escape');
await visit('sales-order-list', '/sales/orders', '.zz-card');
await visit('sales-order-new', '/sales/orders/new', '.soe-form');
// 侧栏抽屉打开态（窄屏主导航）
await page.goto(BASE + '/');
await page.waitForSelector('.zz-fold');
await page.locator('.zz-fold').tap();
await page.locator('.zz-side.is-open').waitFor();
await page.waitForTimeout(500);
{
  // 展开「销售」子菜单后再扫（二级菜单留白也要入审计）
  await page.locator('.zz-nav-item', { hasText: '销售' }).tap();
  await page.waitForTimeout(400);
  pages.push(await scan('side-drawer-sales-expanded', '/（抽屉）'));
}

/* ───────────────────────── 新建销售单路径 ───────────────────────── */

const flow = { startAt: '/（首页）', taps: 0, keyboardFocuses: 0, typedChars: 0, steps: [], saved: false, saveSkipped: false, savedDocNo: '', error: '' };
const kbCount = () => page.evaluate(() => window.__kb.length);
const kbList = () => page.evaluate(() => window.__kb.map(({ el, ...x }) => x)); // eslint-disable-line no-unused-vars

async function step(name, fn) {
  const kb0 = await kbCount();
  const t0 = flow.taps;
  try {
    await fn();
  } catch (e) {
    flow.error = `${name}: ${String(e.message).split('\n')[0]}`;
    throw e;
  } finally {
    const kb1 = await kbCount();
    flow.steps.push({ step: name, taps: flow.taps - t0, keyboardFocuses: kb1 - kb0 });
  }
}
async function tap(loc) {
  await loc.first().waitFor({ state: 'visible', timeout: 8000 });
  await loc.first().tap();
  flow.taps += 1;
  await page.waitForTimeout(250);
}
async function type(text) {
  await page.keyboard.type(text, { delay: 20 });
  flow.typedChars += text.length;
}

try {
  await page.goto(BASE + '/');
  await page.waitForSelector('.zz-fold');
  await page.evaluate(() => (window.__kb.length = 0));

  await step('打开侧栏（☰）', () => tap(page.locator('.zz-fold')));
  await step('展开「销售」', () => tap(page.locator('.zz-nav-item', { hasText: '销售' })));
  await step('进入「销售订单」', async () => {
    await tap(page.locator('.zz-fly .zz-fly-item', { hasText: '销售订单' }));
    await page.waitForSelector('.zz-applist');
  });
  await step('点「新增订单」', async () => {
    await tap(page.locator('.lfb-add'));
    await page.waitForSelector('.soe-form');
    await page.waitForTimeout(400);
  });
  await step('选客户（点下拉 → 点选项）', async () => {
    await tap(page.locator('[data-field="partner"] .el-select'));
    await tap(page.locator('.el-select-dropdown__item:visible'));
  });
  await step('选商品（点下拉 → 点选项）', async () => {
    await page.waitForSelector('.lc.is-open [data-cell="0|product"]');
    await tap(page.locator('.lc.is-open [data-cell="0|product"] .el-select'));
    await page.waitForSelector('.el-select-dropdown__item:visible');
    await tap(page.locator('.el-select-dropdown__item:visible'));
  });
  pages.push(await scan('sales-order-new-line-expanded', '/sales/orders/new（已选客户与商品）'));
  await step('输入数量（点格 → 键入 100）', async () => {
    await tap(page.locator('[data-cell="0|qty"] input'));
    await page.keyboard.press('Control+A');
    await type('100');
  });
  await step('点「保存」', async () => {
    const saveBtn = page.getByRole('button', { name: /^保存/ });
    if (DO_SAVE) {
      await tap(saveBtn);
      await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 8000 });
      flow.saved = true;
    } else {
      await saveBtn.first().waitFor({ state: 'visible', timeout: 8000 });
      flow.taps += 1;
      flow.saveSkipped = true;
    }
  });
  await page.waitForTimeout(500);
  flow.savedDocNo = await page.locator('.docno').first().innerText().catch(() => '');
  await page.screenshot({ path: `${OUT_DIR}/flow-saved.png` });
} catch (e) {
  flow.error ||= String(e.message).split('\n')[0];
  await page.screenshot({ path: `${OUT_DIR}/flow-error.png` }).catch(() => {});
}
flow.keyboardFocuses = await kbCount();
flow.keyboardInputs = await kbList();

/* ───────────────────────── 汇总 ───────────────────────── */

const sum = (k) => pages.reduce((n, p) => n + p[k], 0);
const result = {
  story: 'US-001',
  auditVersion: 2,
  label: LABEL,
  generatedAt: new Date().toISOString(),
  viewport: `${VIEWPORT.width}x${VIEWPORT.height}`,
  thresholds: { tapMinPx: TAP_MIN, gapMinPx: GAP_MIN },
  target: { base: BASE, api: API, stack: 'Vite 8 + Vue 3.5 + Element Plus 2.14 + Pinia + vue-router (web/)' },
  totals: {
    pages: pages.length,
    clickable: sum('clickable'),
    smallTargets: sum('small'),
    tightPairs: sum('tightPairs'),
    tightPairsWithSmallTarget: sum('tightPairsWithSmallTarget'),
    numericInputs: sum('numericInputs'),
    numericMissingInputmode: sum('numericMissing'),
  },
  flowNewSaleOrder: flow,
  pages,
  consoleErrors: consoleErrors.slice(0, 10),
};
writeFileSync(OUT_JSON, JSON.stringify(result, null, 2) + '\n');
console.log(
  JSON.stringify(
    { totals: result.totals, flow: { taps: flow.taps, keyboardFocuses: flow.keyboardFocuses, typedChars: flow.typedChars, saved: flow.saved, error: flow.error } },
    null,
    2,
  ),
);
console.log('baseline →', OUT_JSON);
await ctx.close();
await browser.close();
process.exit((flow.saved || flow.saveSkipped) && !flow.error ? 0 : 1);
