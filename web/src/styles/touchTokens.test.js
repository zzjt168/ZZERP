import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const theme = readFileSync(new URL('./theme.css', import.meta.url), 'utf8');
const layout = readFileSync(new URL('./layout.css', import.meta.url), 'utf8');

test('触控 token：--tap-min 40 / --tap-gap 6 / --row-min 44，旧名 --zz-op-* 指向新 token', () => {
  assert.match(theme, /--tap-min:\s*40px/);
  assert.match(theme, /--tap-gap:\s*6px/);
  assert.match(theme, /--row-min:\s*44px/);
  assert.match(theme, /--zz-op-min:\s*var\(--tap-min\)/);
  assert.match(theme, /--zz-op-gap:\s*var\(--tap-gap\)/);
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
  assert.match(m[1], /\.el-button\.zz-op\s*\{[^}]*height:\s*var\(--zz-btn-h\)/);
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
