// 合同盖章 new「最近盖章 → 下载」e2e：iOS Safari / 微信两种 UA，点开后链接真能拿到文件（attachment / inline）。
// 前置：web/scripts/e2e-seal-server.py 在跑（临时目录 + 测试 token，不碰真实库）。
// 用法：node scripts/e2e-seal-download.mjs [站点根，默认 http://127.0.0.1:8799]    CHROME_PATH 指向 Chrome；E2E_OUT 截图目录。
import { chromium } from 'playwright-core';
import { existsSync, mkdirSync } from 'node:fs';

const origin = process.argv[2] || 'http://127.0.0.1:8799';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });
const TOKEN = 'e2e-seal-token';
const NAME = 'tmppfr59lxk_已盖章_20261213_164630.png';
const UA_SAFARI = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1';
const UA_WECHAT = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.47(0x18002f2f) NetType/WIFI Language/zh_CN';

const exe = process.env.CHROME_PATH || ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/local/bin/google-chrome'].find(existsSync);
const browser = await chromium.launch({ ...(exe ? { executablePath: exe } : {}), headless: true, args: ['--no-sandbox'] });
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

async function run(label, ua, { inline }) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, userAgent: ua, isMobile: true, hasTouch: true });
  await ctx.addInitScript(([t, u]) => {
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
  }, [TOKEN, '陈犇']);
  const page = await ctx.newPage();
  await page.goto(`${origin}/web/sales/seal`);
  const row = page.locator('[data-seal-recent] .ss-file-row').first();
  await row.waitFor({ timeout: 15000 });
  await page.screenshot({ path: `${out}/seal-download-${label}.png`, fullPage: true });
  check((await row.innerText()).includes(NAME), `${label}: 最近盖章列出 ${NAME}`);

  const dl = row.locator('[data-seal-recent-download]');
  const view = row.locator('[data-seal-recent-view]');
  const href = await dl.getAttribute('href');
  const vhref = await view.getAttribute('href');
  check(/^\/api\/download\/tmppfr59lxk_%E5%B7%B2/.test(href), `${label}: 下载链接已百分号编码 ${href.slice(0, 48)}…`);
  check(href.includes(`token=${TOKEN}`), `${label}: 下载链接带 token`);
  check(inline ? href.includes('inline=1') : !href.includes('inline=1'), `${label}: ${inline ? '微信内下载改页内打开 inline=1' : 'Safari 走 attachment（无 inline）'}`);
  check(vhref.includes('inline=1'), `${label}: 「查看」链接 inline=1`);
  check((await dl.getAttribute('download')) === (inline ? null : NAME), `${label}: download 属性 ${inline ? '微信里不加' : '带文件名'}`);
  check((await page.locator('[data-seal-hint]').count()) === (inline ? 1 : 0), `${label}: 微信提示 ${inline ? '出现' : '不出现'}`);

  const r = await page.request.get(origin + href);
  const cd = r.headers()['content-disposition'] || '';
  check(r.status() === 200, `${label}: GET 下载链接 200（实际 ${r.status()}）`);
  check(r.headers()['content-type'] === 'image/png', `${label}: Content-Type image/png`);
  check(cd.startsWith(inline ? 'inline;' : 'attachment;') && cd.includes("filename*=UTF-8''"), `${label}: Content-Disposition ${cd.slice(0, 40)}…`);
  check((await r.body()).length > 8, `${label}: 响应体非空`);
  const rv = await page.request.get(origin + vhref);
  check(rv.status() === 200 && (rv.headers()['content-disposition'] || '').startsWith('inline;'), `${label}: 查看链接 200 + inline`);
  await ctx.close();
}

await run('ios-safari', UA_SAFARI, { inline: false });
await run('wechat', UA_WECHAT, { inline: true });
await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
