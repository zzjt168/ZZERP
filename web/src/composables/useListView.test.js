import { test } from 'node:test';
import assert from 'node:assert/strict';

const store = new Map([['zz:list-view', 'card']]);
globalThis.localStorage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
const { useListView } = await import('./useListView.js');

test('窄屏列表形态：读取本机偏好、写回、非法值回落表格', () => {
  const { view, set } = useListView();
  assert.equal(view.value, 'card');
  set('table');
  assert.equal(view.value, 'table');
  assert.equal(store.get('zz:list-view'), 'table');
  set('bogus');
  assert.equal(view.value, 'table');
  assert.equal(useListView().view, view, '模块级共享：所有列表同一份状态');
});
