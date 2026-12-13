// 沟通 e2e：窄屏底栏六 Tab「沟通」/ 今日汇报（文字+图、可见范围）/ 同事私信（文字+图、未读、短轮询、刷新仍在）/ 鉴权与隐私。
// 前置：一次性后端（scripts/e2e_tmp_server.py --password ''）+ 前端（vite dev 或后端 /web/ 托管的构建）。只写一次性库。
// 用法：node scripts/e2e-chat.mjs [前端地址，含 /web 前缀若走后端托管] [后端地址]
//   CHROME_PATH 指向 Chrome；E2E_OUT 截图目录（默认 e2e/out）。
import { chromium } from 'playwright-core';
import { mkdirSync, writeFileSync } from 'node:fs';
import { deflateSync, crc32 } from 'node:zlib';

const web = process.argv[2] || 'http://127.0.0.1:5173';
const api = process.argv[3] || 'http://127.0.0.1:8765';
const out = process.env.E2E_OUT || 'e2e/out';
mkdirSync(out, { recursive: true });

const SALES = '刘毅'; // 销售部
const FIN = '裴甜甜'; // 财务部
const BOSS = '陈犇'; // 总经理（高管，汇报全可见）

function png(w, h) {
  const rows = [];
  for (let y = 0; y < h; y++) {
    const row = Buffer.alloc(1 + w * 3);
    for (let x = 0; x < w; x++) {
      row[1 + x * 3] = (x * 255) / w;
      row[2 + x * 3] = (y * 255) / h;
      row[3 + x * 3] = 160;
    }
    rows.push(row);
  }
  const chunk = (type, data) => {
    const len = Buffer.alloc(4);
    len.writeUInt32BE(data.length);
    const td = Buffer.concat([Buffer.from(type), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(td) >>> 0);
    return Buffer.concat([len, td, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = 2;
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr), chunk('IDAT', deflateSync(Buffer.concat(rows))), chunk('IEND', Buffer.alloc(0))]);
}
const IMG = `${out}/chat-test.png`;
writeFileSync(IMG, png(2400, 1500));

async function login(user) {
  const j = await (await fetch(`${api}/api/login`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user, password: '' }) })).json();
  if (!j.token) throw new Error(`登录失败 ${user}: ${JSON.stringify(j)}`);
  return j;
}
const tokens = {};
for (const u of [SALES, FIN, BOSS]) tokens[u] = await login(u);
const apiGet = async (u, path) => (await fetch(`${api}${path}`, { headers: { 'X-Zezong-Token': tokens[u].token } })).json();

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, args: ['--no-sandbox'] });
let failed = 0;
const check = (ok, msg) => {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${msg}`);
  if (!ok) failed++;
};

async function open(user, path, viewport = { width: 390, height: 844 }) {
  const touch = viewport.width < 1024;
  const ctx = await browser.newContext({ viewport, hasTouch: touch, isMobile: touch });
  await ctx.addInitScript(([t, u]) => {
    if (sessionStorage.getItem('__seeded')) return;
    sessionStorage.setItem('__seeded', '1');
    localStorage.setItem('zezong_token', t);
    localStorage.setItem('zezong_user', u);
    localStorage.setItem('zz:a2hs-dismissed', String(Date.now()));
  }, [tokens[user].token, user]);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(web + path);
  return { ctx, page, errors };
}
const shot = (page, name) => page.screenshot({ path: `${out}/chat-${name}.png` });
const bubbles = (page) => page.locator('[data-chat-bubble]');

/* ───────── 1 刘毅：底栏六 Tab → 沟通 ───────── */
const a = await open(SALES, '/');
await a.page.waitForSelector('.zz-bottomtabs');
const labels = await a.page.locator('.zz-bottomtabs .zz-bt').allInnerTexts();
check(labels.join('|') === '首页|客户|商品|报表|沟通|我的', `390 底栏：${labels.join('/')}`);
await a.page.locator('.zz-bt', { hasText: '沟通' }).click();
await a.page.waitForSelector('[data-chat-home]');
check((await a.page.locator('.zz-bt.is-active').innerText()).startsWith('沟通'), '进入沟通：底栏高亮「沟通」');
check((await a.page.locator('[data-chat-report-entry]').count()) === 1, '沟通首页：置顶「今日汇报」');
await a.page.waitForSelector(`[data-chat-contact="${FIN}"]`);
const names = await a.page.locator('[data-chat-contact]').evaluateAll((els) => els.map((e) => e.getAttribute('data-chat-contact')));
check(!names.includes(SALES) && !names.some((n) => n.startsWith('AI·')), `同事列表不含自己 / AI 账号（${names.length} 人）`);
await shot(a.page, '1-home');

/* ───────── 2 今日汇报：发全员 + 仅本部门，各带图 ───────── */
await a.page.locator('[data-chat-report-entry]').click();
await a.page.waitForSelector('[data-chat-report]');
check((await a.page.locator('.zz-bottomtabs').count()) === 0, '汇报频道：隐藏底栏（输入条优先）');
await a.page.locator('[data-chat-input]').fill('今天跑了 3 个客户，下午整理报价单');
await a.page.locator('[data-chat-file]').setInputFiles(IMG);
await a.page.waitForSelector('.cc-th img');
await a.page.locator('[data-chat-send]').click();
await a.page.waitForFunction(() => document.querySelectorAll('[data-chat-bubble]').length >= 1);
const mine1 = await bubbles(a.page).first().getAttribute('data-mine');
check(mine1 === '1', '汇报：自己的气泡靠右（data-mine=1）');
await a.page.waitForFunction(() => { const i = document.querySelector('[data-chat-img]'); return i && i.complete && i.naturalWidth > 0; });
const dim = await a.page.locator('[data-chat-img]').first().evaluate((i) => [i.naturalWidth, i.naturalHeight]);
check(Math.max(...dim) <= 1600 && Math.max(...dim) > 800, `汇报图片已压缩到长边 ≤1600（${dim.join('×')}，原图 2400×1500）`);
await a.page.locator('[data-scope="dept"]').click();
await a.page.locator('[data-chat-input]').fill('仅销售部：A 客户有降价诉求');
await a.page.locator('[data-chat-send]').click();
await a.page.waitForFunction(() => document.querySelectorAll('[data-chat-bubble]').length >= 2);
check((await a.page.locator('.ct-name em').count()) >= 1, '汇报：本部门可见的消息带「仅本部门」标记');
await shot(a.page, '2-report-sales');

/* ───────── 3 裴甜甜（财务）：红点 1、只看到全员那条 ───────── */
const b = await open(FIN, '/');
await b.page.waitForSelector('.zz-bottomtabs');
await b.page.waitForSelector('[data-tab-badge]');
check((await b.page.locator('[data-tab-badge]').innerText()) === '1', '财务：底栏「沟通」红点 = 1（本部门可见那条不计）');
await b.page.locator('.zz-bt', { hasText: '沟通' }).click();
await b.page.waitForSelector('[data-chat-report-entry] [data-chat-unread]');
await shot(b.page, '3-home-unread');
await b.page.locator('[data-chat-report-entry]').click();
await b.page.waitForSelector('[data-chat-bubble]');
check((await bubbles(b.page).count()) === 1, '财务：汇报频道只看到 1 条（全员）');
check((await b.page.locator('.ct-name').first().innerText()).includes(SALES), '财务：气泡上方显示发言人姓名');
check((await bubbles(b.page).first().getAttribute('data-mine')) === '0', '财务：别人的气泡靠左');
await b.page.waitForFunction(() => { const i = document.querySelector('[data-chat-img]'); return i && i.complete && i.naturalWidth > 0; });
check(true, '财务：汇报里的图片能加载（带会话鉴权）');
await b.page.locator('[data-chat-img]').first().click();
check((await b.page.locator('[data-chat-preview]').count()) === 1, '点图片出大图');
await b.page.locator('[data-chat-preview]').click();
await shot(b.page, '3-report-fin');
const apiBoss = await apiGet(BOSS, '/api/chat/reports');
check(apiBoss.messages.length === 2, `总经理（高管）看到 2 条（API ${apiBoss.messages.length}）`);
const apiFin = await apiGet(FIN, '/api/chat/reports');
check(apiFin.messages.length === 1, '财务 API 只返回 1 条');

/* ───────── 4 私信：财务 → 刘毅（文字 + 图）；刘毅看到红点、回复；财务 3 秒内收到 ───────── */
await b.page.goBack();
await b.page.waitForSelector('[data-chat-home]');
await b.page.waitForSelector(`[data-chat-contact="${SALES}"]`);
await b.page.locator(`[data-chat-contact="${SALES}"]`).click();
await b.page.waitForSelector(`[data-chat-peer="${SALES}"]`);
check((await b.page.locator('.zz-bottomtabs').count()) === 0, '私信房间：隐藏底栏');
await b.page.locator('[data-chat-input]').fill('报价单发我一份，谢谢');
await b.page.locator('[data-chat-file]').setInputFiles(IMG);
await b.page.waitForSelector('.cc-th img');
await b.page.locator('[data-chat-send]').click();
await b.page.waitForFunction(() => document.querySelectorAll('[data-chat-bubble]').length >= 1);
check((await bubbles(b.page).first().getAttribute('data-mine')) === '1', '私信：发出的气泡靠右');
await shot(b.page, '4-dm-sent');

// 刘毅这边：整页刷新后，首页红点 + 联系人未读
await a.page.goto(web + '/chat');
await a.page.waitForSelector(`[data-chat-contact="${FIN}"] [data-chat-unread]`);
check((await a.page.locator(`[data-chat-contact="${FIN}"] [data-chat-unread]`).innerText()) === '1', '刘毅：联系人「裴甜甜」未读 1（刷新后仍在 = 已落库）');
check((await a.page.locator('.zz-bottomtabs [data-tab-badge]').innerText()) === '1', '刘毅：底栏红点 1');
await shot(a.page, '4-home-dm-unread');
await a.page.locator(`[data-chat-contact="${FIN}"]`).click();
await a.page.waitForSelector(`[data-chat-peer="${FIN}"] [data-chat-bubble]`);
check((await a.page.locator('[data-chat-bubble] .ct-bubble').first().innerText()).includes('报价单'), '刘毅：收到文字消息');
await a.page.waitForFunction(() => { const i = document.querySelector('[data-chat-img]'); return i && i.complete && i.naturalWidth > 0; });
check(true, '刘毅：收到图片');
await a.page.locator('[data-chat-input]').fill('好的，马上发你');
await a.page.locator('[data-chat-send]').click();
// 财务端（停在房间里）短轮询收到
await b.page.waitForFunction(() => document.querySelectorAll('[data-chat-bubble]').length >= 2, null, { timeout: 8000 });
const lastText = await b.page.locator('[data-chat-bubble] .ct-bubble').last().innerText();
check(lastText.includes('马上发你'), '财务：3 秒短轮询收到回复（无需刷新）');
check((await bubbles(b.page).last().getAttribute('data-mine')) === '0', '财务：对方的气泡靠左');
await shot(b.page, '4-dm-reply');

// 刷新仍可见
await b.page.reload();
await b.page.waitForFunction(() => document.querySelectorAll('[data-chat-bubble]').length >= 2);
check(true, '财务：整页刷新后私信记录仍在');
await shot(a.page, '4-dm-a');

/* ───────── 5 隐私：第三人（即使总经理）看不到私信，也取不到私信图片 ───────── */
const priv = await apiGet(BOSS, `/api/chat/dm?peer=${encodeURIComponent(SALES)}`);
check(priv.ok && priv.messages.length === 0, '总经理看不到别人的私信（API 返回 0 条）');
const dmFin = await apiGet(SALES, `/api/chat/dm?peer=${encodeURIComponent(FIN)}`);
const imgUrl = dmFin.messages.find((m) => m.images.length).images[0].url;
const rBoss = await fetch(`${api}${imgUrl}`, { headers: { 'X-Zezong-Token': tokens[BOSS].token } });
check(rBoss.status === 403, `第三人取私信图片 → ${rBoss.status}`);
const rAnon = await fetch(`${api}${imgUrl}`);
check(rAnon.status === 401, `未登录取图片 → ${rAnon.status}`);
const rOk = await fetch(`${api}${imgUrl}?token=${tokens[FIN].token}`);
check(rOk.status === 200 && rOk.headers.get('content-type') === 'image/jpeg', `参与者取图片 → ${rOk.status} ${rOk.headers.get('content-type')}`);

/* ───────── 6 ≥1024 桌面壳：无底栏，页面可打开不报错 ───────── */
const d = await open(SALES, '/chat', { width: 1280, height: 800 });
await d.page.waitForSelector('[data-chat-home]');
check((await d.page.locator('.zz-bottomtabs').count()) === 0, '1280 桌面：无底栏，沟通页可直达');
await shot(d.page, '6-desktop');

const errs = [...a.errors, ...b.errors, ...d.errors];
check(errs.length === 0, `无页面脚本错误${errs.length ? '：' + errs.join(' | ') : ''}`);
await browser.close();
console.log(failed ? `\n${failed} 项失败` : '\n全部通过');
process.exit(failed ? 1 : 0);
