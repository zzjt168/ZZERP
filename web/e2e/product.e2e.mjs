// 商品资料页回归（换 BaseTable 后行为不退化）：加载/搜索/分页/详情/F1 新增(F2 保存)/编辑/删除确认。
// 前置：后端已 seed-demo（+seed-edge 更佳：有 3000 个商品）。只对一次性库运行。
import { BASE, setup } from './lib.mjs';

const t = await setup();
const { page, sleep, shot, check, click } = t;
const rows = () => page.locator('.pl-table .el-table__body-wrapper .el-table__row');
const sku = 'E2E' + String(Date.now()).slice(-7);

await page.goto(BASE + '/goods');
await rows().first().waitFor();
await sleep(400);
const n0 = await rows().count();
check('商品列表加载（每页 20）', n0 >= 5 && n0 <= 20, String(n0));
const heads = (await page.locator('.pl-table .el-table__header th .cell').allInnerTexts()).map((s) => s.trim());
check('列：编号/名称/分类/单位/采购价/销售价/库存/操作', ['商品编号', '名称', '分类', '单位', '采购价', '销售价', '库存', '操作'].every((h, i) => heads[i] && heads[i].includes(h)), heads.join('|'));
await shot('prod-01-list');

await page.getByPlaceholder('搜索商品名称 / 编号').fill('T-0001'); await page.keyboard.press('Enter'); await sleep(700);
check('搜索：按货号命中', (await rows().count()) === 1 && (await rows().first().innerText()).includes('T-0001'));
await page.getByPlaceholder('搜索商品名称 / 编号').fill(''); await page.keyboard.press('Enter'); await sleep(600);

const total = Number((await page.locator('.pl-total').innerText()).replace(/\D/g, ''));
if (total > 20) {
  const first = await rows().first().innerText();
  await page.locator('.pl-pager .el-pagination .btn-next').click(); await sleep(700);
  check('分页：下一页首行不同', (await rows().first().innerText()) !== first);
  await page.locator('.pl-pager .el-pagination .btn-prev').click(); await sleep(500);
}

// 详情（双击行）
await rows().first().dblclick(); await sleep(700);
check('双击行打开详情弹窗', (await page.locator('.el-dialog:visible').count()) === 1);
await page.keyboard.press('Escape'); await sleep(500);

// F1 新增 → 填写 → F2 保存
await page.keyboard.press('F1'); await sleep(600);
const dlg = page.locator('.el-dialog:visible', { hasText: '新增商品' });
await dlg.locator('.el-form-item', { hasText: '商品编号' }).locator('input').fill(sku);
await dlg.locator('.el-form-item', { hasText: '商品名称' }).locator('input').fill('E2E 测试商品');
await dlg.locator('.el-form-item', { hasText: '销售价' }).locator('input').fill('12.5');
await shot('prod-02-new-dialog');
await page.keyboard.press('F2'); await sleep(900);
check('F2 保存新商品并关闭弹窗', (await page.locator('.el-dialog:visible').count()) === 0);
await page.getByPlaceholder('搜索商品名称 / 编号').fill(sku); await page.keyboard.press('Enter'); await sleep(700);
check('新商品出现在列表', (await rows().count()) === 1 && (await rows().first().innerText()).includes('12.50'));

// 编辑
await click(rows().first().getByRole('button', { name: '编辑' })); await sleep(700);
const edlg = page.locator('.el-dialog:visible', { hasText: '编辑商品' });
await edlg.locator('.el-form-item', { hasText: '销售价' }).locator('input').fill('20');
await click(edlg.getByRole('button', { name: '保存' })); await sleep(900);
await page.keyboard.press('F5'); await sleep(700);
check('编辑后价格更新（F5 刷新本页数据）', (await rows().first().innerText()).includes('20.00'));

// 删除（确认）
await click(rows().first().getByRole('button', { name: '删除' })); await sleep(400);
check('删除前有确认框', (await page.locator('.el-message-box').count()) === 1);
await shot('prod-03-delete-confirm');
await click(page.locator('.el-message-box .el-button--danger')); await sleep(900);
await page.keyboard.press('F5'); await sleep(600);
check('删除后查不到', (await rows().count()) === 0);

await t.finish();
