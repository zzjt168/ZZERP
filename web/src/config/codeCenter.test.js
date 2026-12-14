import { test } from 'node:test';
import assert from 'node:assert/strict';
import { joinCoderApi, resolveCoderApi, wsUrlFromApi } from './codeCenter.js';

test('API 基址：本机覆盖优先，空串回落默认，末尾斜杠统一去掉', () => {
  assert.equal(resolveCoderApi('/zzcoder-api', ''), '/zzcoder-api');
  assert.equal(resolveCoderApi('/zzcoder-api/', '  http://192.168.1.51:8770/ '), 'http://192.168.1.51:8770');
  assert.equal(resolveCoderApi('', ''), '/zzcoder-api');
});

test('拼路径：客户端自带 /api 前缀，基址不会双斜杠', () => {
  assert.equal(joinCoderApi('/zzcoder-api', '/api/session/list'), '/zzcoder-api/api/session/list');
  assert.equal(joinCoderApi('/zzcoder-api/', 'api/task'), '/zzcoder-api/api/task');
  assert.equal(joinCoderApi('http://h:8770/', '/api/node/list'), 'http://h:8770/api/node/list');
});

test('WebSocket 地址：同域按页面协议补全，绝对地址 http→ws / https→wss', () => {
  assert.equal(
    wsUrlFromApi('/zzcoder-api', { protocol: 'https:', host: 'cn.zzjt.net:8443' }),
    'wss://cn.zzjt.net:8443/zzcoder-api/ws',
  );
  assert.equal(
    wsUrlFromApi('/zzcoder-api', { protocol: 'http:', host: '127.0.0.1:5173' }),
    'ws://127.0.0.1:5173/zzcoder-api/ws',
  );
  assert.equal(wsUrlFromApi('http://192.168.1.51:8770', {}), 'ws://192.168.1.51:8770/ws');
  assert.equal(wsUrlFromApi('https://code.example.com/', {}), 'wss://code.example.com/ws');
});
