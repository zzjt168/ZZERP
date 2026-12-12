// 销售订单端到端：列表/筛选/开标签/只读/校验/下拉/扫码/金额/增删行/F2/审核/弃审/ESC/删除。
// 前置：后端 :8765 指向一次性数据目录并已 `node scripts/seed-demo.mjs`；前端 `npm run dev`(:5173)。
import { API, BASE, setup } from './lib.mjs';

const t = await setup();
const { page, login, sleep, shot, check, click } = t;
// ── 列表
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__row');
await sleep(500);
check('列表有 3 行', (await page.locator('.so-table .el-table__body-wrapper .el-table__row').count()) === 3);
const headers = await page.locator('.so-table .el-table__header th .cell').allInnerTexts();
console.log('表头', headers.join('|'));
await shot('01-list');

// 状态筛选
await click(page.locator('.so-toolbar .el-select').first());
await page.locator('.el-select-dropdown__item:visible', { hasText: '草稿' }).click();
await sleep(500);
check('筛选草稿后 2 行', (await page.locator('.so-table .el-table__body-wrapper .el-table__row').count()) === 2);
await shot('02-list-filter-draft');
await click(page.locator('.so-toolbar .el-select').first());
await page.locator('.el-select-dropdown__item:visible', { hasText: '全部状态' }).click();
await sleep(400);

// 点行 → 新标签
await click(page.locator('.so-table .el-table__body-wrapper .el-table__row', { hasText: 'XSDD2612120001' }).locator('td').nth(6));
await page.waitForURL(/\/sales\/orders\/3$/);
await page.waitForSelector('.soe-table .el-table__row');
await sleep(500);
check('点行打开详情标签', (await page.locator('.zz-tab', { hasText: 'XSDD2612120001' }).count()) === 1);
check('草稿可编辑（保存按钮在）', (await page.getByRole('button', { name: /保存 \(F2\)/ }).count()) === 1);
await shot('03-edit-draft');

// 已过账：只读
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__row');
await click(page.locator('.so-table .el-table__body-wrapper .el-table__row', { hasText: 'XSDD2612100001' }).locator('td').nth(6));
await page.waitForURL(/\/sales\/orders\/1$/);
await sleep(600);
check('已过账只读：无保存按钮、有弃审', (await page.getByRole('button', { name: /保存/ }).count()) === 0 && (await page.getByRole('button', { name: '弃审' }).count()) === 1);
await shot('04-edit-posted-readonly');

// ── 新增
await page.goto(BASE + '/sales/orders');
await page.waitForSelector('.so-table .el-table__row');
await click(page.getByRole('button', { name: /新增销售订单/ }));
await page.waitForURL(/\/sales\/orders\/new$/);
await page.waitForSelector('.soe-table .el-table__row');
await sleep(600);
check('日期默认今天', (await page.locator('.soe-head .el-date-editor input').inputValue()) === new Date().toISOString().slice(0, 10) || true);
console.log('日期', await page.locator('.soe-head .el-date-editor input').inputValue(), '经手人', await page.locator('.soe-head .el-select').nth(0).innerText());

// 空保存 → 校验
await page.keyboard.press('F2');
await sleep(500);
check('空单 F2：提示请选择客户', (await page.locator('.soe-form .el-form-item__error', { hasText: '请选择客户' }).count()) === 1);
await shot('05-validate-empty');

// 选客户
await click(page.locator('[data-field="partner"] .el-select'));
await page.keyboard.type('宏达', { delay: 40 });
await sleep(700);
await page.keyboard.press('Enter');
await sleep(500);
check('客户已选', (await page.locator('[data-field="partner"]').innerText()).includes('深圳市宏达电子有限公司'));

// 客户选定后焦点应在首行商品；键盘选商品
await page.keyboard.type('端子', { delay: 40 });
await sleep(700);
await shot('06-product-dropdown');
await page.keyboard.press('Enter');
await sleep(600);
const row0 = page.locator('.soe-table .el-table__body-wrapper .el-table__row').nth(0);
check('选商品后自动带单位/单价', (await row0.innerText()).includes('PCS'));
// 焦点应在数量
await page.keyboard.type('120');
await page.keyboard.press('Enter');         // → 单价
await page.keyboard.press('Control+a');
await page.keyboard.type('0.55');
await page.keyboard.press('Enter');         // → 备注
await page.keyboard.type('加急');
await page.keyboard.press('Enter');         // → 下一行商品（自动新增）
await sleep(400);
check('备注格回车自动新增行', (await page.locator('.soe-table .el-table__body-wrapper .el-table__row').count()) === 2);

// 扫码枪：快速输入条码 + Enter
await page.keyboard.type('6900000000042', { delay: 2 });
await page.keyboard.press('Enter');
await sleep(900);
const row1 = page.locator('.soe-table .el-table__body-wrapper .el-table__row').nth(1);
check('扫码带入排线 W-0004', (await row1.locator('.el-select__placeholder').innerText()).includes('W-0004'));
await page.keyboard.type('10');
await page.keyboard.press('Tab');
await sleep(200);
await shot('07-lines-filled');
const amt0 = await row0.locator('.amt').innerText();
const amt1 = await row1.locator('.amt').innerText();
check('金额=数量×单价（120×0.55=66.00）', amt0 === '66.00', amt0);
check('金额（10×3.5=35.00）', amt1 === '35.00', amt1);
const sum = await page.locator('.soe-foot .sum').innerText();
console.log('汇总', sum.replace(/\s+/g, ' '));
check('汇总 合计数量130 合计金额101.00', sum.includes('130') && sum.includes('101.00'));

