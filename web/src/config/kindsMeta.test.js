import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { FIELDS, OUT, SOURCES, buildMeta, pick, render } from '../../scripts/gen-kinds-meta.mjs';
import * as meta from './kindsMeta.js';

test('kindsMeta.js 是最新生成的（改了适配器字段请运行 node scripts/gen-kinds-meta.mjs）', async () => {
  assert.equal(fs.readFileSync(OUT, 'utf8'), await render());
});

test('每个种类 / 页面的元数据与适配器逐字段一致', async () => {
  const live = await buildMeta();
  for (const [, name] of SOURCES) assert.deepEqual(meta[name], live[name], name);
});

test('路由 / 菜单要用的字段都在白名单里', () => {
  for (const f of ['routeName', 'listPath', 'path', 'menuId', 'title', 'group', 'newPath', 'writePerm', 'writePerms', 'addText', 'editOnly', 'quick']) assert.ok(FIELDS.includes(f), f);
  assert.deepEqual(pick({ routeName: 'A', columns: [1] }), { routeName: 'A' });
});

test('每个有 routeName 的种类都有路径（路由 / 菜单靠它们建）', () => {
  for (const [name, v] of Object.entries(meta)) {
    if (typeof v !== 'object') continue;
    const items = v.routeName ? [v] : Object.values(v);
    for (const it of items) if (it.routeName) assert.ok(it.listPath || it.path, `${name}.${it.routeName}`);
  }
});
