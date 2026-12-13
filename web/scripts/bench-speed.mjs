// 新版网页端「可感知速度」基准：冷缓存 / 热缓存下，登录页与几个高频页从导航到可操作的耗时，
// 以及请求数、传输字节、JS 字节、接口调用明细（找重复请求 / 大包）。
// 用法：node scripts/bench-speed.mjs <站点根，如 http://127.0.0.1:8790/web> [--token <已登录 token>] [--user 陈犇]
//   环境变量：CHROME_PATH（默认 macOS Chrome）  PROFILE=lan|mobile（默认 lan；mobile = 10Mbps/60ms RTT/CPU 4x）
//             RUNS=3（每个场景取中位数）  OUT=结果 JSON 路径  SCENARIOS=login,home,sales,goods,report,neworder（逗号分隔）
// 只读：不写任何单据；登录用已有账号换 token（密码不进命令行/仓库，请用 --token 或空密码的一次性库）。
import { chromium } from 'playwright-core';
import fs from 'node:fs';

const base = (process.argv[2] || 'http://127.0.0.1:8790/web').replace(/\/$/, '');
const origin = new URL(base).origin;
if (/^https:\/\/(127\.0\.0\.1|localhost)/.test(base)) process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';
const arg = (k, d) => {
  const i = process.argv.indexOf('--' + k);
  return i > 0 ? process.argv[i + 1] : d;
};
const PROFILE = process.env.PROFILE || 'lan';
const RUNS = Number(process.env.RUNS || 3);
const OUT = process.env.OUT || '';
const exe = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const PROFILES = {
  lan: null,
  mobile: { down: (10 * 1024 * 1024) / 8, up: (5 * 1024 * 1024) / 8, latency: 60, cpu: 4 },
};

let token = arg('token', '');
let user = arg('user', '陈犇');
if (!token) {
  const j = await (await fetch(origin + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: '' }) })).json();
  if (!j.token) throw new Error('登录失败：请用 --token 传入已登录 token');
  token = j.token;
  user = j.user;
}

const SCENARIOS = {
  login: { path: '/login', ready: 'input', authed: false, viewport: { width: 390, height: 844 } },
  home: { path: '/', ready: '.zz-layout .zz-content', viewport: { width: 1920, height: 1080 } },
  sales: { path: '/sales/orders', ready: '.el-table__body .el-table__row, .zz-card-list .zz-card, .zz-applist .el-table__row', viewport: { width: 1920, height: 1080 } },
  sales390: { path: '/sales/orders', ready: '.el-table__body .el-table__row, .zz-card-list .zz-card, .zz-applist .el-table__row', viewport: { width: 390, height: 844 }, touch: true },
  goods: { path: '/goods', ready: '.el-table__body .el-table__row', viewport: { width: 1920, height: 1080 } },
  report: { path: '/reports/sales', ready: '.el-table__body .el-table__row', viewport: { width: 1920, height: 1080 } },
  neworder: { path: '/sales/orders/new', ready: '.zz-layout .zz-content input', viewport: { width: 1920, height: 1080 } },
};
const wanted = (process.env.SCENARIOS || 'login,home,sales,goods,report,neworder').split(',');

// 自签证书下 Chrome 不会写 HTTP 缓存，热缓存数据会失真；用 SPKI 白名单让它当「受信证书」处理
let certArgs = [];
if (fs.existsSync('/tmp/zz-bench-cert/cert.pem')) {
  const { execSync } = await import('node:child_process');
  const spki = execSync('openssl x509 -in /tmp/zz-bench-cert/cert.pem -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64').toString().trim();
  certArgs = ['--ignore-certificate-errors-spki-list=' + spki];
}
const browser = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', ...certArgs] });
const median = (a) => {
  const s = [...a].sort((x, y) => x - y);
  return s.length ? s[Math.floor(s.length / 2)] : 0;
};

async function throttle(page) {
  const p = PROFILES[PROFILE];
  if (!p) return;
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', { offline: false, downloadThroughput: p.down, uploadThroughput: p.up, latency: p.latency });
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: p.cpu });
}

