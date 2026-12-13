import test from 'node:test';
import assert from 'node:assert/strict';
import { MAX_PASSWORD_LEN, passwordErrorField, validatePasswordForm } from './account.js';

test('validatePasswordForm：逐项校验并指向出错输入框', () => {
  assert.deepEqual(validatePasswordForm({ old: '', next: 'abcdef', confirm: 'abcdef' }).field, 'old');
  assert.equal(validatePasswordForm({ old: 'x1', next: 'abc', confirm: 'abc' }).field, 'next');
  assert.equal(validatePasswordForm({ old: 'x1', next: 'a'.repeat(MAX_PASSWORD_LEN + 1), confirm: 'a'.repeat(MAX_PASSWORD_LEN + 1) }).field, 'next');
  assert.equal(validatePasswordForm({ old: 'abcdef', next: 'abcdef', confirm: 'abcdef' }).message, '新密码不能与旧密码相同');
  assert.equal(validatePasswordForm({ old: 'x1', next: 'abcdef', confirm: 'abcdeg' }).field, 'confirm');
  assert.equal(validatePasswordForm({ old: 'x1', next: 'abcdef', confirm: 'abcdef' }).ok, true);
  assert.equal(validatePasswordForm(null).ok, false);
});

test('validatePasswordForm：新密码首尾空格被忽略（与后端 strip 一致）', () => {
  assert.equal(validatePasswordForm({ old: 'x1', next: ' abcdef ', confirm: 'abcdef' }).ok, true);
  assert.equal(validatePasswordForm({ old: 'x1', next: '   ', confirm: '   ' }).field, 'next');
});

test('passwordErrorField：403 旧密码 / 429 限速 / 其它整表单', () => {
  assert.equal(passwordErrorField({ status: 403 }), 'old');
  assert.equal(passwordErrorField({ status: 429 }), 'limit');
  assert.equal(passwordErrorField({ status: 500 }), 'form');
  assert.equal(passwordErrorField(null), 'form');
});
