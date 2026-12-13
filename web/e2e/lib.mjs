// e2e 公共：登录（走后端 API 拿 token 注入 localStorage）、起浏览器、断言/截图/录屏小工具。
// 依赖：另装 playwright（不进 package.json）：cd web && npm i --no-save playwright
// 环境变量：BASE(默认 http://127.0.0.1:5173)  API(默认 http://127.0.0.1:8765)  USER_NAME(默认 陈犇)
//          BASE 可带路径：挂载后的新版 BASE=http://127.0.0.1:8765/web ；ORIGIN 自动取 BASE 的 origin
//          E2E_PASSWORD(开了登录密码时用)  CHROME_PATH(默认 /usr/local/bin/google-chrome，不存在则用 playwright 自带)  OUT(截图/录屏目录)  RECORD=1(录屏)
import fs from 'node:fs';

export const BASE = process.env.BASE || 'http://127.0.0.1:5173';
export const API = process.env.API || 'http://127.0.0.1:8765';
export const ORIGIN = new URL(BASE).origin;
export const OUT = process.env.OUT || '/tmp/zz-e2e-out';
const USER = process.env.USER_NAME || '陈犇';

export async function apiLogin(user = USER) {
  const r = await fetch(API + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: process.env.E2E_PASSWORD || '' }) });
  const j = await r.json();
  if (!j.token) throw new Error('登录失败：' + JSON.stringify(j));
  return j;
}

export const apiGet = async (token, path) => (await fetch(API + path, { headers: { 'X-Zezong-Token': token } })).json();

export async function setup({ user = USER, record = !!process.env.RECORD, auth = true } = {}) {
  let chromium;
  try {
    ({ chromium } = await import('playwright'));
  } catch (_) {
    try {
      ({ chromium } = await import('playwright-core'));
    } catch (__) {
      console.error('缺少 playwright：cd web && npm i --no-save playwright');
      process.exit(2);
    }
  }
  fs.mkdirSync(OUT, { recursive: true });
  const login = await apiLogin(user);
  const exe = process.env.CHROME_PATH || '/usr/local/bin/google-chrome';
  const browser = await chromium.launch({ ...(fs.existsSync(exe) ? { executablePath: exe } : {}), args: ['--no-sandbox'] });
  const ctx = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    ...(record ? { recordVideo: { dir: OUT + '/video', size: { width: 1920, height: 1080 } } } : {}),
  });
  if (auth) await ctx.addInitScript(([t, u]) => { localStorage.setItem('zezong_token', t); localStorage.setItem('zezong_user', u); }, [login.token, login.user]);
  const page = await ctx.newPage();
  if (record) {
    await page.addInitScript(() => {
      const c = document.createElement('div');
      c.style.cssText = 'position:fixed;z-index:2147483647;width:18px;height:18px;border-radius:50%;background:rgba(255,77,79,.55);border:2px solid #fff;pointer-events:none;left:-50px;top:-50px;transform:translate(-50%,-50%)';
      window.addEventListener('DOMContentLoaded', () => document.body.appendChild(c));
      window.addEventListener('mousemove', (e) => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
    });
  }
  const logs = [];
  page.on('console', (m) => { if (['error', 'warning'].includes(m.type())) logs.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', (e) => logs.push('pageerror: ' + e.message));
  const results = [];
  const t = {
    page, ctx, browser, login, logs, token: login.token,
    sleep: (ms) => page.waitForTimeout(ms),
    shot: (n) => page.screenshot({ path: `${OUT}/${n}.png` }),
    check(name, ok, extra = '') {
      results.push(!!ok);
      console.log(ok ? 'PASS' : 'FAIL', name, extra);
    },
    async click(loc) {
      const b = await loc.boundingBox();
      if (b) await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 6 });
      await loc.click();
    },
    rows: (sel = '.el-table__body-wrapper .el-table__row') => page.locator(sel),
    async finish() {
      console.log('console 日志：', logs.length ? '\n' + logs.join('\n') : '无');
      const ok = results.every(Boolean);
      console.log(ok ? 'ALL PASS' : 'FAILED');
      await ctx.close();
      await browser.close();
      process.exit(ok ? 0 : 1);
    },
  };
  return t;
}