async function visit(ctx, sc, url) {
  const page = await ctx.newPage();
  await throttle(page);
  const reqs = [];
  page.on('requestfinished', () => {});
  // 页内用 MutationObserver 记下目标元素首次出现的时刻（不经过 playwright 轮询，免得把 CDP 往返算进去）
  await page.addInitScript((selector) => {
    const mark = () => {
      if (window.__zzReady === undefined && document.querySelector(selector)) window.__zzReady = performance.now();
    };
    new MutationObserver(mark).observe(document, { childList: true, subtree: true });
    document.addEventListener('DOMContentLoaded', mark);
  }, sc.ready);
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'commit' });
  let ready = -1;
  try {
    await page.waitForFunction(() => window.__zzReady !== undefined, null, { timeout: 30000, polling: 50 });
    ready = await page.evaluate(() => window.__zzReady);
  } catch (_) {}
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
  const m = await page.evaluate(() => {
    const nav = performance.getEntriesByType('navigation')[0] || {};
    const fcp = (performance.getEntriesByName('first-contentful-paint')[0] || {}).startTime || 0;
    const res = performance.getEntriesByType('resource').map((r) => ({
      name: r.name.replace(location.origin, ''),
      type: r.initiatorType,
      dur: Math.round(r.duration),
      start: Math.round(r.startTime),
      transfer: r.transferSize,
      enc: r.encodedBodySize,
      dec: r.decodedBodySize,
    }));
    return { fcp: Math.round(fcp), dcl: Math.round(nav.domContentLoadedEventEnd || 0), load: Math.round(nav.loadEventEnd || 0), res };
  });
  await page.close();
  const js = m.res.filter((r) => /\.js(\?|$)/.test(r.name));
  const api = m.res.filter((r) => r.name.includes('/api/'));
  const dup = {};
  for (const r of api) dup[r.name] = (dup[r.name] || 0) + 1;
  return {
    wall: Date.now() - t0,
    ready: Math.round(ready),
    fcp: m.fcp,
    requests: m.res.length,
    transferKB: Math.round(m.res.reduce((a, r) => a + (r.transfer || 0), 0) / 1024),
    jsCount: js.length,
    jsKB: Math.round(js.reduce((a, r) => a + (r.transfer || r.enc || 0), 0) / 1024),
    apiCalls: api.map((r) => ({ url: r.name, dur: r.dur, start: r.start, kb: Math.round((r.transfer || r.enc) / 102.4) / 10 })),
    dupApi: Object.entries(dup).filter(([, n]) => n > 1).map(([u, n]) => `${u} x${n}`),
  };
}

const results = {};
for (const id of wanted) {
  const sc = SCENARIOS[id];
  if (!sc) continue;
  const url = base + sc.path;
  const cold = [];
  const warm = [];
  for (let i = 0; i < RUNS; i++) {
    const ctx = await browser.newContext({ viewport: sc.viewport, hasTouch: !!sc.touch, isMobile: !!sc.touch });
    if (sc.authed !== false) {
      await ctx.addInitScript(([t, u]) => {
        localStorage.setItem('zezong_token', t);
        localStorage.setItem('zezong_user', u);
        localStorage.setItem('zz:a2hs-dismissed', '1');
      }, [token, user]);
    }
    cold.push(await visit(ctx, sc, url));
    warm.push(await visit(ctx, sc, url));
    await ctx.close();
  }
  const pick = (arr) => arr.sort((a, b) => a.ready - b.ready)[Math.floor(arr.length / 2)];
  results[id] = { cold: pick(cold), warm: pick(warm) };
  const c = results[id].cold;
  const w = results[id].warm;
  console.log(
    `${id.padEnd(9)} 冷 ready=${String(c.ready).padStart(5)}ms fcp=${String(c.fcp).padStart(5)} req=${String(c.requests).padStart(3)} js=${String(c.jsCount).padStart(2)}/${String(c.jsKB).padStart(4)}KB 传输=${String(c.transferKB).padStart(5)}KB api=${c.apiCalls.length}` +
      ` | 热 ready=${String(w.ready).padStart(5)}ms req=${String(w.requests).padStart(3)} 传输=${String(w.transferKB).padStart(5)}KB api=${w.apiCalls.length}` +
      (c.dupApi.length ? `  重复:${c.dupApi.join(',')}` : ''),
  );
}
await browser.close();
if (OUT) fs.writeFileSync(OUT, JSON.stringify({ profile: PROFILE, base, results }, null, 2));
