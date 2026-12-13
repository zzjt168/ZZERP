// 设置页：快捷入口（权限 / 打印）+ 自助改密。需要「开了登录密码」的一次性服务：
//   python scripts/e2e_tmp_server.py --port 18791   （临时资料库 + 临时密码库，旧密码 e2e-old-pass）
//   cd web && VITE_BASE=/web/ npx vite build  （或 bash scripts/build_web.sh）
//   E2E_PASSWORD=e2e-old-pass BASE=http://127.0.0.1:18791/web API=http://127.0.0.1:18791 node e2e/settings.e2e.mjs
import { API, BASE, setup } from './lib.mjs';

const OLD = process.env.E2E_PASSWORD || 'e2e-old-pass';
const NEW = 'e2e-new-pass-9';
const t = await setup();
const { page, sleep, shot, check } = t;
const post = async (path, body, token = t.token) => {
  const r = await fetch(API + path, { method: 'POST', headers: { 'content-type': 'application/json', 'X-Zezong-Token': token }, body: JSON.stringify(body) });
  return { status: r.status, json: await r.json() };
};
const loginStatus = async (password) => (await fetch(API + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ user: t.login.user, password }) })).status;
const fill = async (name, v) => page.locator(`input[data-st-pwd="${name}"]`).fill(v);
const msg = async () => ((await page.locator('[data-st-pwd-err]').count()) ? page.locator('[data-st-pwd-err]').innerText() : '');

await page.goto(BASE + '/settings');
await page.waitForSelector('[data-st-password]');
await shot('settings-01');
check('「即将上线」占位已清掉', (await page.getByText('即将上线').count()) === 0);
check('有「修改我的密码」表单', (await page.locator('[data-st-pwd="old"]').count()) === 1);

// 快捷入口
check('有「单据设置」入口 → /settings/doc', (await page.locator('[data-st-link="doc"]').getAttribute('href')).endsWith('/settings/doc'));
check('有「基础设置」入口 → /settings/basic', (await page.locator('[data-st-link="basic"]').getAttribute('href')).endsWith('/settings/basic'));
check('有「跨账套迁移及打印模板」入口', (await page.locator('[data-st-link="migrate"]').getAttribute('href')).endsWith('/settings/migrate'));
const hasOp = (await page.locator('[data-st-link="operators"]').count()) === 1;
const me = await (await fetch(API + '/api/me', { headers: { 'X-Zezong-Token': t.token } })).json();
check('权限入口只对 erp.operators 显示', hasOp === (me.erp_permissions || []).includes('erp.operators'), `hasOp=${hasOp}`);
await page.locator('[data-st-link="migrate"]').click();
await page.waitForURL(/\/web\/settings\/migrate$/);
check('点「跨账套迁移及打印模板」进入 /settings/migrate', true);
await page.goto(BASE + '/settings');
await page.waitForSelector('[data-st-password]');

// 前端校验
await page.locator('[data-st-pwd-submit]').click();
check('旧密码为空 → 提示', (await msg()).includes('旧密码'), await msg());
await fill('old', OLD); await fill('next', 'abc'); await fill('confirm', 'abc');
await page.locator('[data-st-pwd-submit]').click();
check('新密码太短 → 提示至少 6 位', (await msg()).includes('至少 6 位'), await msg());
await fill('next', NEW); await fill('confirm', NEW + 'x');
await page.locator('[data-st-pwd-submit]').click();
check('两次不一致 → 提示', (await msg()).includes('不一致'), await msg());

// 旧密码错（后端 403）
await fill('old', 'definitely-wrong'); await fill('confirm', NEW);
await page.locator('[data-st-pwd-submit]').click();
await page.waitForSelector('[data-st-pwd-err]:has-text("旧密码不对")');
check('旧密码错 → 后端提示「旧密码不对」', true);
check('旧密码错后原密码仍可登录', (await loginStatus(OLD)) === 200);

// 成功
await fill('old', OLD); await fill('next', NEW); await fill('confirm', NEW);
await page.locator('[data-st-pwd-submit]').click();
await page.waitForSelector('[data-st-pwd-ok]');
await shot('settings-02-ok');
check('改密成功提示', true);
check('旧密码不能再登录（403）', (await loginStatus(OLD)) === 403);
check('新密码可以登录（200）', (await loginStatus(NEW)) === 200);
const stillIn = await (await fetch(API + '/api/me', { headers: { 'X-Zezong-Token': t.token } })).status;
check('改密后当前会话不掉线', stillIn === 200, String(stillIn));
check('表单已清空', (await page.locator('input[data-st-pwd="old"]').inputValue()) === '');

// 限速：连错到上限后，即使旧密码正确也 429；界面提示稍后再试
let last = 0;
for (let i = 0; i < 6; i += 1) last = (await post('/api/auth/change-password', { old_password: 'bad-' + i, new_password: 'whatever-1' })).status;
check('连错多次 → 429', last === 429, String(last));
await fill('old', NEW); await fill('next', 'another-new-1'); await fill('confirm', 'another-new-1');
await page.locator('[data-st-pwd-submit]').click();
await page.waitForSelector('[data-st-pwd-err]:has-text("尝试次数过多")');
check('界面显示限速提示', true);
check('限速期间密码未被改动', (await loginStatus(NEW)) === 200);
await shot('settings-03-limit');

await t.finish();
