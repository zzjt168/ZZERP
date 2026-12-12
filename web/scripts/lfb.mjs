// e2e 公共：窄屏 ListFilterBar 的「高级查询」抽屉操作（<1024 日期 / 状态 / 仓库 / 分类都收在抽屉里，点「确定」才生效）。
export const ADV_DRAWER = '.lfb-adv-drawer';

export async function openAdv(page) {
  await page.locator('.lfb-adv').tap();
  await page.locator(`${ADV_DRAWER} .lfb-adv-body`).waitFor();
  await page.waitForTimeout(400);
}

/** 抽屉里点一个标签：group 是组名（日期 / 状态 / 更多），text 是标签文字 */
export const advChip = (page, group, text) => page.locator(`${ADV_DRAWER} .lfb-adv-group`, { hasText: group }).locator('.lfb-chip', { hasText: text }).first();

export async function advConfirm(page) {
  await page.locator(`${ADV_DRAWER} .lfb-range-foot .el-button--primary`).tap();
  await page.locator(ADV_DRAWER).waitFor({ state: 'hidden' });
}

export async function advClose(page) {
  await page.keyboard.press('Escape');
  await page.locator(ADV_DRAWER).waitFor({ state: 'hidden' });
}
