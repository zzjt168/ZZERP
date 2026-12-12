import test from 'node:test';
import assert from 'node:assert/strict';
import { describeError, backendError, isCancel } from './errors.js';
import { buildConfirmOptions } from './confirm.js';

const axiosErr = (o) => Object.assign(new Error(o.message || 'x'), { isAxiosError: true }, o);

test('网络异常 / 超时（无 response）', () => {
  assert.deepEqual(describeError(axiosErr({ code: 'ERR_NETWORK', message: 'Network Error' })), {
    message: '网络异常，请检查网络连接后重试', kind: 'network', status: 0,
  });
  assert.equal(describeError(axiosErr({ code: 'ECONNABORTED', message: 'timeout of 30000ms exceeded' })).kind, 'timeout');
  assert.equal(describeError(axiosErr({ message: 'timeout of 1ms exceeded' })).kind, 'timeout');
});

test('401 → 登录过期（忽略后端文案）；403 → 后端原文或默认；404/5xx/其它4xx', () => {
  assert.equal(describeError({ response: { status: 401, data: { error: 'x' } } }).message, '登录已过期，请重新登录');
  assert.equal(describeError({ response: { status: 403, data: { error: '无商品建档权限' } } }).message, '无商品建档权限');
  assert.equal(describeError({ response: { status: 403, data: {} } }).message, '没有权限执行该操作');
  assert.equal(describeError({ response: { status: 404, data: null } }).kind, 'notfound');
  assert.match(describeError({ response: { status: 502, data: '<html>bad gateway</html>' } }).message, /服务器开小差了.*502/);
  assert.equal(describeError({ response: { status: 500, data: { error: 'db locked' } } }).message, 'db locked');
  assert.equal(describeError({ response: { status: 400, data: { error: '货号必填' } } }).message, '货号必填');
  assert.equal(describeError({ response: { status: 418, data: null } }).message, '请求失败（HTTP 418）');
});

test('业务层 Error（ok:false 转的）原文透传；空值兜底', () => {
  assert.deepEqual(describeError(new Error('货号和品名必填')), { message: '货号和品名必填', kind: 'business', status: 0 });
  assert.equal(describeError(new Error('')).message, '操作失败');
  assert.equal(describeError(null).message, '操作失败');
  assert.equal(describeError('字符串错误').message, '字符串错误');
});

test('backendError 只取字符串 error', () => {
  assert.equal(backendError({ error: ' 出错了 ' }), '出错了');
  assert.equal(backendError({ error: { a: 1 } }), '');
  assert.equal(backendError('<html>'), '');
  assert.equal(backendError(null), '');
});

test('isCancel', () => {
  assert.equal(isCancel('cancel'), true);
  assert.equal(isCancel('close'), true);
  assert.equal(isCancel({ cancelled: true }), true);
  assert.equal(isCancel(new Error('x')), false);
});

test('buildConfirmOptions：危险操作用红色确定钮，默认不允许点遮罩关闭', () => {
  const d = buildConfirmOptions({ title: '删除商品', danger: true });
  assert.equal(d.title, '删除商品');
  assert.equal(d.options.confirmButtonText, '删除');
  assert.equal(d.options.confirmButtonClass, 'el-button--danger');
  assert.equal(d.options.closeOnClickModal, false);
  const n = buildConfirmOptions({ confirmText: '审核' });
  assert.equal(n.options.confirmButtonText, '审核');
  assert.equal(n.options.confirmButtonClass, '');
  assert.equal(buildConfirmOptions().title, '请确认');
});
