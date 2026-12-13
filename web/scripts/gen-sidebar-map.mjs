// 生成「旧版菜单项 → 新版入口」对照表（Markdown）：node scripts/gen-sidebar-map.mjs > docs/sidebar-legacy-map.md
// 数据来源：src/config/menu.js（新版侧栏）+ src/config/fixtures/legacy-menu.json（旧版 erp_menu.py FULL_MENU 快照）。
import { readFileSync } from 'node:fs';
import { menuConfig } from '../src/config/menu.js';

const legacy = JSON.parse(readFileSync(new URL('../src/config/fixtures/legacy-menu.json', import.meta.url), 'utf8'));
const lines = [];
const p = (s = '') => lines.push(s);
p('# 新版侧栏 ↔ 旧版菜单对照表');
p();
p('旧版（管家婆 iShop 骨架）菜单 SSOT 是 `zezong/erp_menu.py` 的 `FULL_MENU`，新版侧栏 SSOT 是 `web/src/config/menu.js`，两边逐项对齐（`npm test` 里的 `menu.test.js` 校验：旧版每个一级组 / 每一项 / 每个「+ 新增」新版都有）。');
p();
p('入口类型：**Vue 页** = 新版已重写、直达；**内嵌旧版** = 新版壳内 iframe 同源打开旧版对应面板（`/?embed=1#open=<id>`，免登录，只露内容区）；**+** = 带「+ 新增」（内嵌项的 + 开 `…/new` 标签，旧版里直接进开单/新建）。');
p('旧版后端按岗位裁剪菜单（`/api/erp/menu`），新版侧栏按同一份结果显示 / 隐藏，所以「员工」组只有有操作员权限的账号能看到。');
p();
const typeOf = (c) => (c.view ? 'Vue 页' : '内嵌旧版');
const allItems = menuConfig.flatMap((m) => m.children || [m]).filter((c) => c.id !== 'home');
const legacyIds = [...new Set(allItems.filter((c) => !c.view).map((c) => c.id))];
p(`**当前内嵌旧版项：${legacyIds.length} 个**${legacyIds.length ? `（${legacyIds.join('、')}）` : '（第十三批起，侧栏每一项都是新版 Vue 页；`views/legacyStub.js` + `LegacyHost.vue` 的 iframe 机制只作为未来新增菜单项还没迁时的占位兜底保留）'}。`);
p();
for (const lg of legacy) {
  const g = menuConfig.find((m) => m.id === lg.id);
  if (!g) continue;
  p(`## ${lg.title}（\`${lg.id}\`）`);
  p();
  if (!g.columns) {
    p(`- 新版入口：\`${g.path}\`（${g.legacy ? '内嵌旧版' : 'Vue 页'}）`);
    p();
    continue;
  }
  p('| 旧版列 | 旧版菜单项 | 旧版 id | 新版入口 | 类型 | + |');
  p('|---|---|---|---|---|---|');
  for (const [ci, col] of g.columns.entries()) {
    for (const i of col.items) {
      const lc = legacy.find((x) => x.id === lg.id)?.columns || [];
      const inLegacy = lc.some((c) => c.items.some((x) => x.id === i.id));
      const note = inLegacy || lg.id === 'favorites' ? '' : '（新版独有）';
      p(`| ${col.title || '—'} | ${i.title}${note} | \`${i.id}\` | \`${i.path}\` | ${typeOf(i)} | ${i.quick ? (i.quick.legacyNew ? `+ → \`${i.quick.to}\`` : `+ → \`${typeof i.quick.to === 'string' ? i.quick.to : i.quick.to.path + '?add=1'}\``) : ''} |`);
    }
  }
  p();
}
console.log(lines.join('\n'));
