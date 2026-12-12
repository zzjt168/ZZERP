// 全局交互：loading(延迟150ms)/骨架屏、统一错误提示、确认框、快捷键 F1/F2/F5/Esc、BaseTable（排序/拖拽列宽/列配置持久化/固定表头）。
// 前置：后端 :8765（一次性数据目录，已 seed-demo + seed-edge）+ 前端 dev :5173。
import { BASE, setup } from './lib.mjs';

const t = await setup();
const { page, sleep, shot, check, click } = t;
const SO = BASE + '/sales/orders';
const bodyRows = () => page.locator('.so-table .el-table__body-wrapper .el-table__row');
const waitList = async () => { await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row'); await sleep(200); };
const toasts = () => page.locator('.el-message').allInnerTexts();

// ── 1. loading：快请求不闪、慢请求 150ms 后出现 + 骨架屏
await page.goto(BASE + '/');
await page.evaluate(() => {
  window.__gl = { shown: 0, firstAt: 0, t0: 0 };
  new MutationObserver(() => {
    if (document.querySelector('.zz-gl') && !window.__gl.firstAt) { window.__gl.firstAt = performance.now(); window.__gl.shown += 1; }
  }).observe(document.body, { childList: true, subtree: true });
});
await page.route('**/api/erp/products?**', async (r) => { await sleep(30); await r.continue(); });
await page.locator('.zz-side .el-sub-menu__title', { hasText: /^\s*商品\s*$/ }).click();
await page.locator('.zz-side .el-menu-item:visible', { hasText: /^\s*商品信息\s*$/ }).click();
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row'); await sleep(500);
check('快请求（<150ms）顶部 loading 不出现', (await page.evaluate(() => window.__gl.shown)) === 0);
await page.unroute('**/api/erp/products?**');

await page.route('**/api/erp/docs?**', async (r) => { await new Promise((res) => setTimeout(res, 900)); await r.continue(); });
await page.goto(BASE + '/sales/orders');
await page.evaluate(() => {
  window.__gl = { shown: 0, firstAt: 0, t0: performance.now() };
  new MutationObserver(() => {
    if (document.querySelector('.zz-gl') && !window.__gl.firstAt) { window.__gl.firstAt = performance.now(); window.__gl.shown += 1; }
  }).observe(document.body, { childList: true, subtree: true });
});
await page.getByRole('button', { name: '查询' }).click();
await sleep(500);
check('慢请求：骨架屏/顶部 loading 已出现', (await page.locator('.zz-gl').count()) === 1);
const gl = await page.evaluate(() => window.__gl);
console.log('  loading 出现延迟(ms)', Math.round(gl.firstAt - gl.t0));
check('loading 出现在 ≥150ms 之后', gl.firstAt - gl.t0 >= 140);
await page.unroute('**/api/erp/docs?**');
await waitList();
await sleep(500);
check('请求结束后 loading 消失', (await page.locator('.zz-gl').count()) === 0);

// 首次加载骨架屏（没有数据时 empty 槽里是骨架）
await page.route('**/api/erp/docs?**', async (r) => { await new Promise((res) => setTimeout(res, 1500)); await r.continue(); });
await page.goto(BASE + '/sales/orders');
await sleep(700);
check('首次加载：表格显示骨架屏', (await page.locator('.bt-skel-row').count()) >= 5);
await shot('ux-01-skeleton');
await page.unroute('**/api/erp/docs?**');
await waitList();

// ── 2. 错误提示
await page.route('**/api/erp/docs?**', (r) => r.abort('failed'));
await page.getByRole('button', { name: '查询' }).click(); await sleep(600);
check('网络异常 → 友好提示', (await toasts()).some((s) => s.includes('网络异常')), (await toasts()).join('|'));
await page.unroute('**/api/erp/docs?**');
await page.route('**/api/erp/docs?**', (r) => r.fulfill({ status: 500, contentType: 'text/html', body: '<html>boom</html>' }));
await page.getByRole('button', { name: '查询' }).click(); await sleep(600);
check('500 → 服务器开小差了', (await toasts()).some((s) => s.includes('服务器开小差了')));
await page.unroute('**/api/erp/docs?**');
await page.route('**/api/erp/docs?**', (r) => r.fulfill({ status: 403, contentType: 'application/json', body: JSON.stringify({ ok: false, error: '无销售查看权限' }) }));
await page.getByRole('button', { name: '查询' }).click(); await sleep(600);
check('403 → 后端原文', (await toasts()).some((s) => s.includes('无销售查看权限')));
await shot('ux-02-error-toast');
await page.unroute('**/api/erp/docs?**');
await page.route('**/api/erp/docs?**', (r) => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ ok: false, error: '库被锁了（业务错误原文）' }) }));
await page.getByRole('button', { name: '查询' }).click(); await sleep(600);
check('200 + ok:false → 页面错误条显示后端 error 原文', (await page.locator('.so-table .el-alert', { hasText: '库被锁了' }).count()) === 1);
await page.unroute('**/api/erp/docs?**');
await page.route('**/api/erp/docs?**', (r) => r.fulfill({ status: 401, contentType: 'application/json', body: JSON.stringify({ ok: false, error: 'token 无效' }) }));
await page.getByRole('button', { name: '查询' }).click(); await sleep(900);
check('401 → 回登录页', /\/login/.test(page.url()), page.url());
check('401 → 提示登录已过期', (await toasts()).some((s) => s.includes('登录已过期')));
await page.unroute('**/api/erp/docs?**');
// 恢复登录态
await page.evaluate(([tk, u]) => { localStorage.setItem('zezong_token', tk); localStorage.setItem('zezong_user', u); }, [t.login.token, t.login.user]);

