import test from 'node:test';
import assert from 'node:assert/strict';
import { cameraSupport, pickCode } from './cameraScan.js';

const nav = { mediaDevices: { getUserMedia() {} } };
const win = { isSecureContext: true, BarcodeDetector: function BarcodeDetector() {} };

test('cameraSupport：条件齐全 ok', () => {
  assert.deepEqual(cameraSupport(win, nav, { hostname: 'erp.zzjt.net' }), { ok: true, reason: '' });
});

test('cameraSupport：非安全上下文（局域网 http）给出 https 提示；localhost 放行', () => {
  const r = cameraSupport({ ...win, isSecureContext: false }, nav, { hostname: '192.168.1.8' });
  assert.equal(r.ok, false);
  assert.match(r.reason, /https/);
  assert.equal(cameraSupport({ ...win, isSecureContext: false }, nav, { hostname: 'localhost' }).ok, true);
});

test('cameraSupport：缺 getUserMedia / BarcodeDetector 各有原因', () => {
  assert.match(cameraSupport(win, {}, { hostname: 'x' }).reason, /调用摄像头/);
  assert.match(cameraSupport({ isSecureContext: true }, nav, { hostname: 'x' }).reason, /不支持摄像头识别/);
});

test('pickCode：取第一个非空；空/异常返回空串', () => {
  assert.equal(pickCode([{ rawValue: '' }, { rawValue: ' 6900000000011 ' }, { rawValue: 'x' }]), '6900000000011');
  assert.equal(pickCode([]), '');
  assert.equal(pickCode(null), '');
});
