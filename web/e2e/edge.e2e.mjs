// 边界数据：超长名称/备注、空客户、0 价、巨额、HTML 特殊字符、负库存、几千行 —— 页面不崩、不执行脚本、行高不被撑坏。
// 前置：已 `node scripts/seed-edge.mjs`。
import { BASE, setup } from './lib.mjs';

const t = await setup();
const { page, sleep, shot, check, click } = t;
let dialogs = 0;
page.on('dialog', async (d) => { dialogs += 1; await d.dismiss(); });

// 销售订单列表：边界行
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
await sleep(400);
const rowH = await page.locator('.so-table .el-table__body-wrapper .el-table__row').evaluateAll((els) => Math.max(...els.map((e) => e.getBoundingClientRect().height)));
check('超长备注/客户名不撑高行（≤ 49px）', rowH <= 49, String(Math.round(rowH)));
const html = await page.locator('.so-table .el-table__body-wrapper').innerText();
check('特殊字符客户名按文本显示', html.includes('特殊字符<客户>&"co"'));
check('列表无 JS 弹窗', dialogs === 0);
await page.getByPlaceholder('客户').fill('特殊字符'); await page.keyboard.press('Enter'); await sleep(600);
check('按客户名筛选含特殊字符的客户', (await page.locator('.so-table .el-table__body-wrapper .el-table__row').count()) >= 1);
await shot('edge-01-orders-special');
await page.getByPlaceholder('客户').fill(''); await page.keyboard.press('Enter'); await sleep(500);

// 空客户订单：打开详情不崩，保存被「客户必选」拦住
await page.getByPlaceholder('单号 / 备注 / 商品').fill('空客户'); await page.keyboard.press('Enter'); await sleep(600);
await page.locator('.so-table .el-table__body-wrapper .el-table__row').first().locator('td').nth(6).click();
await page.waitForURL(/\/sales\/orders\/\d+$/); await sleep(900);
check('空客户订单：详情能打开', (await page.locator('.soe-table .el-table__row').count()) >= 1);
await page.keyboard.press('F2'); await sleep(500);
check('空客户订单：F2 保存被拦（请选择客户）', (await page.locator('.soe-form .el-form-item__error', { hasText: '请选择客户' }).count()) === 1);
await shot('edge-02-empty-customer');
await page.keyboard.press('Escape'); await sleep(500);
if (await page.locator('.el-message-box').count()) { await click(page.locator('.el-message-box').getByRole('button', { name: '放弃并关闭' })); await sleep(400); }

// 超长备注/品名订单
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
await page.getByPlaceholder('单号 / 备注 / 商品').fill('超长备注'); await page.keyboard.press('Enter'); await sleep(700);
await page.locator('.so-table .el-table__body-wrapper .el-table__row').first().locator('td').nth(6).click();
await page.waitForURL(/\/sales\/orders\/\d+$/); await sleep(900);
check('超长品名订单：详情能打开且行高正常', (await page.locator('.soe-table .el-table__body-wrapper .el-table__row').first().evaluate((e) => e.getBoundingClientRect().height)) <= 60);
await shot('edge-03-long-order');
await page.keyboard.press('Escape'); await sleep(400);
if (await page.locator('.el-message-box').count()) { await click(page.locator('.el-message-box').getByRole('button', { name: '放弃并关闭' })); await sleep(400); }

// 巨额订单：金额格式化不炸
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__body-wrapper .el-table__row');
await page.getByPlaceholder('单号 / 备注 / 商品').fill('巨额'); await page.keyboard.press('Enter'); await sleep(700);
const bigTxt = await page.locator('.so-table .el-table__body-wrapper .el-table__row').first().innerText();
check('巨额金额带千分位', /99,999,999,990,000\.00|99,999,999,990,000/.test(bigTxt), bigTxt.replace(/\s+/g, ' ').slice(0, 120));

// 商品列表：长名 / 零价 / 负库存 / HTML
await page.goto(BASE + '/goods');
await page.waitForSelector('.pl-table .el-table__body-wrapper .el-table__row'); await sleep(400);
await page.getByPlaceholder('搜索商品名称 / 编号').fill('EDGE'); await page.keyboard.press('Enter'); await sleep(800);
const prow = page.locator('.pl-table .el-table__body-wrapper .el-table__row');
check('EDGE 商品 7 条', (await prow.count()) === 7, String(await prow.count()));
const ph = await prow.evaluateAll((els) => Math.max(...els.map((e) => e.getBoundingClientRect().height)));
check('商品长名称不撑高行', ph <= 49, String(Math.round(ph)));
const ptxt = await page.locator('.pl-table .el-table__body-wrapper').innerText();
// 注：该商品名已被后端“订单行名称回写档案”改成了 <script>x</script>（见 PR 差距清单），这里只验证按文本显示
check('商品 HTML 名称按文本显示、不执行', ptxt.includes('<script>x</script>') || ptxt.includes('<script>alert(1)</script>'));
check('商品页无 JS 弹窗', dialogs === 0);
await shot('edge-04-products');
await click(prow.filter({ hasText: 'EDGE-NEG' }).getByRole('button', { name: '详情' })); await sleep(700);
check('负库存商品详情能打开', (await page.locator('.el-dialog:visible').count()) >= 1);
await shot('edge-05-product-detail-negstock');
await page.keyboard.press('Escape'); await sleep(400);
await page.getByPlaceholder('搜索商品名称 / 编号').fill('BULK-03000'); await page.keyboard.press('Enter'); await sleep(700);
check('第 3000 个商品可搜到（服务端搜索）', (await prow.count()) === 1);

await t.finish();
