// 路由冒烟：逐个整页打开新版所有静态路由（含登录后的壳层），记录 pageerror / console error / 失败请求 / 白屏。
// 用于改分包、预取、缓存这类「不改功能但可能弄坏加载」的提速改动，改前改后各跑一遍对比。
// 用法：node scripts/smoke-routes.mjs <站点根，如 http://127.0.0.1:8790/web>   [--token t] [--user 陈犇]
//   环境变量：CHROME_PATH（默认 macOS Chrome）  ONLY=子串（只跑路径含该子串的路由）
// 只读：只做 GET 页面加载；账号用一次性库的空密码，或 --token。退出码 = 有问题的路由数（>0 即非 0）。
import { chromium } from 'playwright-core';

const base = (process.argv[2] || 'http://127.0.0.1:8790/web').replace(/\/$/, '');
const origin = new URL(base).origin;
if (/^https:\/\/(127\.0\.0\.1|localhost)/.test(base)) process.env.NODE_TLS_REJECT_UNAUTHORIZED = '0';
const arg = (k, d) => {
  const i = process.argv.indexOf('--' + k);
  return i > 0 ? process.argv[i + 1] : d;
};
let token = arg('token', '');
let user = arg('user', '陈犇');
if (!token) {
  const j = await (await fetch(origin + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: '' }) })).json();
  if (!j.token) throw new Error('登录失败：请用 --token');
  token = j.token;
  user = j.user;
}
const exe = process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browser = await chromium.launch({ executablePath: exe, headless: true, args: ['--no-sandbox', '--ignore-certificate-errors'] });
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
await ctx.addInitScript(([t, u]) => {
  localStorage.setItem('zezong_token', t);
  localStorage.setItem('zezong_user', u);
  localStorage.setItem('zz:a2hs-dismissed', '1');
}, [token, user]);

const probe = await ctx.newPage();
await probe.goto(base + '/', { waitUntil: 'networkidle' });
await probe.waitForSelector('.zz-layout', { timeout: 20000 });
const paths = await probe.evaluate(() => {
  const app = document.querySelector('#app').__vue_app__;
  return app.config.globalProperties.$router
    .getRoutes()
    .map((r) => r.path)
    .filter((p) => p && !p.includes(':') && !p.includes('*') && p !== '/login' && p !== '/');
});
await probe.close();
const list = ['/', ...[...new Set(paths)].sort()].filter((p) => !process.env.ONLY || p.includes(process.env.ONLY));

let bad = 0;
for (const p of list) {
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push('pageerror: ' + String(e).slice(0, 160)));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errs.push('console: ' + m.text().slice(0, 160));
  });
  page.on('response', (r) => {
    if (r.status() >= 400 && r.url().startsWith(origin) && !r.url().includes('favicon')) errs.push(`HTTP ${r.status()} ${r.url().replace(origin, '').slice(0, 100)}`);
  });
  await page.goto(base + (p === '/' ? '/' : p), { waitUntil: 'load' }).catch((e) => errs.push('goto: ' + e.message.slice(0, 100)));
  await page.waitForSelector('.zz-layout .zz-content', { timeout: 15000 }).catch(() => errs.push('壳层没出来'));
  await page.waitForLoadState('networkidle', { timeout: 8000 }).catch(() => {});
  const text = await page.evaluate(() => (document.querySelector('.zz-content') || {}).innerText || '').catch(() => '');
  if (!text.trim()) errs.push('内容区为空');
  if (errs.length) {
    bad++;
    console.log('✗', p, '\n    ' + [...new Set(errs)].join('\n    '));
  } else console.log('✓', p);
  await page.close();
}
console.log(`\n${list.length} 个路由，问题 ${bad} 个`);
await browser.close();
process.exit(bad ? 1 : 0);
