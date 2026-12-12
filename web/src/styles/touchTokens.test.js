import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const theme = readFileSync(new URL('./theme.css', import.meta.url), 'utf8');
const layout = readFileSync(new URL('./layout.css', import.meta.url), 'utf8');

test('触控 token：--tap-min 40 / --tap-gap 6 / --row-min 44；行内操作钮独立 --zz-op-min 44 / --zz-op-gap 8', () => {
  assert.match(theme, /--tap-min:\s*40px/);
  assert.match(theme, /--tap-gap:\s*6px/);
  assert.match(theme, /--row-min:\s*44px/);
  assert.match(theme, /--zz-op-min:\s*44px/);
  assert.match(theme, /--zz-op-gap:\s*8px/);
});

test('控件抬高只写在 <1024 媒体查询里（桌面密度不动）', () => {
  const m = layout.match(/@media \(max-width: 1023\.98px\) \{([\s\S]*?)\n\}\n/);
  assert.ok(m, '找不到窄屏媒体查询');
  assert.match(m[1], /\.el-select__wrapper[\s\S]*min-height:\s*var\(--tap-min\)/);
  assert.match(m[1], /\.el-switch\s*\{\s*height:\s*var\(--tap-min\)/);
  const outside = layout.replace(m[0], '');
  assert.doesNotMatch(outside, /\.el-select__wrapper/);
});

test('.zz-hit 扩热区工具类存在，且四边外扩到 --tap-min', () => {
  assert.match(layout, /\.zz-hit::after\s*\{[\s\S]*var\(--tap-min\)/);
});

test('按钮视觉 28（--zz-btn-h）+ ::after 外扩到 --tap-min，只写在 <1024 媒体查询里', () => {
  assert.match(theme, /--zz-btn-h:\s*calc\(28px \* var\(--zz-size-k\)\)/);
  const m = layout.match(/@media \(max-width: 1023\.98px\) \{([\s\S]*?)\n\}\n/);
  assert.ok(m, '找不到窄屏媒体查询');
  assert.match(m[1], /\.el-button:not\(\.is-link\),\s*\.zz-batch-btn\s*\{[^}]*height:\s*var\(--zz-btn-h\)/);
  assert.match(m[1], /\.el-button:not\(\.is-link\)::after[\s\S]*?inset:\s*calc\(-1 \* max\(0px, \(var\(--tap-min\) - 100%\) \/ 2\)\)/);
  assert.match(m[1], /\.el-button\.zz-op\s*\{[^}]*min-width:\s*var\(--zz-op-min\)[^}]*height:\s*var\(--zz-op-min\)/, '窄屏行内操作钮 ≥44×44，不走视觉 28');
  assert.doesNotMatch(m[1], /\.el-button\.zz-op\s*\{[^}]*--zz-btn-h/);
  assert.match(m[1], /\.el-dialog\.zz-dlg \.el-dialog__footer \.el-button\s*\{[^}]*height:\s*var\(--zz-op-min\)/, '表单弹窗底部钮 ≥44');
  const outside = layout.replace(m[0], '');
  assert.doesNotMatch(outside, /\.el-button:not\(\.is-link\)\s*\{[^}]*--zz-btn-h/);
  assert.match(outside, /\.el-button\.zz-op\s*\{[^}]*height:\s*var\(--zz-op-min\)/, '桌面基础 zz-op 仍是 --zz-op-min（不动）');
});

test('窄屏侧栏弹层样式存在：红色标题、子项行视觉 --zz-btn-h、红色加粗「+ 新增」', () => {
  assert.match(layout, /\.zz-fly\s*\{[\s\S]*?z-index:\s*2200/);
  assert.match(layout, /\.zz-fly-row\s*\{[^}]*height:\s*var\(--zz-btn-h\)/);
  assert.match(layout, /\.zz-fly-add\s*\{[^}]*color:\s*var\(--zz-danger\)[^}]*font-weight:\s*600/);
  assert.match(layout, /\.zz-nav-item\.is-active\s*\{[^}]*inset 3px 0 0 var\(--zz-danger\)/);
});

test('桌面 ≥1024 的 zz-op 仍是 24 紧凑钮，窄屏专用规则（面板 / 手机 sticky 操作列）不外溢到桌面', () => {
  const desktop = layout.match(/@media \(min-width: 1024px\) \{([\s\S]*?)\n\}\n/);
  assert.ok(desktop, '找不到桌面媒体查询');
  assert.match(desktop[1], /\.zz-table \.el-button\.zz-op\s*\{[^}]*height:\s*24px/);
  assert.doesNotMatch(desktop[1], /--zz-op-min/);
});
