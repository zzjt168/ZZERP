import test from 'node:test';
import assert from 'node:assert/strict';
import { pushHotkeys, dispatchHotkey, hotkeyDepth } from './hotkeys.js';

const ev = (key, o = {}) => ({ key, prevented: false, preventDefault() { this.prevented = true; }, ...o });

test('F1/F5 没有处理函数也要拦截浏览器默认（帮助页 / 整页刷新）', () => {
  const f1 = ev('F1');
  const f5 = ev('F5');
  assert.equal(dispatchHotkey(f1), 'blocked');
  assert.equal(dispatchHotkey(f5), 'blocked');
  assert.equal(f1.prevented && f5.prevented, true);
});

test('F2 / Esc 没有处理函数时不碰浏览器行为', () => {
  const e = ev('F2');
  assert.equal(dispatchHotkey(e), 'none');
  assert.equal(e.prevented, false);
  assert.equal(dispatchHotkey(ev('Escape')), 'none');
});

test('页面登记后：F1/F2/F5/Esc 触发并 preventDefault；注销后恢复', () => {
  const calls = [];
  const off = pushHotkeys({ F1: () => calls.push('new'), F2: () => calls.push('save'), F5: () => calls.push('reload'), Escape: () => calls.push('esc') });
  for (const k of ['F1', 'F2', 'F5', 'Escape']) {
    const e = ev(k);
    assert.equal(dispatchHotkey(e), 'handled');
    assert.equal(e.prevented, true);
  }
  assert.deepEqual(calls, ['new', 'save', 'reload', 'esc']);
  off();
  assert.equal(hotkeyDepth(), 0);
  assert.equal(dispatchHotkey(ev('F2')), 'none');
});

test('栈顶生效：弹窗压在页面上，页面的 F1 不会穿透（只拦默认）', () => {
  const calls = [];
  const offPage = pushHotkeys({ F1: () => calls.push('page-new'), F2: () => calls.push('page-save') });
  const offDlg = pushHotkeys({ F2: () => calls.push('dlg-save') }, { modal: true });
  assert.equal(dispatchHotkey(ev('F2'), { isModalOpen: () => true }), 'handled');
  assert.equal(dispatchHotkey(ev('F1'), { isModalOpen: () => true }), 'blocked');
  assert.deepEqual(calls, ['dlg-save']);
  offDlg();
  assert.equal(dispatchHotkey(ev('F2')), 'handled');
  assert.deepEqual(calls, ['dlg-save', 'page-save']);
  offPage();
});

test('页面级处理函数在有对话框打开时不触发 F1/F2（但 F1/F5 仍拦截默认）', () => {
  const calls = [];
  const off = pushHotkeys({ F1: () => calls.push('new'), F2: () => calls.push('save') });
  assert.equal(dispatchHotkey(ev('F1'), { isModalOpen: () => true }), 'blocked');
  assert.equal(dispatchHotkey(ev('F2'), { isModalOpen: () => true }), 'none');
  assert.deepEqual(calls, []);
  off();
});

test('Esc：下拉/日期面板/对话框打开时页面不响应；弹窗级照常', () => {
  const calls = [];
  const off = pushHotkeys({ Escape: () => calls.push('cancel') });
  assert.equal(dispatchHotkey(ev('Escape'), { isPopupOpen: () => true }), 'none');
  assert.deepEqual(calls, []);
  assert.equal(dispatchHotkey(ev('Escape'), { isPopupOpen: () => false }), 'handled');
  off();
  const off2 = pushHotkeys({ Escape: () => calls.push('dlg') }, { modal: true });
  assert.equal(dispatchHotkey(ev('Escape'), { isPopupOpen: () => true }), 'handled');
  off2();
  assert.deepEqual(calls, ['cancel', 'dlg']);
});

test('处理函数返回 false = 不处理，不拦截默认', () => {
  const off = pushHotkeys({ F2: () => false });
  const e = ev('F2');
  assert.equal(dispatchHotkey(e), 'none');
  assert.equal(e.prevented, false);
  off();
});

test('带 Ctrl/Alt/Meta 的组合键忽略（F5 除外）；输入法组合中忽略', () => {
  const off = pushHotkeys({ F2: () => {}, F5: () => {} });
  assert.equal(dispatchHotkey(ev('F2', { ctrlKey: true })), 'none');
  assert.equal(dispatchHotkey(ev('F5', { ctrlKey: true })), 'handled');
  assert.equal(dispatchHotkey(ev('F2', { isComposing: true })), 'none');
  assert.equal(dispatchHotkey(ev('a')), 'none');
  off();
});

test('F1/F5 处理函数返回 false：仍拦截浏览器默认', () => {
  const off = pushHotkeys({ F1: () => false });
  const e = ev('F1');
  assert.equal(dispatchHotkey(e), 'blocked');
  assert.equal(e.prevented, true);
  off();
});
