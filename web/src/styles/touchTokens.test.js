import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const theme = readFileSync(new URL('./theme.css', import.meta.url), 'utf8');
const layout = readFileSync(new URL('./layout.css', import.meta.url), 'utf8');

test('触控 token：--tap-min 44 / --tap-gap 8 / --row-min 56，旧名 --zz-op-* 指向新 token', () => {
  assert.match(theme, /--tap-min:\s*44px/);
  assert.match(theme, /--tap-gap:\s*8px/);
  assert.match(theme, /--row-min:\s*56px/);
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
