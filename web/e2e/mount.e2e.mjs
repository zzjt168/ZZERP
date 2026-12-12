// 挂载验证：后端 :8765 直接托管 web/dist 于 /web/（先 bash scripts/build_web.sh）。
// 登录 → 切菜单 → 刷新子路由不 404 → 深链 → 「返回旧版」→ 旧路由 / /static /api 不受影响。
// 用法：BASE=http://127.0.0.1:8765/web node e2e/mount.e2e.mjs
import { BASE, ORIGIN, API, setup } from './lib.mjs';

const t = await setup({ auth: false });
const { page, sleep, shot, check, click } = t;
const get = async (path, h = {}) => { const r = await fetch(ORIGIN + path, { headers: h }); return { status: r.status, type: r.headers.get('content-type') || '', cache: r.headers.get('cache-control') || '', text: await r.text() }; };

// 1. 未登录进 /web/ → 登录页（含「返回旧版」入口）
await page.goto(BASE + '/');
await page.waitForSelector('.zz-login-card');
check('访问 /web/ 未登录 → 登录页', /\/web\/login/.test(page.url()), page.url());
check('登录页有「返回旧版」入口，指向 /', (await page.locator('.zz-login-legacy a').getAttribute('href')) === '/');
await shot('mount-01-login');

// 2. 登录
await click(page.locator('.zz-login-card .el-select')); await sleep(300);
await page.locator('.el-select-dropdown__item:visible', { hasText: t.login.user }).first().click();
await click(page.getByRole('button', { name: '登录' }));
await page.waitForSelector('.zz-layout', { timeout: 8000 });
check('登录成功进入壳层，路径在 /web/ 下', new URL(page.url()).pathname === '/web/', page.url());
check('顶栏有「返回旧版」按钮', (await page.getByRole('link', { name: '返回旧版' }).getAttribute('href')) === '/');
await shot('mount-02-home');

// 3. 切菜单
await page.locator('.zz-side .el-sub-menu__title', { hasText: '销售' }).click();
await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*销售订单\s*$/ }).click();
await page.waitForURL(/\/web\/sales\/orders$/);
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
check('菜单切到销售订单，列表有数据', true);
await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*商品\s*$/ }).click();
await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*商品信息\s*$/ }).click();
await page.waitForURL(/\/web\/goods$/);
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row');
check('菜单切到商品，列表有数据', true);

// 4. 刷新子路由不 404
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
await page.reload();
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
check('刷新 /web/sales/orders 不 404', /\/web\/sales\/orders$/.test(page.url()));
await page.goto(BASE + '/sales/orders/new');
await page.waitForSelector('.soe-table .el-table__row');
check('深链 /web/sales/orders/new 直接打开', true);
await page.keyboard.press('F5'); await sleep(500);
check('F5 仍不整页刷新（仍在新单页）', /orders\/new$/.test(page.url()));
await page.goto(BASE + '/sales/orders/1');
await page.waitForSelector('.soe-table .el-table__row');
check('深链 /web/sales/orders/1 直接打开单据', (await page.locator('.docno').innerText()).startsWith('XSDD'));
await shot('mount-03-deeplink');

// 5. 返回旧版：登录态通用，进旧壳
await click(page.getByRole('link', { name: '返回旧版' }));
await page.waitForURL((u) => u.pathname === '/');
await page.waitForSelector('#app', { timeout: 8000 });
await sleep(1500);
check('「返回旧版」→ 站点根的旧壳（gjp_web）', (await page.content()).includes('gjp_web'));
await shot('mount-04-legacy');

// 6. 旧路由/静态/API 不受影响（HTTP 层）
const root = await get('/');
check('GET / 仍是旧壳', root.status === 200 && root.text.includes('gjp_web') && !root.text.includes('/web/assets/'));
const slash = await get('/web');
check('GET /web（无斜杠）仍是旧壳别名', slash.status === 200 && slash.text.includes('gjp_web'));
const css = await get('/static/tokens.css');
check('GET /static/tokens.css 正常', css.status === 200 && css.type.startsWith('text/css') && css.text.includes('--zz-primary'));
const health = await get('/api/health');
check('GET /api/health 正常', health.status === 200 && health.text.includes('"ok": true'));
const users = await get('/api/users');
check('GET /api/users 正常', users.status === 200 && users.text.includes('choices'));
const idx = await get('/web/');
check('/web/ index.html 不缓存', idx.cache === 'no-cache' && idx.text.includes('/web/assets/'));
const asset = idx.text.match(/\/web\/assets\/[^"']+\.js/)[0];
const a = await get(asset);
check('/web/assets/*.js 长缓存 immutable', a.cache.includes('immutable') && a.type.startsWith('application/javascript'), a.cache);
check('缺失资源 404（不回退 HTML）', (await get('/web/assets/none-123.js')).status === 404);
check('路径穿越不泄露', !(await get('/web/%2e%2e/%2e%2e/zezong/seal_mobile_server.py')).text.includes('class SealMobileHandler'));

await t.finish();
