// 多标签：keep-alive 互不丢状态、脏标签关闭守卫、重开是全新表单、下拉打开时 ESC 只收下拉。
import { BASE, setup } from './lib.mjs';

const t = await setup();
const { page, sleep, check } = t;
const remark = () => page.locator('.soe-head .el-form-item', { hasText: '备注' }).locator('input');
await page.goto(BASE + '/sales/orders'); await page.waitForSelector('.so-table .el-table__row'); await sleep(400);
await page.getByRole('button', { name: /新增销售订单/ }).click();
await page.waitForURL(/orders\/new$/); await sleep(600);
await remark().fill('未保存的备注A');
await page.locator('.zz-tab', { hasText: '销售订单' }).first().click();
await page.waitForSelector('.so-table .el-table__row'); await sleep(300);
await page.locator('.so-table .el-table__body-wrapper .el-table__row', { hasText: 'XSDD2612120001' }).locator('td').nth(6).click();
await page.waitForURL(/orders\/3$/); await sleep(800);
await remark().fill('备注B');
await page.locator('.zz-tab', { hasText: '新增销售订单' }).click(); await sleep(400);
check('切回新增标签，备注A 仍在', (await remark().inputValue()) === '未保存的备注A');
await page.locator('.zz-tab', { hasText: 'XSDD2612120001' }).click(); await sleep(400);
check('切回订单3 标签，备注B 仍在', (await remark().inputValue()) === '备注B');
// 关订单3 标签：脏 → 确认；选继续编辑
await page.locator('.zz-tab', { hasText: 'XSDD2612120001' }).locator('.x').click(); await sleep(400);
check('脏标签关闭弹确认', (await page.locator('.el-message-box', { hasText: '放弃修改' }).count()) === 1);
await page.locator('.el-message-box').getByRole('button', { name: '继续编辑' }).click(); await sleep(400);
check('继续编辑 → 标签仍在', (await page.locator('.zz-tab', { hasText: 'XSDD2612120001' }).count()) === 1);
// 关新增标签（放弃）
await page.locator('.zz-tab', { hasText: '新增销售订单' }).locator('.x').click(); await sleep(400);
await page.locator('.el-message-box').getByRole('button', { name: '放弃并关闭' }).click(); await sleep(500);
check('新增标签已关', (await page.locator('.zz-tab', { hasText: '新增销售订单' }).count()) === 0);
await page.locator('.zz-tab', { hasText: 'XSDD2612120001' }).click(); await sleep(500);
check('关另一个编辑标签后，订单3 缓存仍在（备注B）', (await remark().inputValue()) === '备注B');
// 重新开新增 → 应是干净的
await page.locator('.zz-tab', { hasText: '销售订单' }).first().click(); await sleep(400);
await page.getByRole('button', { name: /新增销售订单/ }).click(); await page.waitForURL(/orders\/new$/); await sleep(700);
check('重开新增是全新表单', (await remark().inputValue()) === '');
// ESC：下拉打开时只关下拉，不关页面
await page.locator('[data-field="partner"] .el-select').click(); await sleep(500);
await page.keyboard.press('Escape'); await sleep(500);
check('下拉打开时 ESC 只收下拉，页面仍在', /orders\/new$/.test(page.url()));
await page.keyboard.press('Escape'); await sleep(500);
check('再按 ESC 关闭空白新单', /\/sales\/orders$/.test(page.url()));
await t.finish();