// ── 3/4. 快捷键（销售订单列表）
await page.goto(SO); await waitList();
await page.evaluate(() => { window.__marker = 'alive'; });
let docsReqs = 0;
page.on('request', (r) => { if (/\/api\/erp\/docs\?/.test(r.url())) docsReqs += 1; });
await page.keyboard.press('F5'); await sleep(900);
check('F5 不整页刷新（页面标记还在）', (await page.evaluate(() => window.__marker)) === 'alive');
check('F5 只重取当前列表数据', docsReqs >= 1, String(docsReqs));
await page.keyboard.press('F1'); await sleep(700);
check('F1 → 打开新增销售订单标签', /\/sales\/orders\/new$/.test(page.url()));
await page.keyboard.press('F2'); await sleep(500);
check('新增页 F2 保存 → 校验提示（客户必选）', (await page.locator('.soe-form .el-form-item__error', { hasText: '请选择客户' }).count()) === 1);
await page.keyboard.press('F5'); await sleep(300);
check('新增页 F5 不整页刷新', (await page.evaluate(() => window.__marker)) === 'alive');
await page.keyboard.press('Escape'); await sleep(600);
check('新增页 Esc 关闭标签回列表', /\/sales\/orders$/.test(page.url()));

// ── 3/4. 商品页：确认框、F1/F2/F5/Esc
await page.goto(BASE + '/goods');
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row'); await sleep(300);
await page.evaluate(() => { window.__marker = 'alive'; });
await page.keyboard.press('F1'); await sleep(600);
check('商品页 F1 → 新增商品弹窗', (await page.locator('.el-dialog', { hasText: '新增商品' }).count()) === 1);
await page.keyboard.press('F1'); await sleep(300);
check('弹窗打开时 F1 不再叠开', (await page.locator('.el-dialog', { hasText: '新增商品' }).count()) === 1);
await page.keyboard.press('F2'); await sleep(500);
check('弹窗内 F2 = 保存（触发必填校验）', (await page.locator('.el-form-item__error').count()) >= 1);
await shot('ux-03-product-dialog-f2');
await page.keyboard.press('Escape'); await sleep(600);
check('Esc 关闭弹窗', (await page.locator('.el-dialog:visible', { hasText: '新增商品' }).count()) === 0);
// 删除确认框
let delReq = 0;
page.on('request', (r) => { if (r.url().includes('/api/erp/products/delete')) delReq += 1; });
const ownRow = page.locator('.pl-table .el-table__body-wrapper .el-table__row', { hasText: 'BULK-00001' }).first();
await page.getByPlaceholder('搜索商品名称 / 编号').fill('BULK-00001');
await page.keyboard.press('Enter'); await sleep(700);
await click(page.locator('.pl-table .el-table__body-wrapper .el-table__row').first().getByRole('button', { name: '删除' }));
await sleep(400);
check('删除商品 → 统一确认框（红色危险钮）', (await page.locator('.el-message-box .el-button--danger').count()) === 1);
await shot('ux-04-confirm-danger');
await page.keyboard.press('Escape'); await sleep(500);
check('Esc 取消确认框 → 不发删除请求', delReq === 0 && (await page.locator('.el-message-box').count()) === 0);
await page.keyboard.press('F5'); await sleep(500);
check('商品页 F5 不整页刷新', (await page.evaluate(() => window.__marker)) === 'alive');

// ── 5. BaseTable（销售订单列表）
await page.goto(SO); await waitList();
await page.evaluate(() => localStorage.removeItem('zz:table:sale-orders'));
await page.reload(); await waitList();
// 固定表头：滚动表体，表头位置不变
const headTop = async () => (await page.locator('.so-table .el-table__header-wrapper').boundingBox()).y;
const h0 = await headTop();
await page.locator('.so-table .el-table__body-wrapper .el-scrollbar__wrap').evaluate((el) => { el.scrollTop = 400; });
await sleep(200);
check('固定表头：表体滚动后表头不动', Math.abs((await headTop()) - h0) < 1);
await page.locator('.so-table .el-table__body-wrapper .el-scrollbar__wrap').evaluate((el) => { el.scrollTop = 0; });