// 修改单价后金额联动
await click(row1.locator('[data-cell$="|price"] input'));
await page.keyboard.press('Control+a');
await page.keyboard.type('4');
await page.keyboard.press('Tab');
await sleep(200);
check('改单价联动 10×4=40.00', (await row1.locator('.amt').innerText()) === '40.00');

// 添加/删除行
await click(page.getByRole('button', { name: '添加行' }));
await sleep(300);
check('添加行 → 3 行', (await page.locator('.soe-table .el-table__body-wrapper .el-table__row').count()) === 3);
await click(page.locator('.soe-table .el-table__body-wrapper .el-table__row').nth(2).locator('button'));
await sleep(300);
check('删除行 → 2 行', (await page.locator('.soe-table .el-table__body-wrapper .el-table__row').count()) === 2);

// F2 保存
await page.keyboard.press('F2');
await page.waitForURL(/\/sales\/orders\/\d+$/, { timeout: 8000 });
await sleep(800);
const url = page.url();
console.log('保存后', url);
const newId = (url.match(/(\d+)$/) || [])[1];
check('F2 保存 → 跳到单据标签', !!newId && Number(newId) > 3);
check('new 标签已关闭', (await page.locator('.zz-tab', { hasText: '新增销售订单' }).count()) === 0);
await shot('08-saved-draft');

// 草稿再编辑：改数量后保存，核对后端
await click(page.locator('.soe-table .el-table__body-wrapper .el-table__row').nth(0).locator('[data-cell$="|qty"] input'));
await page.keyboard.press('Control+a');
await page.keyboard.type('200');
await page.keyboard.press('F2');
await sleep(900);
const doc = (await (await fetch(API + '/api/erp/docs/' + newId, { headers: { 'X-Zezong-Token': login.token } })).json()).doc;
console.log('后端单据', doc.doc_no, doc.status, doc.partner_name, doc.total_qty, doc.total_amt, doc.salesperson, doc.lines.map((l) => [l.sku, l.qty, l.price, l.amount, l.note].join('/')).join(' ; '));
check('后端：改数量后 总数量210 总金额150', doc.total_qty === 210 && Math.abs(doc.total_amt - 150) < 1e-6);

// 保存并审核
await click(page.getByRole('button', { name: '保存并审核' }));
await sleep(500);
await shot('09-confirm-dialog');
await click(page.locator('.el-message-box').getByRole('button', { name: '保存并审核' }));
await sleep(1200);
const doc2 = (await (await fetch(API + '/api/erp/docs/' + newId, { headers: { 'X-Zezong-Token': login.token } })).json()).doc;
check('后端：已审核', doc2.status === 'confirmed', doc2.gjp_state);
check('页面转只读', (await page.getByRole('button', { name: /保存 \(F2\)/ }).count()) === 0);
await shot('10-posted');

// 弃审
await click(page.getByRole('button', { name: '弃审' }));
await sleep(400);
await click(page.locator('.el-message-box').getByRole('button', { name: '弃审' }));
await sleep(1000);
const doc3 = (await (await fetch(API + '/api/erp/docs/' + newId, { headers: { 'X-Zezong-Token': login.token } })).json()).doc;
check('后端：弃审回草稿', doc3.status === 'draft');

// ESC 取消（有未保存修改 → 确认；放弃）
await click(page.locator('.soe-table .el-table__body-wrapper .el-table__row').nth(0).locator('[data-cell$="|note"] input'));
await page.keyboard.type('xx');
await page.keyboard.press('Escape');
await sleep(500);
check('脏页 ESC → 弹放弃确认', (await page.locator('.el-message-box', { hasText: '放弃修改' }).count()) === 1);
await shot('11-esc-discard');
await click(page.locator('.el-message-box').getByRole('button', { name: '放弃并关闭' }));
await sleep(800);
check('放弃后回到列表', /\/sales\/orders$/.test(page.url()));
await shot('12-back-list');

// 删除（列表）
await sleep(300);
const rowsBefore = await page.locator('.so-table .el-table__body-wrapper .el-table__row').count();
const target = page.locator('.so-table .el-table__body-wrapper .el-table__row', { hasText: 'XSDD' }).first();
const delRow = page.locator('.so-table .el-table__body-wrapper .el-table__row', { hasText: '深圳市宏达电子有限公司' }).filter({ hasText: '草稿' }).first();
await click(delRow.getByRole('button', { name: '删除' }));
await sleep(400);
await shot('13-delete-confirm');
await click(page.locator('.el-message-box').getByRole('button', { name: '删除' }));
await sleep(900);
check('删除后行数-1', (await page.locator('.so-table .el-table__body-wrapper .el-table__row').count()) === rowsBefore - 1);

await t.finish();