// 排序
const amt = async () => (await page.locator('.so-table .el-table__body-wrapper .el-table__row td:nth-child(8) .cell').allInnerTexts()).slice(0, 8).map((s) => Number(s.replace(/,/g, '')));
const th = (name) => page.locator('.so-table .el-table__header th', { hasText: name }).first();
await click(th('订货金额')); await sleep(400);
const asc = await amt();
check('点表头：金额升序', asc.every((v, i) => i === 0 || asc[i - 1] <= v), asc.join(','));
await click(th('订货金额')); await sleep(400);
const desc = await amt();
check('再点：金额降序', desc.every((v, i) => i === 0 || desc[i - 1] >= v) && desc[0] > 1e8 - 1 === (desc[0] > 99999999), desc.join(','));
await click(th('订货金额')); await sleep(300);

// 拖拽列宽
const remarkTh = th('单据备注');
const w0 = (await remarkTh.boundingBox()).width;
const rb = await remarkTh.boundingBox();
await page.mouse.move(rb.x + rb.width - 2, rb.y + rb.height / 2);
await page.mouse.down();
await page.mouse.move(rb.x + rb.width + 118, rb.y + rb.height / 2, { steps: 8 });
await page.mouse.up();
await sleep(300);
const w1 = (await th('单据备注').boundingBox()).width;
check('拖拽表头边缘：列宽变宽', w1 > w0 + 60, `${Math.round(w0)} → ${Math.round(w1)}`);
const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('zz:table:sale-orders') || '{}'));
check('列宽写入 localStorage', saved.widths && saved.widths.remark > 200, JSON.stringify(saved.widths));
await page.reload(); await waitList();
const w2 = (await th('单据备注').boundingBox()).width;
check('刷新后列宽保持', Math.abs(w2 - w1) < 3, `${Math.round(w2)}`);

// 列配置：隐藏业务员、把「收款金额」上移
await click(page.locator('.so-table .bt-gear'));
await sleep(400);
await shot('ux-05-column-config');
await click(page.locator('.el-popover .bt-cfg-row', { hasText: '业务员' }).locator('.el-checkbox'));
await sleep(300);
const rowPay = page.locator('.el-popover .bt-cfg-row', { hasText: '收款金额' });
await click(rowPay.locator('button').first()); await sleep(200);
await click(rowPay.locator('button').first()); await sleep(300);
await page.keyboard.press('Escape');
await page.mouse.click(5, 5);
await sleep(400);
const heads = await page.locator('.so-table .el-table__header th .cell').allInnerTexts();
console.log('  表头', heads.map((s) => s.trim()).join('|'));
check('列配置：业务员已隐藏', !heads.some((h) => h.includes('业务员')));
const iPay = heads.findIndex((h) => h.includes('收款金额'));
const iQty = heads.findIndex((h) => h.includes('订货数量'));
check('列配置：收款金额上移到订货数量之前', iPay > 0 && iPay < iQty);
await page.reload(); await waitList();
const heads2 = (await page.locator('.so-table .el-table__header th .cell').allInnerTexts()).map((s) => s.trim());
check('刷新后列配置（显隐+顺序）保持', !heads2.some((h) => h.includes('业务员')) && heads2.findIndex((h) => h.includes('收款金额')) < heads2.findIndex((h) => h.includes('订货数量')));
check('选择/单号/操作列固定在两端', heads2[heads2.length - 1].includes('操作') && heads2[1].includes('单据编号'), heads2.join('|'));
await shot('ux-06-table-configured');
// 恢复默认
await click(page.locator('.so-table .bt-gear')); await sleep(300);
await click(page.locator('.el-popover').getByRole('button', { name: '恢复默认' })); await sleep(400);
await page.mouse.click(5, 5);
const heads3 = (await page.locator('.so-table .el-table__header th .cell').allInnerTexts()).map((s) => s.trim());
check('恢复默认后业务员回来', heads3.some((h) => h.includes('业务员')));

// 商品表同样可配置/排序（本页内）
await page.goto(BASE + '/goods');
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row'); await sleep(300);
await click(page.locator('.pl-table .el-table__header th', { hasText: '销售价' }).first()); await sleep(400);
const prices = (await page.locator('.pl-table .el-table__body-wrapper .el-table__row td:nth-child(6) .cell').allInnerTexts()).map((s) => Number(s.replace(/,/g, '')));
check('商品表：销售价本页升序', prices.every((v, i) => i === 0 || prices[i - 1] <= v), prices.slice(0, 8).join(','));
await click(page.locator('.pl-table .bt-gear')); await sleep(300);
check('商品表有列配置面板', (await page.locator('.el-popover .bt-cfg-row').count()) >= 5);
await page.mouse.click(5, 5);

await t.finish();
